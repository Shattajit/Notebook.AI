"""Deterministic test doubles. No network, no model downloads."""

from __future__ import annotations

import io
import math
import re
import zlib
from collections.abc import AsyncIterator

from app.modules.conversations.domain.ports import ChatMessage, LLMError
from app.modules.knowledge.domain.ports import EmbeddingError
from app.modules.knowledge.domain.ranking import keyword_terms

DIMENSIONS = 384


class HashEmbedder:
    """Bag-of-words hashing embedder: texts sharing words get high cosine similarity."""

    model_name = "test-hash-embedder"
    dimensions = DIMENSIONS

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def _vec(self, text: str) -> list[float]:
        vec = [0.0] * DIMENSIONS
        for term in keyword_terms(text, limit=500):
            vec[zlib.crc32(term.encode()) % DIMENSIONS] += 1.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vec(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class FailingEmbedder(HashEmbedder):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingError("boom: internal detail that must not leak")


class WrongDimensionEmbedder(HashEmbedder):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2] for _ in texts]


class EchoLLM:
    """Answers with the first sentence of source [1] and cites it. Records every prompt."""

    model_name = "test-echo"

    def __init__(self, reply: str | None = None) -> None:
        self.reply = reply
        self.prompts: list[list[ChatMessage]] = []

    async def stream_chat(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        self.prompts.append(messages)
        if self.reply is not None:
            text = self.reply
        else:
            body = messages[-1]["content"]
            match = re.search(r"<source [^>]*>\n(.*?)\n</source>", body, re.DOTALL)
            first = re.split(r"(?<=[.!?])\s", match.group(1).strip())[0] if match else "No source."
            text = f"{first} [1]"
        for word in text.split(" "):
            yield word + " "


class FailingLLM:
    model_name = "test-failing"

    async def stream_chat(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        raise LLMError("The local language model is not reachable. Make sure Ollama is running.")
        yield ""  # pragma: no cover - makes this an async generator


class HalfwayLLM:
    """Emits some tokens, then fails."""

    model_name = "test-halfway"

    async def stream_chat(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        yield "Partial answer "
        raise LLMError("The language model took too long to respond")


class SlowLLM:
    """Yields tokens until told to stop; used to test client disconnects."""

    model_name = "test-slow"

    async def stream_chat(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        import asyncio

        for i in range(1000):
            await asyncio.sleep(0.01)
            yield f"word{i} "


def make_pdf(pages: list[str]) -> bytes:
    """Build a minimal valid PDF whose pages contain the given text lines."""
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []
    content_ids: list[int] = []
    for text in pages:
        lines = text.split("\n")
        stream = (
            "BT /F1 12 Tf 72 720 Td 14 TL "
            + " T* ".join(f"({line.replace('(', '[').replace(')', ']')}) Tj" for line in lines)
            + " ET"
        )
        data = stream.encode("latin-1")
        content_ids.append(add(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream"))
    pages_id = len(objects) + len(pages) + 1
    for cid in content_ids:
        page_ids.append(
            add(
                (
                    f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {cid} 0 R >>"
                ).encode()
            )
        )
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode())
    catalog = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode())

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n")
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return out.getvalue()


def make_docx(paragraphs: list[tuple[str, str | None]]) -> bytes:
    """paragraphs: (text, style) where style may be 'Heading 1' or None."""
    from docx import Document

    document = Document()
    for text, style in paragraphs:
        if style and style.startswith("Heading"):
            document.add_heading(text, level=int(style.split()[-1]))
        else:
            document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
