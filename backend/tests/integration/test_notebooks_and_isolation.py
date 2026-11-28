import uuid

import pytest

API = "/api/v1"


async def test_notebook_crud_lifecycle(client):
    created = await client.post(
        f"{API}/notebooks", json={"title": "  Physics  ", "description": "d"}
    )
    assert created.status_code == 201
    nb = created.json()
    assert nb["title"] == "Physics" and nb["source_count"] == 0

    assert (await client.get(f"{API}/notebooks/{nb['id']}")).json()["title"] == "Physics"

    patched = await client.patch(f"{API}/notebooks/{nb['id']}", json={"title": "Chemistry"})
    assert patched.status_code == 200
    assert patched.json()["title"] == "Chemistry" and patched.json()["description"] == "d"

    cleared = await client.patch(f"{API}/notebooks/{nb['id']}", json={"description": None})
    assert cleared.json()["description"] is None and cleared.json()["title"] == "Chemistry"

    assert (await client.delete(f"{API}/notebooks/{nb['id']}")).status_code == 204
    assert (await client.get(f"{API}/notebooks/{nb['id']}")).status_code == 404


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
async def test_invalid_titles_rejected(client, title):
    assert (await client.post(f"{API}/notebooks", json={"title": title})).status_code == 422


async def test_list_search_and_recency_order(client):
    for t in ["Alpha", "Beta 100%", "alphabet"]:
        await client.post(f"{API}/notebooks", json={"title": t})
    all_titles = [n["title"] for n in (await client.get(f"{API}/notebooks")).json()]
    assert all_titles == ["alphabet", "Beta 100%", "Alpha"]  # newest first
    found = (await client.get(f"{API}/notebooks", params={"q": "alpha"})).json()
    assert {n["title"] for n in found} == {"Alpha", "alphabet"}
    # '%' is a literal, not a wildcard
    pct = (await client.get(f"{API}/notebooks", params={"q": "100%"})).json()
    assert [n["title"] for n in pct] == ["Beta 100%"]
    assert (await client.get(f"{API}/notebooks", params={"q": "%"})).json() == [pct[0]]


async def test_unauthenticated_requests_are_rejected(app):
    from tests.integration.conftest import make_client

    async with await make_client(app) as anon:
        for method, path in [
            ("GET", "/notebooks"),
            ("POST", "/notebooks"),
            ("GET", f"/notebooks/{uuid.uuid4()}"),
            ("GET", f"/sources/{uuid.uuid4()}"),
            ("GET", f"/conversations/{uuid.uuid4()}/messages"),
        ]:
            r = await anon.request(method, API + path, json={} if method == "POST" else None)
            assert r.status_code == 401, (method, path)


async def test_other_users_notebook_looks_nonexistent(client, other_client, notebook):
    nid = notebook["id"]
    assert (await other_client.get(f"{API}/notebooks/{nid}")).status_code == 404
    assert (
        await other_client.patch(f"{API}/notebooks/{nid}", json={"title": "pwn"})
    ).status_code == 404
    assert (await other_client.delete(f"{API}/notebooks/{nid}")).status_code == 404
    assert (await other_client.get(f"{API}/notebooks/{nid}/sources")).status_code == 404
    assert (await other_client.get(f"{API}/notebooks/{nid}/conversations")).status_code == 404
    assert (
        await other_client.post(f"{API}/notebooks/{nid}/conversations", json={})
    ).status_code == 404
    files = {"file": ("a.txt", b"hello world", "text/plain")}
    assert (
        await other_client.post(f"{API}/notebooks/{nid}/sources", files=files)
    ).status_code == 404
    assert (await other_client.get(f"{API}/notebooks")).json() == []
    # Still intact for the owner
    assert (await client.get(f"{API}/notebooks/{nid}")).json()["title"] == "Research"


async def test_malformed_ids_are_validation_errors(client):
    assert (await client.get(f"{API}/notebooks/not-a-uuid")).status_code == 422


async def test_error_format_is_consistent(client):
    r = await client.get(f"{API}/notebooks/{uuid.uuid4()}")
    body = r.json()["error"]
    assert set(body) >= {"code", "message", "request_id"}
    assert body["request_id"] == r.headers["X-Request-ID"]


async def test_deleting_a_notebook_removes_everything(client, app, clean_db, notebook, settings):
    from sqlalchemy import text

    files = {"file": ("a.txt", b"some searchable text about volcanoes", "text/plain")}
    up = await client.post(f"{API}/notebooks/{notebook['id']}/sources", files=files)
    assert up.status_code == 201
    await client.post(f"{API}/notebooks/{notebook['id']}/conversations", json={})
    stored = list(settings.storage_path.rglob("*.txt"))
    assert len(stored) == 1

    assert (await client.delete(f"{API}/notebooks/{notebook['id']}")).status_code == 204
    async with clean_db.connect() as conn:
        for table in ("documents", "processing_jobs", "conversations", "document_chunks"):
            assert await conn.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
    assert not list(settings.storage_path.rglob("*.txt"))
