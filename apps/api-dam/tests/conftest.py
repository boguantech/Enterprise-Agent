"""Test bootstrap keeps the async SQLAlchemy URL deterministic on dev hosts."""
from __future__ import annotations

import os

# Unit tests never inherit a host business database. The opt-in PostgreSQL
# suite owns its disposable database through the existing Compose entrypoint.
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
