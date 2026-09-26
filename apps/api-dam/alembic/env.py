from logging.config import fileConfig
from pathlib import Path
import os

from sqlalchemy import pool, create_engine
from sqlalchemy.engine import Connection
from sqlalchemy import text

from alembic import context

from models.base import Base
import models  # noqa: F401

config = context.config

# 直接读 .env，utf-8-sig 兼容 BOM，避免 pydantic_settings/系统环境变量干扰
_env_path = Path(__file__).resolve().parent.parent / ".env"
_raw_url = os.environ.get("DATABASE_URL")
if not _raw_url:
    with open(_env_path, encoding="utf-8-sig") as _f:
        for _line in _f:
            _line = _line.strip()
            if _line.startswith("DATABASE_URL="):
                _raw_url = _line.split("=", 1)[1].strip("\"'")
                break
if not _raw_url:
    raise RuntimeError(f"DATABASE_URL not found in {_env_path}")

# asyncpg → psycopg2，去掉 asyncpg 专用参数
sync_url = _raw_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://").split("?")[0]
config.set_main_option("sqlalchemy.url", sync_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
        version_table_schema="dam",
        version_table="alembic_version",
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        version_table_schema="dam",
        version_table="alembic_version",
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(
        config.get_main_option("sqlalchemy.url"),
        poolclass=pool.NullPool,
    )
    # Bootstrap only the version-table schema outside the migration
    # transaction. Every revision then runs on a normal transactional
    # connection, so a failed revision can roll back atomically.
    with connectable.connect() as bootstrap:
        bootstrap.execution_options(isolation_level="AUTOCOMMIT").execute(
            text("CREATE SCHEMA IF NOT EXISTS dam")
        )
    with connectable.connect() as connection:
        do_run_migrations(connection)
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
