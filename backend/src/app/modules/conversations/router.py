from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import anyio
from fastapi import APIRouter, Request, Response, status
from fastapi.responses import StreamingResponse

from app.modules.conversations import service
from app.modules.conversations.schemas import (
    ConversationCreate,
    ConversationOut,
    MessageCreate,
    MessageOut,
)
from app.modules.identity.dependencies import CurrentUser
from app.shared.infrastructure.deps import SessionDep, SettingsDep

router = APIRouter(tags=["conversations"])


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post(
    "/notebooks/{notebook_id}/conversations",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    notebook_id: uuid.UUID, body: ConversationCreate, user: CurrentUser, session: SessionDep
):
    return await service.create_conversation(session, notebook_id, user.id, body.title)


@router.get("/notebooks/{notebook_id}/conversations", response_model=list[ConversationOut])
async def list_conversations(notebook_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return await service.list_conversations(session, notebook_id, user.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
async def get_conversation(conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return await service.get_owned_conversation(session, conversation_id, user.id)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> Response:
    conversation = await service.get_owned_conversation(session, conversation_id, user.id)
    await session.delete(conversation)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    conversation = await service.get_owned_conversation(session, conversation_id, user.id)
    return await service.list_messages(session, conversation)


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: uuid.UUID,
    body: MessageCreate,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
) -> StreamingResponse:
    """Streams the answer as Server-Sent Events.

    Events: message.started, message.delta, citation, message.completed, message.error.
    Access/validation errors are returned as normal HTTP errors before streaming begins.
    """
    turn = await service.prepare_turn(session, settings, user.id, conversation_id, body.content)
    events = service.run_turn(
        factory=request.app.state.session_factory,
        settings=settings,
        embedder=request.app.state.embedder,
        llm=request.app.state.llm,
        turn=turn,
    )

    async def stream() -> AsyncIterator[str]:
        try:
            async for event, data in events:
                yield _sse(event, data)
        finally:
            with anyio.CancelScope(shield=True):  # still runs when the client has gone away
                await events.aclose()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
