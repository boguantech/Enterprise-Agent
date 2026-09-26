"""Test bootstrap keeps the async SQLAlchemy URL deterministic on dev hosts.

Without this module the first test file that imports ``app.config`` binds
``settings.DATABASE_URL`` (and therefore the shared engine) to whatever the
ambient environment declares — on a developer host that can be another
application's database, which both breaks the run and lets
``table.create(checkfirst=True)`` write into a real schema. DAM already
pins the URL this way; Content mirrors that boundary.

``SECRET_KEY`` and ``ENVIRONMENT`` are pinned for the same reason:
``SECRET_KEY`` has no default any more (the old default was the literal
published in ``.env.example``), and every test process must therefore state
its own. Pinning ``ENVIRONMENT`` to ``test`` keeps the suite off the
production guardrails it deliberately exercises by monkeypatching.
"""
from __future__ import annotations

import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-outside-the-suite")
os.environ.setdefault("ENVIRONMENT", "test")
