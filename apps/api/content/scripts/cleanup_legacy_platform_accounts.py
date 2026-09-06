from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select

from app.application.platform_account_runtime import account_profile_ref
from app.database import async_session_factory
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun


LEGACY_AUTH_TYPES = {"api_token", "cookie", "manual"}


def _is_legacy(account: PlatformAccount) -> bool:
    if account.auth_type in LEGACY_AUTH_TYPES:
        return True
    if account.auth_type != "browser_profile":
        return True
    meta = account.credential_meta if isinstance(account.credential_meta, dict) else {}
    stored = str(meta.get("browser_profile") or "").strip()
    if not stored:
        return False
    try:
        return Path(stored).resolve() != Path(account_profile_ref(account)).resolve()
    except OSError:
        return True


def _task_matches(task: TaskRun, account_ids: set[str]) -> bool:
    if task.entity_type == "platform_account" and str(task.entity_id) in account_ids:
        return True
    params = task.params if isinstance(task.params, dict) else {}
    return str(params.get("platform_account_id") or "") in account_ids


async def run(*, execute: bool) -> dict[str, Any]:
    async with async_session_factory() as session:
        accounts = list((await session.execute(select(PlatformAccount))).scalars().all())
        legacy_accounts = [account for account in accounts if _is_legacy(account)]
        account_ids = {str(account.id) for account in legacy_accounts}
        tasks = list((await session.execute(select(TaskRun))).scalars().all())
        related_tasks = [task for task in tasks if _task_matches(task, account_ids)]
        result = {
            "legacy_account_count": len(legacy_accounts),
            "related_task_run_count": len(related_tasks),
            "account_ids": sorted(account_ids),
            "execute": execute,
        }
        if execute and account_ids:
            await session.execute(delete(TaskRun).where(TaskRun.id.in_([task.id for task in related_tasks])))
            await session.execute(delete(PlatformAccount).where(PlatformAccount.id.in_([account.id for account in legacy_accounts])))
            await session.commit()
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview or remove legacy Content platform accounts.")
    parser.add_argument("--execute", action="store_true", help="Commit the cleanup; without it the command is preview-only.")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(execute=args.execute)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
