"""Create/status/cleanup an audited Content-only acceptance fixture.

The command is intentionally opt-in.  It must be run with
``CONTENT_ACCEPTANCE_FIXTURES=1`` and a real authenticated acceptance actor
already present in the database.  It never creates a platform account or
issues a platform command.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from uuid import UUID

from app.application.acceptance_fixture import (
    AcceptanceBaseline,
    AcceptanceFixture,
    AcceptanceFixtureFactory,
    AcceptanceFixtureIds,
    AcceptanceLegacyFixture,
    AcceptanceLegacyFixtureIds,
)
from app.database import async_session_factory


def _fixture_from_manifest(payload: dict) -> AcceptanceFixture:
    raw = payload["fixture"]
    ids = AcceptanceFixtureIds(
        run_id=str(raw["run_id"]),
        actor_user_id=UUID(int=0),
        workspace_id=UUID(raw["workspace_id"]),
        offer_id=UUID(raw["offer_id"]),
        creation_id=UUID(raw["creation_id"]),
        publishing_job_id=UUID(raw["publishing_job_id"]),
        review_id=UUID(raw["review_id"]),
        thread_id=UUID(raw["thread_id"]),
        memory_id=UUID(raw["memory_id"]),
    )
    baseline = AcceptanceBaseline(
        workspace_ids={
            str(name): frozenset(UUID(value) for value in values)
            for name, values in dict(payload.get("baseline") or {}).items()
        },
        task_run_ids=frozenset(UUID(value) for value in payload.get("task_run_ids") or []),
    )
    return AcceptanceFixture(ids=ids, baseline=baseline)


def _baseline_from_manifest(payload: dict) -> AcceptanceBaseline:
    return AcceptanceBaseline(
        workspace_ids={
            str(name): frozenset(UUID(value) for value in values)
            for name, values in dict(payload.get("baseline") or {}).items()
        },
        task_run_ids=frozenset(UUID(value) for value in payload.get("task_run_ids") or []),
    )


def _legacy_fixture_from_manifest(payload: dict) -> AcceptanceLegacyFixture:
    raw = payload["fixture"]
    shapes = {item["type"]: item for item in raw["shapes"]}
    orphan = shapes["publishing_job_orphan_creation"]
    ids = AcceptanceLegacyFixtureIds(
        run_id=str(raw["run_id"]),
        actor_user_id=UUID(int=0),
        workspace_id=UUID(raw["workspace_id"]),
        legacy_publishing_job_id=UUID(
            shapes["publishing_job_legacy_approval_status"]["id"]
        ),
        orphan_publishing_job_id=UUID(orphan["id"]),
        missing_creation_id=UUID(orphan["missing_creation_id"]),
        array_creation_id=UUID(
            shapes["creation_structured_content_array"]["id"]
        ),
        scalar_creation_id=UUID(
            shapes["creation_structured_content_scalar"]["id"]
        ),
    )
    return AcceptanceLegacyFixture(ids=ids, baseline=_baseline_from_manifest(payload))


async def _run(args: argparse.Namespace) -> dict:
    factory_manifest = None
    if args.action in {"status", "cleanup", "status-legacy", "cleanup-legacy"}:
        if not args.manifest:
            raise SystemExit("--manifest is required for status and cleanup")
        payload = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        factory_manifest = (
            _legacy_fixture_from_manifest(payload)
            if args.action.endswith("-legacy")
            else _fixture_from_manifest(payload)
        )

    async with async_session_factory() as session:
        factory = AcceptanceFixtureFactory(session, actor_email=args.actor_email)
        if args.action == "create":
            fixture = await factory.create(run_id=args.run_id, platform=args.platform)
            await session.commit()
            result = fixture.manifest()
        elif args.action == "create-legacy":
            fixture = await factory.create_legacy_shapes(run_id=args.run_id)
            await session.commit()
            result = fixture.manifest()
        elif args.action == "status":
            result = {
                "fixture": factory_manifest.ids.as_public_dict(),
                "residual_ids": await factory._residual_ids(factory_manifest.ids),
            }
        elif args.action == "status-legacy":
            result = {
                "fixture": factory_manifest.ids.as_public_dict(),
                "residual_ids": await factory._legacy_residual_ids(factory_manifest.ids),
            }
        elif args.action == "cleanup-legacy":
            result = await factory.cleanup_legacy_shapes(factory_manifest)
        else:
            result = await factory.cleanup(factory_manifest)

    if args.manifest and args.action in {"create", "create-legacy"}:
        path = Path(args.manifest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=(
            "create",
            "status",
            "cleanup",
            "create-legacy",
            "status-legacy",
            "cleanup-legacy",
        ),
    )
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--platform", default="xiaohongshu")
    parser.add_argument("--actor-email", default=None)
    parser.add_argument("--manifest", default=None)
    args = parser.parse_args()
    if args.action in {"create", "create-legacy"} and not args.run_id:
        parser.error(f"{args.action} requires --run-id acceptance-<run-id>")
    print(json.dumps(asyncio.run(_run(args)), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
