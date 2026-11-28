"""The eval suite runs against the same real-database fixtures as the integration tests."""

from tests.integration.conftest import (  # noqa: F401
    _database,
    app,
    base_settings,
    clean_db,
    client,
    embedder,
    llm,
    notebook,
    other_client,
    settings,
)
