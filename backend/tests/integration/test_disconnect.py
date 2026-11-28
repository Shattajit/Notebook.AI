"""Real client disconnects over a real HTTP socket (not simulated by closing the generator).

Starlette cancels the response task on disconnect and anyio cancellation is level-triggered, so
cleanup code must run in a shielded scope. Closing the generator directly (as another test does)
does not exercise that path.
"""

import asyncio

import httpx
import uvicorn
from sqlalchemy import text

from tests.fakes import EchoLLM, SlowLLM
from tests.integration.helpers import add_text_source, new_conversation, process_all

API = "/api/v1"


async def _serve(app):
    config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", lifespan="off")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:  # noqa: ASYNC110
        await asyncio.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    return server, task, port


async def _wait_for_status(engine, message_status, wait_seconds=8.0):
    deadline = asyncio.get_event_loop().time() + wait_seconds
    while asyncio.get_event_loop().time() < deadline:  # noqa: ASYNC110
        async with engine.connect() as conn:
            row = (
                await conn.execute(
                    text("SELECT status, error, content FROM messages WHERE role = 'assistant'")
                )
            ).first()
        if row and row.status == message_status:
            return row
        await asyncio.sleep(0.1)
    return row


async def test_client_disconnect_marks_the_answer_interrupted(
    client, app, settings, embedder, notebook, clean_db
):
    app.state.llm = SlowLLM()
    await add_text_source(
        client, notebook["id"], "ocean.txt", "Ocean tides are caused by the moon gravity pull."
    )
    await process_all(app, settings, embedder)
    conv = await new_conversation(client, notebook["id"])
    server, task, port = await _serve(app)
    try:
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=20) as real:
            # cookies set on the ASGI client are scoped to its fake host, so pass them explicitly
            headers = {
                "X-CSRF-Token": client.headers["X-CSRF-Token"],
                "Cookie": f"nb_session={client.cookies.get('nb_session')}",
            }
            async with real.stream(
                "POST",
                f"{API}/conversations/{conv['id']}/messages",
                json={"content": "What causes ocean tides?"},
                headers=headers,
            ) as response:
                assert response.status_code == 200
                seen = 0
                async for chunk in response.aiter_text():
                    seen += chunk.count("message.delta")
                    if seen >= 3:
                        break  # leaving the block closes the connection mid-stream
            row = await _wait_for_status(clean_db, "failed")
    finally:
        server.should_exit = True
        await task
    assert row is not None and row.status == "failed", f"message stayed {row and row.status!r}"
    assert "interrupted" in row.error
    assert row.content.startswith("word0")  # partial text kept but flagged as failed

    # ...and the conversation is usable again (not stuck on "generation in progress").
    app.state.llm = EchoLLM()
    again = await client.post(
        f"{API}/conversations/{conv['id']}/messages", json={"content": "What causes ocean tides?"}
    )
    assert again.status_code == 200
