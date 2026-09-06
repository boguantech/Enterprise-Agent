#!/usr/bin/env python3
"""Migrate real OpenLucid dev data into the default Content database.

The script is Docker-first and intentionally keeps provider secrets out of
repo-managed seed files. Sensitive DB columns are either redacted or populated
from a local private env file at apply time.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

DATA_TABLES = [
    "users",
    "workspaces",
    "account_quota_policies",
    "offers",
    "knowledge_items",
    "assets",
    "asset_slices",
    "asset_metrics",
    "asset_processing_jobs",
    "brandkits",
    "brandkit_colors",
    "brandkit_fonts",
    "brandkit_asset_links",
    "strategy_units",
    "strategy_unit_knowledge_links",
    "strategy_unit_asset_links",
    "memory_entries",
    "topic_plans",
    "creations",
    "publishing_jobs",
    "workspace_kol_relations",
]

SENSITIVE_TABLES = [
    "llm_configs",
    "model_scene_configs",
    "media_provider_configs",
    "media_capability_defaults",
    "capability_presets",
    "publishing_channels",
    "workspace_feishu_configs",
]

PRESERVED_USER_COLUMNS = [
    "email",
    "hashed_password",
    "is_active",
    "id",
    "created_at",
    "updated_at",
    "is_admin",
    "workspace_id",
    "quota_policy_id",
]

PURGE_TABLES = [
    "content_audit_records",
    "image_generation_jobs",
    "video_generation_jobs",
    "assistant_messages",
    "assistant_threads",
    "assistant_memories",
    "guest_access",
    "task_runs",
    "usage_events",
    *DATA_TABLES,
    *SENSITIVE_TABLES,
]

SECRET_TABLES = {
    "llm_configs": {"api_key"},
    "media_provider_configs": {"credentials"},
    "workspace_feishu_configs": {"app_secret", "bot_verification_token"},
    "publishing_channels": {"auth_config"},
}

COLD_START_TABLES = [
    "offers",
    "knowledge_items",
    "assets",
    "asset_slices",
    "asset_metrics",
    "brandkits",
    "brandkit_colors",
    "brandkit_fonts",
    "brandkit_asset_links",
    "strategy_units",
    "strategy_unit_knowledge_links",
    "strategy_unit_asset_links",
]

FORBIDDEN_COLD_START_NAME_MARKERS = ("acceptance", "mock", "test", "验收", "测试", "模拟")

CHANNEL_SECRET_KEYS = {
    "access_token",
    "app_secret",
    "bot_token",
    "secret",
    "token",
    "verification_token",
    "webhook_secret",
}

PRIVATE_IMAGE_PROVIDER_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, "content-acceptance/openai-image-provider"))
PRIVATE_IMAGE_PRESET_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, "content-acceptance/image-gen-default-preset"))
ACCEPTANCE_USER_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, "content-acceptance/acceptance-admin@example.com"))
# bcrypt hash for the documented browser acceptance password: Acceptance123!
ACCEPTANCE_PASSWORD_HASH = "$2b$12$vk6Kd0NU0RzPqHKXLFQ.Cu4kXI2JKs3K7Vftfyjbv4E1kdreyYfs6"


def run(cmd: list[str], *, input_bytes: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(cmd, input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)


def psql(container: str, user: str, db: str, sql: str) -> str:
    result = run(["docker", "exec", "-i", container, "psql", "-v", "ON_ERROR_STOP=1", "-U", user, "-d", db, "-At"], input_bytes=sql.encode())
    return result.stdout.decode("utf-8", errors="replace")


def psql_restore(container: str, user: str, db: str, sql: bytes) -> None:
    run(["docker", "exec", "-i", container, "psql", "-v", "ON_ERROR_STOP=1", "-U", user, "-d", db], input_bytes=sql)


def existing_tables(container: str, user: str, db: str) -> set[str]:
    output = psql(
        container,
        user,
        db,
        "select tablename from pg_tables where schemaname='public' order by tablename;",
    )
    return {line.strip() for line in output.splitlines() if line.strip()}


def count_rows(container: str, user: str, db: str, tables: list[str]) -> dict[str, int]:
    if not tables:
        return {}
    union = "\nunion all\n".join(
        f"select {sql_literal(table)} as table_name, count(*)::int as row_count from public.{quote_ident(table)}"
        for table in tables
    )
    output = psql(container, user, db, union + ";")
    result: dict[str, int] = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        table, count = line.split("|", 1)
        result[table] = int(count)
    return result


def pg_dump_data(container: str, user: str, db: str, tables: list[str]) -> bytes:
    cmd = [
        "docker",
        "exec",
        "-i",
        container,
        "pg_dump",
        "-U",
        user,
        "-d",
        db,
        "--data-only",
        "--column-inserts",
        "--no-owner",
        "--no-privileges",
    ]
    for table in tables:
        cmd.extend(["--table", f"public.{table}"])
    return run(cmd).stdout


def quote_ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (dict, list)):
        return "'" + json.dumps(value, ensure_ascii=False).replace("'", "''") + "'::jsonb"
    return "'" + str(value).replace("'", "''") + "'"


def fetch_json_rows(container: str, user: str, db: str, table: str, columns: list[str]) -> list[dict[str, Any]]:
    column_sql = ", ".join(quote_ident(c) for c in columns)
    sql = (
        "select coalesce(json_agg(row_to_json(t)), '[]'::json) "
        f"from (select {column_sql} from public.{quote_ident(table)} order by 1) t;"
    )
    output = psql(container, user, db, sql).strip()
    return json.loads(output or "[]")


def fetch_json_query(container: str, user: str, db: str, sql: str) -> list[dict[str, Any]]:
    output = psql(
        container,
        user,
        db,
        f"select coalesce(json_agg(row_to_json(t)), '[]'::json) from ({sql}) t;",
    ).strip()
    return json.loads(output or "[]")


def table_columns(container: str, user: str, db: str, table: str) -> list[str]:
    output = psql(
        container,
        user,
        db,
        (
            "select column_name from information_schema.columns "
            "where table_schema='public' and table_name="
            f"{sql_literal(table)} order by ordinal_position;"
        ),
    )
    return [line.strip() for line in output.splitlines() if line.strip()]


def redact_channel_auth(auth_config: Any) -> Any:
    if not isinstance(auth_config, dict):
        return auth_config
    redacted: dict[str, Any] = {}
    for key, value in auth_config.items():
        if isinstance(value, dict):
            redacted[key] = redact_channel_auth(value)
        elif key.lower() in CHANNEL_SECRET_KEYS:
            redacted[key] = "__SET_IN_PRIVATE_ENV__"
        else:
            redacted[key] = value
    return redacted


def build_sensitive_inserts(args: argparse.Namespace, table_names: list[str]) -> bytes:
    chunks: list[str] = []
    source_tables = existing_tables(args.source_pg_container, args.source_db_user, args.source_db_name)
    target_tables = existing_tables(args.target_pg_container, args.target_db_user, args.target_db_name)
    private_env = load_env_file(Path(args.private_env_file)) if args.private_env_file else {}

    for table in table_names:
        if table not in source_tables or table not in target_tables:
            continue
        columns = table_columns(args.source_pg_container, args.source_db_user, args.source_db_name, table)
        rows = fetch_json_rows(args.source_pg_container, args.source_db_user, args.source_db_name, table, columns)

        if table == "llm_configs":
            if not rows:
                continue
            for row in rows:
                row["api_key"] = "__SET_FROM_PRIVATE_ENV__"
            llm_api_key = private_env_value(private_env, "LLM_API_KEY", "ANTHROPIC_AUTH_TOKEN")
            llm_base_url = private_env_value(private_env, "LLM_BASE_URL", "ANTHROPIC_BASE_URL")
            llm_model = private_env_value(private_env, "LLM_MODEL", "ANTHROPIC_MODEL")
            if llm_api_key:
                active_index = next((i for i, row in enumerate(rows) if row.get("is_active")), 0)
                rows[active_index]["api_key"] = llm_api_key
                rows[active_index]["base_url"] = llm_base_url or rows[active_index].get("base_url")
                rows[active_index]["model_name"] = llm_model or rows[active_index].get("model_name")
                rows[active_index]["provider"] = "openai"
                rows[active_index]["is_active"] = True
        elif table == "media_provider_configs":
            image_provider = build_private_image_provider_row(private_env)
            for row in rows:
                row["credentials"] = {}
                if image_provider and (row.get("provider") == "openai_image" or row.get("provider_code") == "openai_image"):
                    row.update({k: v for k, v in image_provider.items() if k != "id" or not row.get("id")})
                    image_provider = None
            if image_provider:
                rows.append(image_provider)
        elif table == "capability_presets":
            image_preset = build_private_image_preset_row(private_env)
            for row in rows:
                if image_preset and row.get("capability") == "image_gen" and row.get("is_default"):
                    row.update({k: v for k, v in image_preset.items() if k != "id" or not row.get("id")})
                    image_preset = None
            if image_preset:
                rows.append(image_preset)
        elif table == "media_capability_defaults":
            image_default = build_private_image_capability_default_row(private_env)
            for row in rows:
                if image_default and row.get("capability") == "image_gen":
                    row.update(image_default)
                    image_default = None
            if image_default:
                rows.append(image_default)
        elif table == "workspace_feishu_configs":
            if not rows:
                continue
            for row in rows:
                row["app_secret"] = private_env.get("FEISHU_APP_SECRET") or "__SET_IN_PRIVATE_ENV__"
                row["bot_verification_token"] = private_env.get("FEISHU_BOT_VERIFICATION_TOKEN") or "__SET_IN_PRIVATE_ENV__"
        elif table == "publishing_channels":
            if not rows:
                continue
            for row in rows:
                row["auth_config"] = redact_channel_auth(row.get("auth_config"))
        elif not rows:
            continue

        insert_columns = [c for c in columns if c in rows[0]]
        col_sql = ", ".join(quote_ident(c) for c in insert_columns)
        for row in rows:
            values = ", ".join(sql_literal(row.get(c)) for c in insert_columns)
            chunks.append(f"INSERT INTO public.{quote_ident(table)} ({col_sql}) VALUES ({values});")
    return ("\n".join(chunks) + "\n").encode("utf-8")


def private_env_value(env: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = str(env.get(key) or "").strip()
        if value:
            return value
    return ""


def build_private_image_provider_row(env: dict[str, str]) -> dict[str, Any] | None:
    api_key = private_env_value(env, "IMAGE_API_KEY", "OPENAI_IMAGE_API_KEY", "GPT_IMAGE_API_KEY")
    base_url = private_env_value(env, "IMAGE_BASE_URL", "OPENAI_IMAGE_BASE_URL", "GPT_IMAGE_BASE_URL")
    model = private_env_value(env, "IMAGE_MODEL", "OPENAI_IMAGE_MODEL", "GPT_IMAGE_MODEL") or "gpt-image-2"
    if not api_key or not base_url:
        return None
    return {
        "id": PRIVATE_IMAGE_PROVIDER_ID,
        "provider": "openai_image",
        "label": "OpenAI-Compatible Image",
        "credentials": {
            "api_key": api_key,
            "base_url": base_url,
            "model": model,
        },
        "defaults": {},
        "is_active": True,
        "provider_kind": "image",
        "provider_code": "openai_image",
        "display_name_internal": "OpenAI-Compatible Image",
        "is_internal_only": False,
    }


def build_private_image_preset_row(env: dict[str, str]) -> dict[str, Any] | None:
    if not build_private_image_provider_row(env):
        return None
    model = private_env_value(env, "IMAGE_MODEL", "OPENAI_IMAGE_MODEL", "GPT_IMAGE_MODEL") or "gpt-image-2"
    return {
        "id": PRIVATE_IMAGE_PRESET_ID,
        "capability": "image_gen",
        "preset_name": "default-image-gen-openai",
        "provider_config_id": PRIVATE_IMAGE_PROVIDER_ID,
        "model_code": model,
        "voice_id": None,
        "is_default": True,
        "is_active": True,
    }


def build_private_image_capability_default_row(env: dict[str, str]) -> dict[str, Any] | None:
    if not build_private_image_provider_row(env):
        return None
    model = private_env_value(env, "IMAGE_MODEL", "OPENAI_IMAGE_MODEL", "GPT_IMAGE_MODEL") or "gpt-image-2"
    return {
        "capability": "image_gen",
        "provider_config_id": PRIVATE_IMAGE_PROVIDER_ID,
        "model_code": model,
        "voice_id": None,
    }


def load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    env: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip('"').strip("'")
    return env


def mirror_uploads(args: argparse.Namespace) -> None:
    source = Path(args.source_uploads).resolve()
    if not source.exists():
        raise FileNotFoundError(f"source uploads not found: {source}")
    run(["docker", "exec", "-u", "0", args.target_api_container, "sh", "-lc", "mkdir -p /app/uploads && find /app/uploads -mindepth 1 -maxdepth 1 -exec rm -rf {} +"])
    run(["docker", "cp", f"{source}{os.sep}.", f"{args.target_api_container}:/app/uploads/"])
    run(["docker", "exec", "-u", "0", args.target_api_container, "sh", "-lc", "chown -R openlucid:openlucid /app/uploads"])


def build_restore_sql(args: argparse.Namespace, normal_tables: list[str], sensitive_tables: list[str]) -> bytes:
    purge_tables = [t for t in PURGE_TABLES if t in set(normal_tables + sensitive_tables)]
    truncate_sql = "TRUNCATE TABLE\n  " + ",\n  ".join(f"public.{quote_ident(t)}" for t in purge_tables) + "\nRESTART IDENTITY CASCADE;\n\n"
    normal_dump = pg_dump_data(args.source_pg_container, args.source_db_user, args.source_db_name, normal_tables)
    sensitive_sql = build_sensitive_inserts(args, sensitive_tables)
    return b"BEGIN;\n" + truncate_sql.encode("utf-8") + normal_dump + b"\n" + sensitive_sql + b"\nCOMMIT;\n"


def preserved_acceptance_sql(args: argparse.Namespace) -> bytes:
    if not args.preserve_user_email:
        return b""
    target_tables = existing_tables(args.target_pg_container, args.target_db_user, args.target_db_name)
    if "users" not in target_tables or "workspaces" not in target_tables:
        return b""
    email = args.preserve_user_email.lower()
    users = fetch_json_query(
        args.target_pg_container,
        args.target_db_user,
        args.target_db_name,
        (
            "select "
            + ", ".join(quote_ident(c) for c in PRESERVED_USER_COLUMNS)
            + " from public.users where lower(email)="
            + sql_literal(email)
        ),
    )
    if users:
        user_row = users[0]
    else:
        source_email = (args.source_admin_email or "").lower()
        source_users = fetch_json_query(
            args.source_pg_container,
            args.source_db_user,
            args.source_db_name,
            (
                "select "
                + ", ".join(quote_ident(c) for c in PRESERVED_USER_COLUMNS)
                + " from public.users where lower(email)="
                + sql_literal(source_email)
                + " limit 1"
            ),
        )
        if not source_users:
            return b""
        user_row = source_users[0]
        user_row["id"] = ACCEPTANCE_USER_ID
        user_row["email"] = email
        user_row["hashed_password"] = ACCEPTANCE_PASSWORD_HASH
        user_row["is_active"] = True
        user_row["is_admin"] = True
    source_workspace_id = args.preserve_user_workspace_id or source_admin_workspace_id(args)
    if source_workspace_id:
        user_row["workspace_id"] = source_workspace_id
    workspace_id = user_row.get("workspace_id")
    workspaces: list[dict[str, Any]] = []
    workspace_columns: list[str] = []
    if workspace_id and not source_workspace_id:
        workspace_columns = table_columns(args.target_pg_container, args.target_db_user, args.target_db_name, "workspaces")
        workspaces = fetch_json_query(
            args.target_pg_container,
            args.target_db_user,
            args.target_db_name,
            (
                "select "
                + ", ".join(quote_ident(c) for c in workspace_columns)
                + " from public.workspaces where id="
                + sql_literal(workspace_id)
            ),
        )

    chunks: list[str] = []
    if workspaces:
        col_sql = ", ".join(quote_ident(c) for c in workspace_columns)
        values = ", ".join(sql_literal(workspaces[0].get(c)) for c in workspace_columns)
        chunks.append(
            f"INSERT INTO public.workspaces ({col_sql}) VALUES ({values}) "
            "ON CONFLICT (id) DO NOTHING;"
        )
    user_col_sql = ", ".join(quote_ident(c) for c in PRESERVED_USER_COLUMNS)
    user_values = ", ".join(sql_literal(user_row.get(c)) for c in PRESERVED_USER_COLUMNS)
    update_columns = [c for c in PRESERVED_USER_COLUMNS if c not in {"email", "id", "created_at"}]
    update_sql = ", ".join(f"{quote_ident(c)} = EXCLUDED.{quote_ident(c)}" for c in update_columns)
    chunks.append(
        f"INSERT INTO public.users ({user_col_sql}) VALUES ({user_values}) "
        f"ON CONFLICT (email) DO UPDATE SET {update_sql};"
    )
    return ("\n".join(chunks) + "\n").encode("utf-8")


def source_admin_workspace_id(args: argparse.Namespace) -> str | None:
    if not args.source_admin_email:
        return None
    rows = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        "select workspace_id from public.users where lower(email)=" + sql_literal(args.source_admin_email.lower()) + " limit 1",
    )
    if not rows:
        return None
    value = rows[0].get("workspace_id")
    return str(value) if value else None


def _uuid_list_sql(values: list[str]) -> str:
    return ", ".join(sql_literal(str(uuid.UUID(value))) for value in values)


def _rows_for_cold_start_merge(args: argparse.Namespace) -> dict[str, list[dict[str, Any]]]:
    offer_ids = [str(uuid.UUID(value)) for value in args.include_offer_id]
    offer_ids_sql = _uuid_list_sql(offer_ids)
    offers = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        (
            "select * from public.offers where workspace_id="
            + sql_literal(str(uuid.UUID(args.source_workspace_id)))
            + f" and id in ({offer_ids_sql}) order by created_at, id"
        ),
    )
    if {str(row["id"]) for row in offers} != set(offer_ids):
        found = sorted(str(row["id"]) for row in offers)
        raise RuntimeError(f"cold-start offer whitelist mismatch: requested={sorted(offer_ids)}, found={found}")
    forbidden = [
        str(row.get("name") or "")
        for row in offers
        if any(marker in str(row.get("name") or "").lower() for marker in FORBIDDEN_COLD_START_NAME_MARKERS)
    ]
    if forbidden:
        raise RuntimeError(f"cold-start whitelist contains acceptance/mock offers: {forbidden}")

    rows: dict[str, list[dict[str, Any]]] = {"offers": offers}
    rows["knowledge_items"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        f"select * from public.knowledge_items where scope_type='offer' and scope_id in ({offer_ids_sql}) order by created_at, id",
    )
    rows["assets"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        f"select * from public.assets where scope_type='offer' and scope_id in ({offer_ids_sql}) order by created_at, id",
    )
    asset_ids = [str(row["id"]) for row in rows["assets"]]
    asset_ids_sql = _uuid_list_sql(asset_ids) if asset_ids else "NULL"
    rows["asset_slices"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        f"select * from public.asset_slices where asset_id in ({asset_ids_sql}) order by created_at, id",
    )
    rows["asset_metrics"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        f"select * from public.asset_metrics where asset_id in ({asset_ids_sql}) order by id",
    )
    rows["brandkits"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        f"select * from public.brandkits where scope_type='offer' and scope_id in ({offer_ids_sql}) order by created_at, id",
    )
    brandkit_ids = [str(row["id"]) for row in rows["brandkits"]]
    brandkit_ids_sql = _uuid_list_sql(brandkit_ids) if brandkit_ids else "NULL"
    for table in ("brandkit_colors", "brandkit_fonts", "brandkit_asset_links"):
        rows[table] = fetch_json_query(
            args.source_pg_container,
            args.source_db_user,
            args.source_db_name,
            f"select * from public.{quote_ident(table)} where brandkit_id in ({brandkit_ids_sql}) order by id",
        )
    rows["strategy_units"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        (
            "select * from public.strategy_units where workspace_id="
            + sql_literal(str(uuid.UUID(args.source_workspace_id)))
            + f" and offer_id in ({offer_ids_sql}) order by created_at, id"
        ),
    )
    strategy_ids = [str(row["id"]) for row in rows["strategy_units"]]
    strategy_ids_sql = _uuid_list_sql(strategy_ids) if strategy_ids else "NULL"
    knowledge_ids = [str(row["id"]) for row in rows["knowledge_items"]]
    knowledge_ids_sql = _uuid_list_sql(knowledge_ids) if knowledge_ids else "NULL"
    rows["strategy_unit_knowledge_links"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        (
            "select * from public.strategy_unit_knowledge_links "
            f"where strategy_unit_id in ({strategy_ids_sql}) and knowledge_item_id in ({knowledge_ids_sql}) order by id"
        ),
    )
    rows["strategy_unit_asset_links"] = fetch_json_query(
        args.source_pg_container,
        args.source_db_user,
        args.source_db_name,
        (
            "select * from public.strategy_unit_asset_links "
            f"where strategy_unit_id in ({strategy_ids_sql}) and asset_id in ({asset_ids_sql}) order by id"
        ),
    )
    return rows


def _cold_start_insert_sql(args: argparse.Namespace, rows_by_table: dict[str, list[dict[str, Any]]]) -> bytes:
    source_tables = existing_tables(args.source_pg_container, args.source_db_user, args.source_db_name)
    target_tables = existing_tables(args.target_pg_container, args.target_db_user, args.target_db_name)
    target_workspace_id = str(uuid.UUID(args.target_workspace_id))
    chunks = ["BEGIN;"]
    for table in COLD_START_TABLES:
        rows = rows_by_table.get(table) or []
        if not rows:
            continue
        if table not in source_tables or table not in target_tables:
            raise RuntimeError(f"cold-start table missing from source or target: {table}")
        source_columns = table_columns(args.source_pg_container, args.source_db_user, args.source_db_name, table)
        target_columns = set(table_columns(args.target_pg_container, args.target_db_user, args.target_db_name, table))
        columns = [column for column in source_columns if column in target_columns]
        col_sql = ", ".join(quote_ident(column) for column in columns)
        for original in rows:
            row = dict(original)
            if "workspace_id" in columns:
                row["workspace_id"] = target_workspace_id
            values = ", ".join(sql_literal(row.get(column)) for column in columns)
            chunks.append(
                f"INSERT INTO public.{quote_ident(table)} ({col_sql}) VALUES ({values}) ON CONFLICT DO NOTHING;"
            )
    chunks.append("COMMIT;")
    return ("\n".join(chunks) + "\n").encode("utf-8")


def run_cold_start_merge(args: argparse.Namespace) -> dict[str, Any]:
    if not args.source_workspace_id or not args.target_workspace_id or not args.include_offer_id:
        raise RuntimeError(
            "--merge-cold-start requires --source-workspace-id, --target-workspace-id, and at least one --include-offer-id"
        )
    source_tables = existing_tables(args.source_pg_container, args.source_db_user, args.source_db_name)
    target_tables = existing_tables(args.target_pg_container, args.target_db_user, args.target_db_name)
    missing = [table for table in COLD_START_TABLES if table not in source_tables or table not in target_tables]
    if missing:
        raise RuntimeError(f"cold-start source/target schema is missing tables: {missing}")
    target_workspace_id = str(uuid.UUID(args.target_workspace_id))
    target_workspace = fetch_json_query(
        args.target_pg_container,
        args.target_db_user,
        args.target_db_name,
        "select id, name from public.workspaces where id=" + sql_literal(target_workspace_id),
    )
    if len(target_workspace) != 1:
        raise RuntimeError(f"target workspace not found: {target_workspace_id}")
    rows_by_table = _rows_for_cold_start_merge(args)
    offer_names = [str(row["name"]) for row in rows_by_table["offers"]]
    name_sql = ", ".join(sql_literal(name.lower()) for name in offer_names)
    natural_conflicts = fetch_json_query(
        args.target_pg_container,
        args.target_db_user,
        args.target_db_name,
        (
            "select id, name from public.offers where workspace_id="
            + sql_literal(target_workspace_id)
            + f" and lower(name) in ({name_sql})"
            + " and id not in ("
            + _uuid_list_sql([str(row["id"]) for row in rows_by_table["offers"]])
            + ")"
        ),
    )
    if natural_conflicts:
        raise RuntimeError(f"target has same-name offers with different ids: {natural_conflicts}")
    summary: dict[str, Any] = {
        "mode": "merge-cold-start-apply" if args.apply else "merge-cold-start-dry-run",
        "source_workspace_id": str(uuid.UUID(args.source_workspace_id)),
        "target_workspace_id": target_workspace_id,
        "offer_whitelist": [str(row["id"]) for row in rows_by_table["offers"]],
        "offer_names": offer_names,
        "rows_selected": {table: len(rows_by_table.get(table) or []) for table in COLD_START_TABLES},
        "target_counts_before": count_rows(
            args.target_pg_container,
            args.target_db_user,
            args.target_db_name,
            COLD_START_TABLES,
        ),
        "natural_conflicts": natural_conflicts,
        "destructive_statements": 0,
    }
    if args.apply:
        psql_restore(
            args.target_pg_container,
            args.target_db_user,
            args.target_db_name,
            _cold_start_insert_sql(args, rows_by_table),
        )
        summary["target_counts_after"] = count_rows(
            args.target_pg_container,
            args.target_db_user,
            args.target_db_name,
            COLD_START_TABLES,
        )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migrate openlucid-dev runtime DB into reset default Content DB")
    parser.add_argument("--source-pg-container", default="openlucid-dev-postgres-1")
    parser.add_argument("--target-pg-container", default="content-postgres-1")
    parser.add_argument("--target-api-container", default="content-api-1")
    parser.add_argument("--source-db-user", default="openlucid")
    parser.add_argument("--source-db-name", default="openlucid")
    parser.add_argument("--target-db-user", default="content")
    parser.add_argument("--target-db-name", default="content_platform")
    parser.add_argument("--source-uploads", default=str(Path.home() / "Desktop" / "openlucid-dev" / "uploads"))
    parser.add_argument("--private-env-file", default=str(Path.home() / "Desktop" / "openlucid-dev" / ".env"))
    parser.add_argument("--preserve-user-email", default="acceptance-admin@example.com")
    parser.add_argument("--source-admin-email", default="admin@qianyanai.com")
    parser.add_argument("--preserve-user-workspace-id", default="")
    parser.add_argument("--summary-json", default="")
    parser.add_argument("--skip-uploads", action="store_true")
    parser.add_argument("--merge-cold-start", action="store_true", help="incrementally merge whitelisted Offer foundation data without truncating target tables")
    parser.add_argument("--source-workspace-id", default="")
    parser.add_argument("--target-workspace-id", default="")
    parser.add_argument("--include-offer-id", action="append", default=[])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print source/target row counts without changing target")
    mode.add_argument("--apply", action="store_true", help="truncate target tables and import source data")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if shutil.which("docker") is None:
        print("docker is required on PATH", file=sys.stderr)
        return 1
    if not args.apply and not args.dry_run:
        args.dry_run = True

    try:
        if args.merge_cold_start:
            summary = run_cold_start_merge(args)
            if args.summary_json:
                Path(args.summary_json).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        source_tables = existing_tables(args.source_pg_container, args.source_db_user, args.source_db_name)
        target_tables = existing_tables(args.target_pg_container, args.target_db_user, args.target_db_name)
        normal_tables = [t for t in DATA_TABLES if t in source_tables and t in target_tables]
        sensitive_tables = [t for t in SENSITIVE_TABLES if t in source_tables and t in target_tables]
        summary = {
            "mode": "apply" if args.apply else "dry-run",
            "normal_tables": normal_tables,
            "sensitive_tables": sensitive_tables,
            "sensitive_columns": {k: sorted(v) for k, v in SECRET_TABLES.items()},
            "source_counts": count_rows(args.source_pg_container, args.source_db_user, args.source_db_name, normal_tables + sensitive_tables),
            "target_counts_before": count_rows(args.target_pg_container, args.target_db_user, args.target_db_name, normal_tables + sensitive_tables),
            "uploads_source": str(Path(args.source_uploads).resolve()),
            "uploads_target_container": args.target_api_container,
        }
        if args.apply:
            preserved_sql = preserved_acceptance_sql(args)
            restore_sql = build_restore_sql(args, normal_tables, sensitive_tables)
            psql_restore(args.target_pg_container, args.target_db_user, args.target_db_name, restore_sql + preserved_sql)
            if not args.skip_uploads:
                mirror_uploads(args)
            summary["target_counts_after"] = count_rows(args.target_pg_container, args.target_db_user, args.target_db_name, normal_tables + sensitive_tables)
            summary["uploads_copied"] = not args.skip_uploads
        if args.summary_json:
            Path(args.summary_json).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            sys.stdout.buffer.write(exc.stdout)
        if exc.stderr:
            sys.stderr.buffer.write(exc.stderr)
        return exc.returncode or 1
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
