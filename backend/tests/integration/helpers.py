"""Shared helpers for integration tests (ingesting docs, reading SSE streams)."""

from __future__ import annotations

import json

from app.modules.ingestion.service import run_one
from app.shared.infrastructure.database import create_session_factory
from app.shared.infrastructure.storage import LocalFileStorage

API = "/api/v1"


async def add_text_source(client, notebook_id: str, name: str, text: str) -> dict:
    r = await client.post(
        f"{API}/notebooks/{notebook_id}/sources",
        files={"file": (name, text.encode(), "text/plain")},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def process_all(app, settings, embedder, limit: int = 50) -> int:
    factory = create_session_factory(app.state.engine)
    storage = LocalFileStorage(settings.storage_path)
    done = 0
    while done < limit and await run_one(factory, storage, embedder, settings, "test-worker"):
        done += 1
    return done


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        name = data = None
        for line in block.split("\n"):
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
        assert name and data is not None, block
        events.append((name, data))
    return events


async def ask(client, conversation_id: str, content: str) -> tuple[int, list[tuple[str, dict]]]:
    r = await client.post(
        f"{API}/conversations/{conversation_id}/messages", json={"content": content}
    )
    if r.headers.get("content-type", "").startswith("text/event-stream"):
        return r.status_code, parse_sse(r.text)
    return r.status_code, [("http_error", r.json())]


async def new_conversation(client, notebook_id: str) -> dict:
    r = await client.post(f"{API}/notebooks/{notebook_id}/conversations", json={})
    assert r.status_code == 201, r.text
    return r.json()
