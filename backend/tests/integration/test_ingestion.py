import asyncio

from sqlalchemy import text

from app.core.config import load_secrets  # noqa: F401
from app.modules.ingestion.service import claim_next, run_one
from app.shared.infrastructure.database import create_session_factory
from app.shared.infrastructure.storage import LocalFileStorage
from tests.fakes import FailingEmbedder, HashEmbedder, WrongDimensionEmbedder, make_docx, make_pdf

API = "/api/v1"
LONG_TEXT = "\n\n".join(
    f"Paragraph {i} discusses volcanic activity, magma chambers and eruption cycles. " * 6
    for i in range(12)
)


async def upload(client, nid, name, data, mime="text/plain"):
    r = await client.post(f"{API}/notebooks/{nid}/sources", files={"file": (name, data, mime)})
    assert r.status_code == 201, r.text
    return r.json()


async def process_all(app, settings, embedder, limit=20):
    factory = create_session_factory(app.state.engine)
    storage = LocalFileStorage(settings.storage_path)
    n = 0
    while n < limit and await run_one(factory, storage, embedder, settings, "test-worker"):
        n += 1
    return n


async def status(client, sid):
    return (await client.get(f"{API}/sources/{sid}/status")).json()


async def chunk_count(engine, doc_id):
    async with engine.connect() as conn:
        return await conn.scalar(
            text("SELECT count(*) FROM document_chunks WHERE document_id = :d"), {"d": doc_id}
        )


async def test_text_document_is_chunked_embedded_and_completed(
    client, app, notebook, settings, embedder, clean_db
):
    doc = await upload(client, notebook["id"], "volcano.txt", LONG_TEXT.encode())
    assert await process_all(app, settings, embedder) == 1
    assert (await status(client, doc["id"]))["processing_status"] == "COMPLETED"
    count = await chunk_count(clean_db, doc["id"])
    assert count > 1
    async with clean_db.connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT embedding_model, vector_dims(embedding) AS dims, content_tsv IS NOT NULL "
                    "AS has_tsv FROM document_chunks LIMIT 1"
                )
            )
        ).one()
    assert row.embedding_model == "test-hash-embedder" and row.dims == 384 and row.has_tsv


async def test_pdf_pages_are_preserved_for_citations(client, app, notebook, settings, embedder):
    pdf = make_pdf(["Page one is about oceans and tides.", "Page two is about deserts and dunes."])
    doc = await upload(client, notebook["id"], "earth.pdf", pdf, "application/pdf")
    await process_all(app, settings, embedder)
    got = (await client.get(f"{API}/sources/{doc['id']}")).json()
    assert got["processing_status"] == "COMPLETED" and got["page_count"] == 2
    chunks = (await client.get(f"{API}/sources/{doc['id']}/preview")).json()["chunks"]
    assert {c["page_number"] for c in chunks} == {1, 2}
    page2 = next(c for c in chunks if c["page_number"] == 2)
    assert "deserts" in page2["content"]


async def test_docx_and_markdown_sections(client, app, notebook, settings, embedder):
    d1 = await upload(
        client,
        notebook["id"],
        "r.docx",
        make_docx([("Methods", "Heading 1"), ("We sampled lakes.", None)]),
        "application/octet-stream",
    )
    d2 = await upload(
        client, notebook["id"], "r.md", b"# Results\n\nLakes were cold.", "text/markdown"
    )
    await process_all(app, settings, embedder)
    for doc, title in ((d1, "Methods"), (d2, "Results")):
        chunks = (await client.get(f"{API}/sources/{doc['id']}/preview")).json()["chunks"]
        assert any(c["section_title"] == title for c in chunks)


async def test_corrupt_pdf_fails_with_safe_message_and_no_retry(
    client, app, notebook, settings, embedder
):
    doc = await upload(
        client, notebook["id"], "bad.pdf", b"%PDF-1.4 definitely broken", "application/pdf"
    )
    await process_all(app, settings, embedder)
    st = await status(client, doc["id"])
    assert st["processing_status"] == "FAILED"
    assert "could not be read" in st["processing_error"]
    assert "Traceback" not in st["processing_error"] and "pypdf" not in st["processing_error"]
    assert st["attempts"] == 1  # extraction errors are permanent: no pointless retries


async def test_scanned_pdf_error_mentions_ocr(client, app, notebook, settings, embedder):
    doc = await upload(client, notebook["id"], "scan.pdf", make_pdf([""]), "application/pdf")
    await process_all(app, settings, embedder)
    st = await status(client, doc["id"])
    assert st["processing_status"] == "FAILED" and "OCR" in st["processing_error"]


async def test_transient_failure_retries_then_fails_without_leaking_internals(
    client, app, notebook, settings
):
    doc = await upload(client, notebook["id"], "t.txt", b"Some text to embed.")
    await process_all(app, settings, FailingEmbedder())
    st = await status(client, doc["id"])
    assert st["processing_status"] == "FAILED"
    assert st["attempts"] == settings.job_max_attempts
    assert "boom" not in st["processing_error"] and "internal detail" not in st["processing_error"]
    assert "unexpectedly" in st["processing_error"]


async def test_wrong_embedding_dimension_never_reaches_the_database(
    client, app, notebook, settings, clean_db
):
    doc = await upload(client, notebook["id"], "d.txt", b"Dimension mismatch text.")
    await process_all(app, settings, WrongDimensionEmbedder())
    assert (await status(client, doc["id"]))["processing_status"] == "FAILED"
    assert await chunk_count(clean_db, doc["id"]) == 0


async def test_failed_then_manual_retry_succeeds(client, app, notebook, settings, embedder):
    doc = await upload(client, notebook["id"], "r.txt", b"Retry me please, I am text.")
    await process_all(app, settings, FailingEmbedder())
    assert (await status(client, doc["id"]))["processing_status"] == "FAILED"
    r = await client.post(f"{API}/sources/{doc['id']}/retry")
    assert r.status_code == 200 and r.json()["processing_status"] == "QUEUED"
    await process_all(app, settings, embedder)
    assert (await status(client, doc["id"]))["processing_status"] == "COMPLETED"


async def test_reprocessing_does_not_duplicate_chunks(
    client, app, notebook, settings, embedder, clean_db
):
    doc = await upload(client, notebook["id"], "v.txt", LONG_TEXT.encode())
    await process_all(app, settings, embedder)
    first = await chunk_count(clean_db, doc["id"])
    async with clean_db.begin() as conn:  # force a second run of the same document
        await conn.execute(text("UPDATE processing_jobs SET status='queued', attempts=0"))
    await process_all(app, settings, embedder)
    assert await chunk_count(clean_db, doc["id"]) == first


async def test_nothing_is_visible_before_completion(client, app, notebook, settings, clean_db):
    doc = await upload(client, notebook["id"], "p.txt", b"Pending text that is not yet processed.")
    assert await chunk_count(clean_db, doc["id"]) == 0
    assert (await client.get(f"{API}/sources/{doc['id']}")).json()["processing_status"] == "QUEUED"


async def test_each_job_is_claimed_by_exactly_one_worker(client, app, notebook, clean_db):
    for i in range(6):
        await upload(client, notebook["id"], f"f{i}.txt", f"unique body number {i}".encode())
    factory = create_session_factory(app.state.engine)

    async def claim(worker):
        async with factory() as session:
            return await claim_next(session, worker, 600)

    results = await asyncio.gather(*[claim(f"w{i}") for i in range(12)])
    claimed = [r.job_id for r in results if r is not None]
    assert len(claimed) == 6 and len(set(claimed)) == 6  # no double claims, none missed
    assert await claim("late") is None


async def test_stale_processing_job_is_reclaimed(client, app, notebook, clean_db):
    await upload(client, notebook["id"], "s.txt", b"stale job body")
    factory = create_session_factory(app.state.engine)
    async with factory() as session:
        first = await claim_next(session, "crashed-worker", 600)
    assert first is not None
    async with factory() as session:
        assert await claim_next(session, "other", 600) is None  # still locked
    async with clean_db.begin() as conn:
        await conn.execute(text("UPDATE processing_jobs SET locked_at = now() - interval '1 hour'"))
    async with factory() as session:
        again = await claim_next(session, "other", 600)
    assert again is not None and again.job_id == first.job_id and again.attempts == 2


async def test_document_deleted_while_queued_is_harmless(client, app, notebook, settings, embedder):
    doc = await upload(client, notebook["id"], "gone.txt", b"short lived")
    await client.delete(f"{API}/sources/{doc['id']}")
    assert await process_all(app, settings, embedder) == 0  # the job cascaded away


async def test_embedder_receives_batches_only_of_configured_size(client, app, notebook, settings):
    small = settings.model_copy(update={"embedding_batch_size": 3})
    embedder = HashEmbedder()
    await upload(client, notebook["id"], "b.txt", LONG_TEXT.encode())
    await process_all(app, small, embedder)
    assert embedder.calls and all(len(call) <= 3 for call in embedder.calls)
