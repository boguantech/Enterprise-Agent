"""Run the Assistant/Content contract tests with an async database driver.

This is a test-only entry point.  It never opens a business session or mutates
application data.  A valid asyncpg URL supplied by the caller is preserved;
an unset, synchronous, or otherwise unsupported URL selects the in-memory
aiosqlite fixture so the standard local test command remains deterministic.
The synchronous-driver rejection remains covered by the separate negative
command documented in the change evidence.
"""

from __future__ import annotations

import os
import subprocess
import sys
from urllib.parse import urlsplit


TESTS = (
    "tests/test_assistant_pi_runtime_memory.py",
    "tests/test_content_acceptance_fixture.py",
    "tests/test_content_acceptance_surfaces.py",
)


def _resolve_database_url(raw: str | None) -> tuple[str, str]:
    if raw:
        scheme = urlsplit(raw).scheme.lower()
        if scheme in {"postgresql+asyncpg", "postgres+asyncpg"}:
            return raw, "asyncpg-preserved"
        if scheme in {"postgresql", "postgres"} or scheme.startswith(
            ("postgresql+", "postgres+")
        ):
            return "sqlite+aiosqlite:///:memory:", "sqlite-async-fixture-for-sync-driver"
    return "sqlite+aiosqlite:///:memory:", "sqlite-async-fixture-default"


def main() -> int:
    database_url, mode = _resolve_database_url(os.environ.get("DATABASE_URL"))
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url
    stream = sys.stdout if mode == "asyncpg-preserved" else sys.stderr
    print(f"DATABASE_URL_MODE={mode}", file=stream)
    if mode != "asyncpg-preserved":
        print(
            "Using sqlite+aiosqlite test fixture; no synchronous URL was rewritten or used.",
            file=sys.stderr,
        )
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *TESTS],
        env=environment,
        check=False,
    )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
