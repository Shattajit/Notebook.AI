"""Imports every ORM model so Base.metadata is complete (used by Alembic, worker and tests)."""

from __future__ import annotations


def import_all_models() -> None:
    from app.modules.conversations import models as _conversations  # noqa: F401
    from app.modules.identity import models as _identity  # noqa: F401
    from app.modules.ingestion import models as _ingestion  # noqa: F401
    from app.modules.knowledge import models as _knowledge  # noqa: F401
    from app.modules.notebooks import models as _notebooks  # noqa: F401
    from app.modules.sources import models as _sources  # noqa: F401
