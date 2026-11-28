import io
import zipfile

from tests.fakes import make_docx, make_pdf

API = "/api/v1"


def upload(client, nid, name="notes.txt", data=b"Volcanoes erupt molten rock.", mime="text/plain"):
    return client.post(f"{API}/notebooks/{nid}/sources", files={"file": (name, data, mime)})


async def test_upload_lists_and_exposes_metadata(client, notebook):
    r = await upload(client, notebook["id"])
    assert r.status_code == 201
    doc = r.json()
    assert doc["processing_status"] == "QUEUED"
    assert doc["filename"] == "notes.txt" and doc["file_size"] == 28
    assert doc["mime_type"] == "text/plain"
    assert "storage_key" not in doc and "checksum" not in doc  # internals stay internal

    listed = (await client.get(f"{API}/notebooks/{notebook['id']}/sources")).json()
    assert [d["id"] for d in listed] == [doc["id"]]
    assert (await client.get(f"{API}/notebooks/{notebook['id']}")).json()["source_count"] == 1
    status = (await client.get(f"{API}/sources/{doc['id']}/status")).json()
    assert status["processing_status"] == "QUEUED" and status["attempts"] == 0


async def test_duplicate_content_in_same_notebook_is_conflict_but_allowed_elsewhere(
    client, notebook
):
    assert (await upload(client, notebook["id"])).status_code == 201
    dup = await upload(client, notebook["id"], name="renamed.txt")
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "duplicate_source"
    other = (await client.post(f"{API}/notebooks", json={"title": "Other"})).json()
    assert (await upload(client, other["id"])).status_code == 201


async def test_rejects_bad_uploads_without_leaving_files_or_rows(client, notebook, settings):
    nid = notebook["id"]
    cases = [
        (upload(client, nid, "x.exe", b"MZ..."), 415),
        (upload(client, nid, "x.pdf", b"<html>"), 415),
        (upload(client, nid, "x.txt", b""), 422),
        (upload(client, nid, "x.txt", b"a" * (settings.max_upload_bytes + 1)), 413),
        (upload(client, nid, "x.txt", b"bad \xff\xfe bytes"), 415),
    ]
    for coro, expected in cases:
        r = await coro
        assert r.status_code == expected, r.text
        assert "error" in r.json()
    assert (await client.get(f"{API}/notebooks/{nid}/sources")).json() == []
    assert not list(settings.storage_path.rglob("*.*"))


async def test_upload_without_file_field_is_validation_error(client, notebook):
    r = await client.post(
        f"{API}/notebooks/{notebook['id']}/sources", files={"other": ("a.txt", b"x")}
    )
    assert r.status_code == 422


async def test_hostile_filename_is_sanitised_and_never_used_for_storage(client, notebook, settings):
    r = await upload(client, notebook["id"], "../../etc/pass wd<>.txt")
    assert r.status_code == 201
    assert r.json()["filename"] == "pass wd_.txt"
    stored = [p for p in settings.storage_path.rglob("*") if p.is_file()]
    assert len(stored) == 1
    assert stored[0].resolve().is_relative_to(settings.storage_path.resolve())
    assert "pass" not in stored[0].name


async def test_supported_formats_all_accepted(client, notebook):
    nid = notebook["id"]
    files = [
        ("a.pdf", make_pdf(["pdf text"]), "application/pdf"),
        ("a.docx", make_docx([("docx text", None)]), "application/octet-stream"),
        ("a.md", b"# md text", "text/markdown"),
        ("a.txt", b"txt text", "text/plain"),
    ]
    for name, data, mime in files:
        assert (await upload(client, nid, name, data, mime)).status_code == 201, name


async def test_zip_bomb_docx_rejected(client, notebook):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"0" * 150_000_000)
    r = await upload(client, notebook["id"], "bomb.docx", buffer.getvalue())
    assert r.status_code == 415


async def test_delete_source_removes_row_and_file(client, notebook, settings):
    doc = (await upload(client, notebook["id"])).json()
    assert list(settings.storage_path.rglob("*.txt"))
    assert (await client.delete(f"{API}/sources/{doc['id']}")).status_code == 204
    assert (await client.get(f"{API}/sources/{doc['id']}")).status_code == 404
    assert not list(settings.storage_path.rglob("*.txt"))
    # same file can be uploaded again afterwards
    assert (await upload(client, notebook["id"])).status_code == 201


async def test_retry_only_allowed_for_failed_sources(client, notebook):
    doc = (await upload(client, notebook["id"])).json()
    r = await client.post(f"{API}/sources/{doc['id']}/retry")
    assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_state"


async def test_preview_not_ready_until_completed(client, notebook):
    doc = (await upload(client, notebook["id"])).json()
    r = await client.get(f"{API}/sources/{doc['id']}/preview")
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_ready"


async def test_file_download_headers_and_content(client, notebook):
    pdf = make_pdf(["hello"])
    doc = (await upload(client, notebook["id"], "a.pdf", pdf, "application/pdf")).json()
    r = await client.get(f"{API}/sources/{doc['id']}/file")
    assert r.status_code == 200 and r.content == pdf
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in r.headers["content-security-policy"]
    txt = (await upload(client, notebook["id"], "b.txt", b"other text")).json()
    r2 = await client.get(f"{API}/sources/{txt['id']}/file")
    assert r2.headers["content-disposition"].startswith("attachment")


async def test_other_user_cannot_touch_sources(client, other_client, notebook):
    doc = (await upload(client, notebook["id"])).json()
    sid = doc["id"]
    for method, path in [
        ("GET", f"/sources/{sid}"),
        ("GET", f"/sources/{sid}/status"),
        ("GET", f"/sources/{sid}/file"),
        ("GET", f"/sources/{sid}/preview"),
        ("POST", f"/sources/{sid}/retry"),
        ("DELETE", f"/sources/{sid}"),
    ]:
        assert (await other_client.request(method, API + path)).status_code == 404, path
    assert (await client.get(f"{API}/sources/{sid}")).status_code == 200
