"""Deterministic RAG evaluation: retrieval quality, citation correctness, grounding behaviour.

Uses the hashing embedder so results are reproducible without model downloads. It judges
retrieval and citations, not how fluent a generated answer sounds.
"""

import json
import uuid
from pathlib import Path

import pytest

from app.modules.knowledge.retrieval import hybrid_retrieve
from app.shared.infrastructure.database import create_session_factory
from tests.integration.helpers import add_text_source, ask, new_conversation, process_all

DATASET = json.loads((Path(__file__).parents[1] / "fixtures" / "rag_eval.json").read_text("utf-8"))
API = "/api/v1"


@pytest.fixture
async def loaded(client, app, settings, embedder):
    notebooks: dict[str, dict] = {}
    for name, docs in DATASET["notebooks"].items():
        nb = (await client.post(f"{API}/notebooks", json={"title": name})).json()
        notebooks[name] = nb
        for filename, text in docs.items():
            await add_text_source(client, nb["id"], filename, text)
    await process_all(app, settings, embedder)
    return notebooks


async def retrieve(app, embedder, notebook_id, question, k):
    async with create_session_factory(app.state.engine)() as session:
        return await hybrid_retrieve(
            session,
            notebook_id=uuid.UUID(notebook_id),
            question=question,
            query_embedding=await embedder.embed_query(question),
            top_k=k,
            candidates=20,
            rrf_k=60,
        )


async def test_retrieval_recall_and_precision(loaded, app, embedder):
    items = DATASET["answerable"]
    recall3 = precision1 = 0
    misses = []
    for item in items:
        result = await retrieve(app, embedder, loaded[item["notebook"]]["id"], item["question"], 3)
        docs = [c.document_name for c in result.chunks]
        recall3 += item["expected_doc"] in docs
        hit = bool(docs) and docs[0] == item["expected_doc"]
        precision1 += hit
        if not hit:
            misses.append((item["question"], docs))
    thresholds = DATASET["thresholds"]
    assert recall3 / len(items) >= thresholds["recall_at_3"], misses
    assert precision1 / len(items) >= thresholds["precision_at_1"], misses


async def test_unanswerable_questions_fall_below_the_similarity_floor(
    loaded, app, embedder, settings
):
    for item in DATASET["unanswerable"]:
        result = await retrieve(app, embedder, loaded[item["notebook"]]["id"], item["question"], 5)
        assert result.best_similarity < settings.retrieval_min_similarity, item["question"]


async def test_answerable_questions_clear_the_similarity_floor(loaded, app, embedder, settings):
    for item in DATASET["answerable"]:
        result = await retrieve(app, embedder, loaded[item["notebook"]]["id"], item["question"], 3)
        assert result.best_similarity >= settings.retrieval_min_similarity, item["question"]


async def test_cross_notebook_isolation(loaded, app, embedder):
    science_docs = set(DATASET["notebooks"]["science"])
    cooking_docs = set(DATASET["notebooks"]["cooking"])
    for item in DATASET["answerable"] + DATASET["unanswerable"]:
        result = await retrieve(app, embedder, loaded[item["notebook"]]["id"], item["question"], 10)
        allowed = science_docs if item["notebook"] == "science" else cooking_docs
        assert {c.document_name for c in result.chunks} <= allowed, item["question"]


async def test_end_to_end_citations_point_at_the_expected_document(loaded, client):
    valid = total = 0
    for item in DATASET["answerable"]:
        conv = await new_conversation(client, loaded[item["notebook"]]["id"])
        _, events = await ask(client, conv["id"], item["question"])
        cites = [d for n, d in events if n == "citation"]
        stored = (await client.get(f"{API}/conversations/{conv['id']}/messages")).json()[1]
        stored_ids = {c["id"] for c in stored["citations"]}
        total += 1
        valid += (
            bool(cites)
            and cites[0]["document_name"] == item["expected_doc"]
            and (cites[0]["id"] in stored_ids)
        )
    assert valid / total >= DATASET["thresholds"]["citation_validity"]


async def test_end_to_end_unanswerable_gets_the_insufficient_answer(loaded, client, llm, settings):
    for item in DATASET["unanswerable"]:
        conv = await new_conversation(client, loaded[item["notebook"]]["id"])
        _, events = await ask(client, conv["id"], item["question"])
        done = events[-1][1]
        assert done["content"] == settings.insufficient_answer and done["citations"] == []
    assert llm.prompts == []
