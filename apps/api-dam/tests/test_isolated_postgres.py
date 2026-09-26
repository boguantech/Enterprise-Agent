"""Real PostgreSQL migration and concurrency checks.

The suite is opt-in because a normal unit-test run must not create databases.
Run with ``DAM_RUN_POSTGRES_INTEGRATION=1`` against the local Compose
PostgreSQL instance.  The fixture creates and drops one uniquely named
database, so no shared DAM schema or Golden Seed rows are modified.
"""
from __future__ import annotations

import os
import secrets
import subprocess
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


pytestmark = pytest.mark.skipif(
    os.getenv("DAM_RUN_POSTGRES_INTEGRATION") != "1",
    reason="set DAM_RUN_POSTGRES_INTEGRATION=1 for isolated real PostgreSQL checks",
)


def _compose(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _psql(database: str, sql: str) -> subprocess.CompletedProcess[str]:
    return _compose(
        "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", database,
        "-v", "ON_ERROR_STOP=1", "-Atc", sql,
    )


def _database_name(database_url: str) -> str:
    return database_url.rsplit("/", 1)[-1]


@pytest.fixture(scope="module")
def isolated_database():
    database = f"dam_it_{secrets.token_hex(6)}"
    created = _psql("postgres", f'CREATE DATABASE "{database}"')
    assert created.returncode == 0, created.stderr
    test_url = database
    env = os.environ.copy()
    env["DATABASE_URL"] = f"postgresql+asyncpg://postgres:postgres@postgres:5432/{database}"
    _run_alembic("upgrade", "head", env=env)
    try:
        yield test_url
    finally:
        _psql("postgres", f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{database}' AND pid <> pg_backend_pid()")
        _psql("postgres", f'DROP DATABASE IF EXISTS "{database}"')


def _run_alembic(*args: str, env: dict[str, str]) -> None:
    # Use the locked DAM image so migration verification exercises the same
    # runtime as Compose.  The temporary database is exposed through Docker's
    # host gateway and is never the shared Golden Seed database.
    result = _compose(
        "run", "--rm", "--no-deps", "-e", f"DATABASE_URL={env['DATABASE_URL']}",
        "dam-migrate", "alembic", *args,
    )
    if result.returncode:
        raise AssertionError(result.stderr)


def test_migrations_repeat_and_recovery_without_rewriting_schema(isolated_database):
    env = os.environ.copy()
    env["DATABASE_URL"] = f"postgresql+asyncpg://postgres:postgres@postgres:5432/{isolated_database}"
    _run_alembic("upgrade", "head", env=env)
    _run_alembic("downgrade", "007", env=env)
    _run_alembic("upgrade", "head", env=env)
    version = _psql(isolated_database, "SELECT version_num FROM dam.alembic_version")
    assert version.returncode == 0 and version.stdout.strip() == "012"
    password_column = _psql(
        isolated_database,
        "SELECT column_name FROM information_schema.columns WHERE table_schema='dam' AND table_name='users' AND column_name='hashed_password'",
    )
    assert password_column.returncode == 0 and password_column.stdout.strip() == ""


def test_workspace_snapshot_hash_unique_constraint_is_atomic_under_concurrency(isolated_database):
    workspace_id = uuid4()
    actor_id = uuid4()
    source_submission_id = uuid4()
    target_id = uuid4()
    snapshot_hash = "d" * 64
    for sql in (
        f"INSERT INTO dam.users (id, email, display_name) VALUES ('{actor_id}', '{actor_id}@example.test', 'Integration actor')",
        f"INSERT INTO dam.workspaces (id, name) VALUES ('{workspace_id}', 'Isolated workspace')",
        f"INSERT INTO dam.workspace_members (id, user_id, workspace_id, dam_role) VALUES ('{uuid4()}', '{actor_id}', '{workspace_id}', 'dam_admin')",
    ):
        result = _psql(isolated_database, sql)
        assert result.returncode == 0, result.stderr

    def insert_once():
        result = _compose(
            "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", isolated_database,
            "-v", "ON_ERROR_STOP=1", "-Atc",
            f"INSERT INTO dam.review_tasks (id, workspace_id, target_type, target_id, source_submission_id, snapshot_hash, created_by) VALUES ('{uuid4()}', '{workspace_id}', 'script', '{target_id}', '{source_submission_id}', '{snapshot_hash}', '{actor_id}')",
        )
        return "committed" if result.returncode == 0 else "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: insert_once(), range(2)))
    assert sorted(outcomes) == ["committed", "conflict"]
