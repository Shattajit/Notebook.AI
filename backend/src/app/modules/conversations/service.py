"""Conversation use cases and the question-answering pipeline (retrieve -> prompt -> stream)."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import anyio
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.conversations.domain.citations import resolve_markers, select_quote
from app.modules.conversations.domain.ports import ChatMessage, LLMError, LLMProvider
from app.modules.conversations.domain.prompt import (
    ContextSource,
    assemble_context,
    build_messages,
)
from app.modules.conversations.domain.trace import (
    citations_trace,
    embed_question_trace,
    prompt_trace,
    threshold_trace,
)
from app.modules.conversations.models import (
    DEFAULT_TITLE,
    Citation,
    Conversation,
    Message,
    MessageRole,
    MessageStatus,
)
from app.modules.conversations.schemas import CitationOut, MessageOut
from app.modules.knowledge.domain.ports import EmbeddingError, EmbeddingProvider
from app.modules.knowledge.retrieval import hybrid_retrieve
from app.modules.notebooks import service as notebooks
from app.modules.sources.models import Document
from app.shared.kernel.errors import AppError, NotFoundError

logger = logging.getLogger(__name__)

INTERRUPTED = "The answer was interrupted before it finished."
GENERIC_ERROR = "Something went wrong while generating the answer."


# ---------- conversation CRUD ----------


async def get_owned_conversation(
    session: AsyncSession, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> Conversation:
    conversation = await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
    )
    if conversation is None:
        raise NotFoundError("Conversation not found")
    # Re-check notebook ownership as well: both must hold.
    await notebooks.get_owned(session, conversation.notebook_id, user_id)
    return conversation


async def create_conversation(
    session: AsyncSession, notebook_id: uuid.UUID, user_id: uuid.UUID, title: str | None
) -> Conversation:
    await notebooks.get_owned(session, notebook_id, user_id)
    conversation = Conversation(
        notebook_id=notebook_id,
        user_id=user_id,
        title=(title or "").strip() or DEFAULT_TITLE,
    )
    session.add(conversation)
    await session.commit()
    return conversation


async def list_conversations(
    session: AsyncSession, notebook_id: uuid.UUID, user_id: uuid.UUID
) -> list[Conversation]:
    await notebooks.get_owned(session, notebook_id, user_id)
    return list(
        (
            await session.scalars(
                select(Conversation)
                .where(Conversation.notebook_id == notebook_id, Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc())
            )
        ).all()
    )


async def list_messages(session: AsyncSession, conversation: Conversation) -> list[MessageOut]:
    messages = list(
        (
            await session.scalars(
                select(Message)
                .where(Message.conversation_id == conversation.id)
                .order_by(Message.created_at, Message.role.desc())
            )
        ).all()
    )
    ids = [m.id for m in messages]
    by_message: dict[uuid.UUID, list[CitationOut]] = {}
    if ids:
        rows = (
            await session.execute(
                select(Citation, Document.filename)
                .join(Document, Document.id == Citation.document_id)
                .where(Citation.message_id.in_(ids))
                .order_by(Citation.label)
            )
        ).all()
        for citation, filename in rows:
            by_message.setdefault(citation.message_id, []).append(
                CitationOut(
                    id=citation.id,
                    label=citation.label,
                    document_id=citation.document_id,
                    document_name=filename,
                    chunk_id=citation.chunk_id,
                    page_number=citation.page_number,
                    quoted_text=citation.quoted_text,
                    source_position=citation.source_position,
                )
            )
    return [
        MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            status=m.status,
            error=m.error,
            created_at=m.created_at,
            citations=by_message.get(m.id, []),
        )
        for m in messages
    ]


async def fail_stale_streaming_messages(factory: async_sessionmaker[AsyncSession]) -> int:
    """On startup, no generation can still be running: mark leftovers as interrupted."""
    async with factory() as session:
        result = await session.execute(
            update(Message)
            .where(Message.status == MessageStatus.STREAMING.value)
            .values(status=MessageStatus.FAILED.value, error=INTERRUPTED)
        )
        await session.commit()
        return result.rowcount or 0


# ---------- answering ----------


@dataclass(frozen=True)
class Turn:
    conversation_id: uuid.UUID
    notebook_id: uuid.UUID
    user_message_id: uuid.UUID
    assistant_message_id: uuid.UUID
    question: str
    history: list[ChatMessage]


async def prepare_turn(
    session: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    content: str,
) -> Turn:
    """Validate access and persist the user message plus a 'streaming' assistant placeholder."""
    if len(content) > settings.max_question_chars:
        raise AppError(
            f"Message is too long (limit {settings.max_question_chars} characters)",
            code="message_too_long",
            status_code=422,
        )
    conversation = await get_owned_conversation(session, conversation_id, user_id)
    if await session.scalar(
        select(Message.id).where(
            Message.conversation_id == conversation.id,
            Message.status == MessageStatus.STREAMING.value,
        )
    ):
        raise AppError(
            "An answer is already being generated in this conversation",
            code="generation_in_progress",
            status_code=409,
        )

    previous = list(
        (
            await session.scalars(
                select(Message)
                .where(
                    Message.conversation_id == conversation.id,
                    Message.status == MessageStatus.COMPLETED.value,
                )
                .order_by(Message.created_at.desc(), Message.role)
                .limit(settings.history_messages)
            )
        ).all()
    )
    history: list[ChatMessage] = [
        {"role": m.role, "content": m.content} for m in reversed(previous)
    ]

    user_message = Message(
        conversation_id=conversation.id,
        role=MessageRole.USER.value,
        content=content,
        status=MessageStatus.COMPLETED.value,
    )
    assistant = Message(
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT.value,
        content="",
        status=MessageStatus.STREAMING.value,
    )
    session.add_all([user_message, assistant])
    if conversation.title == DEFAULT_TITLE:
        conversation.title = content[:60] + ("…" if len(content) > 60 else "")
    await session.commit()
    return Turn(
        conversation.id, conversation.notebook_id, user_message.id, assistant.id, content, history
    )


async def _finish_message(
    factory: async_sessionmaker[AsyncSession],
    message_id: uuid.UUID,
    *,
    status: MessageStatus,
    content: str,
    error: str | None = None,
    citations: list[dict[str, Any]] | None = None,
) -> list[Citation]:
    async with factory() as session:
        message = await session.get(Message, message_id)
        if message is None:
            return []
        message.status = status.value
        message.content = content
        message.error = error
        rows = [Citation(message_id=message_id, **c) for c in (citations or [])]
        session.add_all(rows)
        await session.execute(
            update(Conversation)
            .where(Conversation.id == message.conversation_id)
            .values(updated_at=func.now())
            .execution_options(synchronize_session=False)
        )
        await session.commit()
        return rows


def _citation_rows(
    sources: list[ContextSource], numbers: list[int], sentences: dict[int, str]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    by_number = {s.number: s.chunk for s in sources}
    for number in numbers:
        chunk = by_number[number]
        rows.append(
            {
                "document_id": chunk.document_id,
                "chunk_id": chunk.chunk_id,
                "label": number,
                "page_number": chunk.page_number,
                "quoted_text": select_quote(chunk.content, sentences.get(number, "")),
                "source_position": chunk.chunk_index,
            }
        )
    return rows


async def run_turn(
    *,
    factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    embedder: EmbeddingProvider,
    llm: LLMProvider,
    turn: Turn,
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    """Yield (event, data) pairs. Always leaves the assistant message completed or failed."""
    yield (
        "message.started",
        {
            "message_id": str(turn.assistant_message_id),
            "user_message_id": str(turn.user_message_id),
        },
    )
    parts: list[str] = []
    finished = False
    inspect = settings.pipeline_inspector_enabled
    try:
        started = time.perf_counter()
        query_vector = await embedder.embed_query(turn.question)
        if inspect:
            yield (
                "trace",
                embed_question_trace(
                    query_vector,
                    model=embedder.model_name,
                    ms=round((time.perf_counter() - started) * 1000),
                    preview_size=settings.inspector_vector_preview,
                ),
            )
        async with factory() as session:
            retrieval = await hybrid_retrieve(
                session,
                notebook_id=turn.notebook_id,
                question=turn.question,
                query_embedding=query_vector,
                top_k=settings.retrieval_top_k,
                candidates=settings.retrieval_candidates,
                rrf_k=settings.retrieval_rrf_k,
                trace_size=settings.inspector_list_size if inspect else 0,
            )
        if inspect and retrieval.trace:
            yield (
                "trace",
                {
                    "stage": "vector_search",
                    "items": retrieval.trace["vector"],
                    "candidates": retrieval.trace["candidates"],
                },
            )
            yield "trace", {"stage": "keyword_search", **retrieval.trace["keyword"]}
            yield "trace", {"stage": "fusion", **retrieval.trace["fusion"]}
        if inspect:
            yield (
                "trace",
                threshold_trace(retrieval.best_similarity, settings.retrieval_min_similarity),
            )

        if not retrieval.chunks or retrieval.best_similarity < settings.retrieval_min_similarity:
            answer = settings.insufficient_answer
            yield "message.delta", {"text": answer}
            await _finish_message(
                factory, turn.assistant_message_id, status=MessageStatus.COMPLETED, content=answer
            )
            finished = True
            yield (
                "message.completed",
                {
                    "message_id": str(turn.assistant_message_id),
                    "content": answer,
                    "citations": [],
                },
            )
            return

        sources = assemble_context(retrieval.chunks, settings.context_max_tokens)
        messages = build_messages(turn.question, sources, turn.history)
        if inspect:
            yield (
                "trace",
                prompt_trace(
                    messages,
                    sources,
                    history_count=len(turn.history),
                    context_max_tokens=settings.context_max_tokens,
                    num_ctx=settings.llm_num_ctx,
                    model=settings.llm_model,
                ),
            )
        generation_started = time.perf_counter()
        async for piece in llm.stream_chat(messages):
            if inspect and not parts:
                first_ms = round((time.perf_counter() - generation_started) * 1000)
                yield "trace", {"stage": "first_token", "ms": first_ms}
            parts.append(piece)
            yield "message.delta", {"text": piece}

        raw = "".join(parts).strip()
        if not raw:
            raise LLMError("The language model returned an empty answer")
        resolved = resolve_markers(raw, len(sources))
        if inspect:
            done_ms = round((time.perf_counter() - generation_started) * 1000)
            yield "trace", {"stage": "generation_done", "ms": done_ms, "characters": len(raw)}
            yield "trace", citations_trace(raw, resolved, sources)
        rows = await _finish_message(
            factory,
            turn.assistant_message_id,
            status=MessageStatus.COMPLETED,
            content=resolved.text,
            citations=_citation_rows(sources, resolved.numbers, resolved.sentences),
        )
        finished = True
        names = {s.chunk.document_id: s.chunk.document_name for s in sources}
        payloads = [
            {
                "id": str(row.id),
                "label": row.label,
                "document_id": str(row.document_id),
                "document_name": names.get(row.document_id, ""),
                "chunk_id": str(row.chunk_id) if row.chunk_id else None,
                "page_number": row.page_number,
                "quoted_text": row.quoted_text,
                "source_position": row.source_position,
            }
            for row in rows
        ]
        for payload in payloads:
            yield "citation", payload
        yield (
            "message.completed",
            {
                "message_id": str(turn.assistant_message_id),
                "content": resolved.text,
                "citations": payloads,
            },
        )
    except (LLMError, EmbeddingError) as exc:
        message = str(exc) if isinstance(exc, LLMError) else "The embedding model failed"
        logger.warning("answer failed", extra={"reason": type(exc).__name__})
        await _finish_message(
            factory,
            turn.assistant_message_id,
            status=MessageStatus.FAILED,
            content="".join(parts),
            error=message,
        )
        finished = True
        yield "message.error", {"code": "generation_failed", "message": message}
    except Exception:  # noqa: BLE001
        logger.exception("unexpected error while answering")
        await _finish_message(
            factory,
            turn.assistant_message_id,
            status=MessageStatus.FAILED,
            content="".join(parts),
            error=GENERIC_ERROR,
        )
        finished = True
        yield "message.error", {"code": "internal_error", "message": GENERIC_ERROR}
    finally:
        if not finished:  # client disconnected or task cancelled mid-stream
            # Starlette cancels this task on disconnect and anyio cancellation is level-triggered:
            # without a shield every await below would be cancelled again and never complete.
            with anyio.CancelScope(shield=True):
                await _finish_message(
                    factory,
                    turn.assistant_message_id,
                    status=MessageStatus.FAILED,
                    content="".join(parts),
                    error=INTERRUPTED,
                )
