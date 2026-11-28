import pytest
from sqlalchemy import text

from app.bootstrap.app_factory import create_app
from app.core.config import load_secrets
from tests.integration.conftest import make_client, register

API = "/api/v1"


async def test_register_sets_httponly_session_cookie_and_returns_user(app):
    async with await make_client(app) as c:
        r = await c.post(
            f"{API}/auth/register",
            json={"email": "New@Example.com", "password": "password123", "display_name": "New"},
        )
        assert r.status_code == 201
        assert r.json()["email"] == "new@example.com"  # normalised
        assert "password" not in r.text and "hash" not in r.text
        set_cookie = r.headers.get_list("set-cookie")
        session_cookie = next(h for h in set_cookie if h.startswith("nb_session="))
        csrf_cookie = next(h for h in set_cookie if h.startswith("nb_csrf="))
        assert "HttpOnly" in session_cookie and "samesite=lax" in session_cookie.lower()
        assert "HttpOnly" not in csrf_cookie  # the frontend must be able to read it


async def test_password_is_stored_hashed_and_token_is_stored_hashed(app, clean_db):
    async with await make_client(app) as c:
        await register(c, "h@example.com", "plaintext-pw-1")
        token = c.cookies.get("nb_session")
    async with clean_db.connect() as conn:
        pw = await conn.scalar(text("SELECT password_hash FROM users"))
        stored = await conn.scalar(text("SELECT token_hash FROM user_sessions"))
    assert pw.startswith("$argon2") and "plaintext-pw-1" not in pw
    assert stored != token and len(stored) == 64


async def test_duplicate_email_conflict(app):
    async with await make_client(app) as c:
        await register(c, "dup@example.com")
        r = await c.post(
            f"{API}/auth/register",
            json={"email": "DUP@example.com", "password": "password123", "display_name": "x"},
        )
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "payload,field",
    [
        ({"email": "not-an-email", "password": "password123", "display_name": "x"}, "email"),
        ({"email": "a@b.co", "password": "password123", "display_name": "   "}, "display_name"),
    ],
)
async def test_register_validation(app, payload, field):
    async with await make_client(app) as c:
        r = await c.post(f"{API}/auth/register", json=payload)
        assert r.status_code == 422
        assert any(field in d["field"] for d in r.json()["error"]["details"])


async def test_weak_password_rejected(app):
    async with await make_client(app) as c:
        r = await c.post(
            f"{API}/auth/register",
            json={"email": "w@example.com", "password": "short", "display_name": "w"},
        )
        assert r.status_code == 422 and r.json()["error"]["code"] == "weak_password"


async def test_login_success_and_wrong_password_is_generic(app):
    async with await make_client(app) as c:
        await register(c, "login@example.com", "right-password")
    async with await make_client(app) as c2:
        bad = await c2.post(
            f"{API}/auth/login", json={"email": "login@example.com", "password": "wrong-password"}
        )
        unknown = await c2.post(
            f"{API}/auth/login", json={"email": "ghost@example.com", "password": "wrong-password"}
        )
        assert bad.status_code == unknown.status_code == 401
        assert bad.json()["error"]["message"] == unknown.json()["error"]["message"]
        ok = await c2.post(
            f"{API}/auth/login", json={"email": "LOGIN@example.com", "password": "right-password"}
        )
        assert ok.status_code == 200
        assert (await c2.get(f"{API}/auth/me")).json()["email"] == "login@example.com"


async def test_me_requires_authentication(app):
    async with await make_client(app) as c:
        r = await c.get(f"{API}/auth/me")
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "unauthorized"


async def test_logout_revokes_session_server_side(app):
    async with await make_client(app) as c:
        await register(c, "out@example.com")
        stolen = c.cookies.get("nb_session")
        assert (await c.post(f"{API}/auth/logout")).status_code == 204
        assert (await c.get(f"{API}/auth/me")).status_code == 401
    async with await make_client(app) as replay:  # the old token must not work anywhere
        replay.cookies.set("nb_session", stolen)
        assert (await replay.get(f"{API}/auth/me")).status_code == 401


async def test_csrf_required_for_state_changes(app):
    async with await make_client(app) as c:
        await register(c, "csrf@example.com")
        good = c.headers.pop("X-CSRF-Token")
        missing = await c.post(f"{API}/notebooks", json={"title": "x"})
        wrong = await c.post(
            f"{API}/notebooks", json={"title": "x"}, headers={"X-CSRF-Token": "bad"}
        )
        assert missing.status_code == wrong.status_code == 403
        assert missing.json()["error"]["code"] == "csrf_failed"
        ok = await c.post(f"{API}/notebooks", json={"title": "x"}, headers={"X-CSRF-Token": good})
        assert ok.status_code == 201
        # Safe methods need no token
        assert (await c.get(f"{API}/notebooks")).status_code == 200


async def test_csrf_token_from_another_session_is_rejected(app):
    async with await make_client(app) as a, await make_client(app) as b:
        await register(a, "a1@example.com")
        await register(b, "b1@example.com")
        r = await a.post(
            f"{API}/notebooks",
            json={"title": "x"},
            headers={"X-CSRF-Token": b.headers["X-CSRF-Token"]},
        )
        assert r.status_code == 403


async def test_expired_session_is_rejected(app, clean_db):
    async with await make_client(app) as c:
        await register(c, "exp@example.com")
        async with clean_db.begin() as conn:
            await conn.execute(
                text("UPDATE user_sessions SET expires_at = now() - interval '1 minute'")
            )
        r = await c.get(f"{API}/auth/me")
        assert r.status_code == 401 and r.json()["error"]["code"] == "session_invalid"


async def test_auth_endpoints_are_rate_limited(clean_db, settings, embedder, llm):
    limited = settings.model_copy(update={"auth_rate_limit_attempts": 3})
    app = create_app(limited, load_secrets(limited), embedder=embedder, llm=llm)
    async with app.router.lifespan_context(app):
        async with await make_client(app) as c:
            codes = [
                (
                    await c.post(f"{API}/auth/login", json={"email": "x@y.co", "password": "p"})
                ).status_code
                for _ in range(5)
            ]
            assert codes[:3] == [401, 401, 401]
            assert codes[3:] == [429, 429]
            r = await c.post(f"{API}/auth/login", json={"email": "x@y.co", "password": "p"})
            assert int(r.headers["Retry-After"]) >= 1


async def test_rate_limit_is_per_client_when_behind_a_trusted_proxy(
    clean_db, settings, embedder, llm
):
    cfg = settings.model_copy(update={"auth_rate_limit_attempts": 2, "trust_forwarded_for": True})
    app = create_app(cfg, load_secrets(cfg), embedder=embedder, llm=llm)
    body = {"email": "x@y.co", "password": "p"}
    async with app.router.lifespan_context(app):
        async with await make_client(app) as c:
            for _ in range(2):
                r = await c.post(
                    f"{API}/auth/login", json=body, headers={"X-Forwarded-For": "1.1.1.1"}
                )
                assert r.status_code == 401
            blocked = await c.post(
                f"{API}/auth/login", json=body, headers={"X-Forwarded-For": "1.1.1.1"}
            )
            other = await c.post(
                f"{API}/auth/login", json=body, headers={"X-Forwarded-For": "2.2.2.2"}
            )
            assert blocked.status_code == 429 and other.status_code == 401


async def test_forwarded_header_is_ignored_unless_proxy_is_trusted(
    clean_db, settings, embedder, llm
):
    cfg = settings.model_copy(update={"auth_rate_limit_attempts": 2, "trust_forwarded_for": False})
    app = create_app(cfg, load_secrets(cfg), embedder=embedder, llm=llm)
    body = {"email": "x@y.co", "password": "p"}
    async with app.router.lifespan_context(app):
        async with await make_client(app) as c:
            codes = [
                (
                    await c.post(
                        f"{API}/auth/login", json=body, headers={"X-Forwarded-For": f"9.9.9.{i}"}
                    )
                ).status_code
                for i in range(4)
            ]
            assert codes == [401, 401, 429, 429]  # spoofed addresses do not reset the limit
