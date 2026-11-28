import json

import pytest

from app.core.config import MissingSecretError, Settings, database_url, load_secrets


def test_secrets_from_env_only():
    s = load_secrets(Settings(secrets_file=None), env={"DB_PASSWORD": "a", "SESSION_SECRET": "b"})
    assert s.db_password.get_secret_value() == "a"


def test_secrets_from_file_and_env_overrides(tmp_path):
    f = tmp_path / "secrets.json"
    f.write_text(json.dumps({"db_password": "file", "session_secret": "file"}))
    s = load_secrets(Settings(secrets_file=f), env={"DB_PASSWORD": "env"})
    assert s.db_password.get_secret_value() == "env"
    assert s.session_secret.get_secret_value() == "file"


def test_missing_secret_fails_fast_with_names():
    with pytest.raises(MissingSecretError, match="db_password"):
        load_secrets(Settings(secrets_file=None), env={})


def test_missing_secrets_file_fails(tmp_path):
    with pytest.raises(MissingSecretError):
        load_secrets(Settings(secrets_file=tmp_path / "nope.json"), env={})


def test_secret_not_leaked_in_repr(secrets):
    assert "test-password" not in repr(secrets)


def test_database_url_built_from_settings(settings, secrets):
    url = database_url(settings, secrets)
    assert url.drivername == "postgresql+asyncpg"
    assert url.host == "127.0.0.1" and url.database == "notebook_ai"
