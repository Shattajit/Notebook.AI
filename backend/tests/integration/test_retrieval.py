from app.modules.knowledge.retrieval import hybrid_retrieve
from app.shared.infrastructure.database import create_session_factory
from tests.integration.helpers import add_text_source, process_all

SOURCES = {
    "volcano.txt": "Volcanoes erupt when magma rises through the crust. Lava flows destroy forests.",
    "ocean.txt": "Ocean tides are caused by the moon's gravity pulling on seawater.",
    "bread.txt": "Sourdough bread needs a fermented starter, flour, water and salt.",
}


async def retrieve(app, notebook_id, embedder, question, **overrides):
    import uuid

    factory = create_session_factory(app.state.engine)
    params = {"top_k": 5, "candidates": 20, "rrf_k": 60, **overrides}
    async with factory() as session:
        return await hybrid_retrieve(
            session,
            notebook_id=uuid.UUID(notebook_id),
            question=question,
            query_embedding=await embedder.embed_query(question),
            **params,
        )


async def seed(client, app, settings, embedder, notebook_id, sources=SOURCES):
    for name, text in sources.items():
        await add_text_source(client, notebook_id, name, text)
    await process_all(app, settings, embedder)


async def test_relevant_chunk_ranks_first(client, app, notebook, settings, embedder):
    await seed(client, app, settings, embedder, notebook["id"])
    result = await retrieve(app, notebook["id"], embedder, "What causes ocean tides?")
    assert result.chunks[0].document_name == "ocean.txt"
    assert result.best_similarity > 0.3
    result = await retrieve(app, notebook["id"], embedder, "how do I bake sourdough bread")
    assert result.chunks[0].document_name == "bread.txt"


async def test_unrelated_question_has_low_similarity(client, app, notebook, settings, embedder):
    await seed(client, app, settings, embedder, notebook["id"])
    result = await retrieve(app, notebook["id"], embedder, "quarterly revenue forecast spreadsheet")
    assert result.best_similarity < settings.retrieval_min_similarity


async def test_retrieval_is_scoped_to_the_notebook(client, app, notebook, settings, embedder):
    other = (await client.post("/api/v1/notebooks", json={"title": "Other"})).json()
    await seed(client, app, settings, embedder, notebook["id"], {"ocean.txt": SOURCES["ocean.txt"]})
    await seed(
        client,
        app,
        settings,
        embedder,
        other["id"],
        {"secret.txt": "The ocean tides secret recipe is hidden in the vault."},
    )
    mine = await retrieve(app, notebook["id"], embedder, "ocean tides")
    theirs = await retrieve(app, other["id"], embedder, "ocean tides")
    assert {c.document_name for c in mine.chunks} == {"ocean.txt"}
    assert {c.document_name for c in theirs.chunks} == {"secret.txt"}


async def test_only_completed_documents_are_retrievable(client, app, notebook, settings, embedder):
    await seed(client, app, settings, embedder, notebook["id"], {"ocean.txt": SOURCES["ocean.txt"]})
    await add_text_source(client, notebook["id"], "new.txt", "Ocean tides also depend on the sun.")
    # new.txt is still QUEUED (never processed): it has no chunks and must not appear
    result = await retrieve(app, notebook["id"], embedder, "ocean tides sun")
    assert {c.document_name for c in result.chunks} == {"ocean.txt"}


async def test_deleted_source_disappears_from_retrieval(client, app, notebook, settings, embedder):
    await seed(client, app, settings, embedder, notebook["id"])
    docs = (await client.get(f"/api/v1/notebooks/{notebook['id']}/sources")).json()
    ocean = next(d for d in docs if d["filename"] == "ocean.txt")
    await client.delete(f"/api/v1/sources/{ocean['id']}")
    result = await retrieve(app, notebook["id"], embedder, "ocean tides moon gravity")
    assert "ocean.txt" not in {c.document_name for c in result.chunks}


async def test_keyword_search_contributes_to_ranking(client, app, notebook, settings, embedder):
    # Same vector neighbourhood, but only one chunk contains the rare exact term.
    await seed(
        client,
        app,
        settings,
        embedder,
        notebook["id"],
        {
            "a.txt": "Notes about reactor design and cooling loops in plants.",
            "b.txt": "Notes about reactor design, cooling loops and the xylophone manifold.",
        },
    )
    result = await retrieve(app, notebook["id"], embedder, "xylophone manifold")
    assert result.chunks[0].document_name == "b.txt"


async def test_special_characters_in_question_are_safe(client, app, notebook, settings, embedder):
    await seed(client, app, settings, embedder, notebook["id"])
    for q in ["'); DROP TABLE documents; --", "tides & | ! ( ) :* <->", "a" * 500, "???"]:
        await retrieve(app, notebook["id"], embedder, q)  # must not raise
    docs = (await client.get(f"/api/v1/notebooks/{notebook['id']}/sources")).json()
    assert len(docs) == 3


async def test_top_k_limits_results_and_results_are_unique(
    client, app, notebook, settings, embedder
):
    await seed(client, app, settings, embedder, notebook["id"])
    result = await retrieve(app, notebook["id"], embedder, "ocean volcano bread", top_k=2)
    assert len(result.chunks) == 2
    assert len({c.chunk_id for c in result.chunks}) == 2
