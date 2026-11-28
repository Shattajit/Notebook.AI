import io
import zipfile

import pytest

from app.modules.identity.security import (
    csrf_token_for,
    hash_password,
    hash_token,
    new_session_token,
    tokens_match,
    verify_password,
)
from app.modules.sources.validation import safe_filename, validate_upload
from app.shared.infrastructure.rate_limit import InMemoryRateLimiter
from app.shared.infrastructure.storage import LocalFileStorage
from app.shared.kernel.errors import AppError, UnsupportedMediaError
from tests.fakes import make_docx, make_pdf

ALLOWED = ["pdf", "docx", "txt", "md"]


def check(name: str, data: bytes, max_bytes: int = 1024 * 1024):
    return validate_upload(
        name,
        data,
        allowed_extensions=ALLOWED,
        max_bytes=max_bytes,
        max_uncompressed_bytes=10_000_000,
    )


# ---- passwords / tokens ----
def test_password_roundtrip_and_wrong_password():
    hashed = hash_password("s3cret-pass")
    assert hashed != "s3cret-pass" and hashed.startswith("$argon2")
    assert verify_password("s3cret-pass", hashed)
    assert not verify_password("wrong", hashed)


def test_unknown_user_never_verifies():
    assert not verify_password("anything", None)


def test_session_tokens_are_unique_and_hashed():
    a, b = new_session_token(), new_session_token()
    assert a != b and len(a) >= 40
    assert hash_token(a) != a and len(hash_token(a)) == 64


def test_csrf_token_is_bound_to_session_and_secret():
    t = csrf_token_for("secret", "session-a")
    assert t == csrf_token_for("secret", "session-a")
    assert t != csrf_token_for("secret", "session-b")
    assert t != csrf_token_for("other", "session-a")
    assert tokens_match(t, t) and not tokens_match(t, "x")


# ---- rate limiter ----
def test_rate_limiter_blocks_after_limit_per_key():
    limiter = InMemoryRateLimiter(max_attempts=2, window_seconds=60)
    assert limiter.check("a") is None
    assert limiter.check("a") is None
    assert limiter.check("a") > 0
    assert limiter.check("b") is None


# ---- filenames ----
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\x\\evil.pdf", "evil.pdf"),
        ("report<script>.pdf", "report_script_.pdf"),
        ("..", "document"),
        ("   ", "document"),
        ("na\x00me.txt", "na_me.txt"),
    ],
)
def test_safe_filename(raw, expected):
    assert safe_filename(raw) == expected


def test_safe_filename_length_is_capped_and_keeps_extension():
    name = safe_filename("a" * 500 + ".pdf")
    assert len(name) <= 200 and name.endswith(".pdf")


# ---- upload validation ----
def test_valid_files_accepted():
    assert check("a.pdf", make_pdf(["hello world"])).mime_type == "application/pdf"
    assert check("a.docx", make_docx([("hi there", None)])).extension == "docx"
    assert check("a.txt", b"plain text").extension == "txt"
    assert check("notes.MD", b"# hi").extension == "md"


def test_empty_file_rejected():
    with pytest.raises(AppError, match="empty"):
        check("a.txt", b"")


def test_too_large_rejected():
    with pytest.raises(AppError) as exc:
        check("a.txt", b"x" * 100, max_bytes=50)
    assert exc.value.status_code == 413


@pytest.mark.parametrize("name", ["a.exe", "a.html", "a.pdf.exe", "noext", "a.js"])
def test_disallowed_extensions_rejected(name):
    with pytest.raises(UnsupportedMediaError):
        check(name, b"data")


def test_extension_must_match_signature():
    with pytest.raises(UnsupportedMediaError, match="PDF"):
        check("fake.pdf", b"<html>not a pdf</html>")
    with pytest.raises(UnsupportedMediaError, match="DOCX"):
        check("fake.docx", b"%PDF-1.4 not a docx")


def test_docx_must_be_a_real_word_archive():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("hello.txt", "hi")
    with pytest.raises(UnsupportedMediaError, match="DOCX"):
        check("a.docx", buffer.getvalue())


def test_zip_bomb_rejected_by_uncompressed_size():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", b"0" * 5_000_000)
    data = buffer.getvalue()
    assert len(data) < 50_000  # tiny on the wire, huge when expanded
    with pytest.raises(UnsupportedMediaError, match="unsafe size"):
        validate_upload(
            "bomb.docx",
            data,
            allowed_extensions=ALLOWED,
            max_bytes=1_000_000,
            max_uncompressed_bytes=1_000_000,
        )


def test_binary_and_non_utf8_text_rejected():
    with pytest.raises(UnsupportedMediaError):
        check("a.txt", b"abc\x00def")
    with pytest.raises(UnsupportedMediaError, match="UTF-8"):
        check("a.txt", "caf\xe9".encode("latin-1"))


# ---- storage ----
async def test_storage_roundtrip_and_traversal_blocked(tmp_path):
    storage = LocalFileStorage(tmp_path)
    await storage.save("nb/file.txt", b"data")
    assert await storage.read("nb/file.txt") == b"data"
    with pytest.raises(ValueError):
        await storage.read("../outside.txt")
    with pytest.raises(ValueError):
        await storage.save("../../evil.txt", b"x")
    await storage.delete("nb/file.txt")
    await storage.delete("nb/file.txt")  # idempotent
