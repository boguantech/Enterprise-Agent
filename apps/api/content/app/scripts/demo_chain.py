"""Real prediction + review-chain driver for the D14-D32 demo decisions (D27/D32).

Why this exists
---------------
``docs/playbook/browser-click-acceptance-human.md`` §0.2.2 decides that the
demo dataset must contain **real** prediction snapshots and a **real** DAM
review chain:

* **D15 / D27** — never fabricate. A prediction snapshot only exists because
  Oransim actually answered; ``input_snapshot_hash`` is computed by
  ``prediction_service.py`` and is never hand-written. Persona runs that come
  back ``source=mock-fallback`` are failures, not successes
  (``prediction_service.py`` blacklists ``mock``/``synthetic``/``fallback``/
  ``mock-fallback``).
* **D32** — a ``confirmed`` script submission must arrive through the real
  C-01 chain: Content freezes an immutable submission, queues
  ``dam.review.submit``, DAM creates a ``ReviewTask``, DAM approves it, and the
  signed ``review.callback`` flips Content's ``PublishingJob`` to
  ``approval_status=confirmed``. Writing ``confirmed`` straight into the
  database is forbidden, so this script never does it.

Everything it creates is identifiable (``uuid5`` keys from a fixed namespace,
``source_app='demo_chain'``, ``demo-chain:`` title prefix) and reversibly
removed by ``cleanup``. The exact row ids it creates are appended to a ledger
file on the durable ``content-uploads`` volume so the two pre-existing
``publishing_jobs`` bindings (which do not belong to a demo Creation) stay
findable.

Commands
--------
``scene``    bind the governed ``oransim_prediction``/``text_llm`` scene to the
             approved provider so a real Persona provider resolves.
``fast``     real ``lightgbm_fast`` predictions through the product task queue.
``bind``     create ``publishing_prediction_snapshots`` rows for existing jobs.
``persona``  real ``lightgbm_persona_accuracy`` prediction (needs a real LLM).
``dam``      the D32 C-01 chain (submit -> DAM ReviewTask -> approve -> callback).
``status``   read-only readback of every fact above.
``cleanup``  delete exactly the rows this script created.

Run with::

    docker compose exec content-api python -m app.scripts.demo_chain status
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select

from app.adapters.dam_contract import DamContractError, get_dam_contract_client
from app.application import setting_service
from app.application.dam_identity_service import dam_binding_resolver
from app.application.prediction_service import (
    _resolve_platform,
    freeze_publishing_prediction_snapshot,
)
from app.application.task_service import enqueue_task
from app.database import async_session_factory
from app.models.creation import Creation
from app.models.llm_config import LLMConfig
from app.models.prediction_snapshot import (
    PredictionSnapshot,
    PublishingPredictionSnapshot,
)
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.setting import LLMSceneConfigsUpdate, SceneConfigUpdate

# Fixed namespace: never change it, or every re-run duplicates the dataset.
DEMO_CHAIN_NAMESPACE = uuid.UUID("b6f0f1c8-6a2d-4f0b-9c31-5c8a7d2e9f41")

TITLE_PREFIX = "demo-chain:"
SOURCE_APP = "demo_chain"
PERSONA_PROFILE = "lightgbm_persona_accuracy"
FAST_PROFILE = "lightgbm_fast"

CONTENT_API_BASE = "http://127.0.0.1:8001"
GOLDEN_SECRETS_PATH = Path("/golden-secrets/providers.env")
LEDGER_PATH = Path("/app/uploads/demo-chain/ledger.json")

CONTENT_ADMIN_EMAIL = "golden.clone-admin@golden.internal"
DAM_REVIEWER_EMAIL = "golden.dam-only@golden.internal"

DEFAULT_TASK_TIMEOUT_SECONDS = 300
PERSONA_TASK_TIMEOUT_SECONDS = 900
REVIEW_TASK_TIMEOUT_SECONDS = 180
CALLBACK_TIMEOUT_SECONDS = 120
POLL_INTERVAL_SECONDS = 2.0

SCRIPT_BODY = (
    "【钩子】下午四点，办公室的你在工位上饿到走神。"
    "【正文】现拌沙拉，出餐前 30 秒才拌汁，菜叶到手不发水；"
    "当日鲜配蔬菜，明档现拌看得见。本次投放聚焦「轻负担加餐 + 现场制作」两个利益点。"
    "【CTA】到店咨询今日口味，午间时段优先出餐。"
)


def _demo_id(*parts: str) -> uuid.UUID:
    return uuid.uuid5(DEMO_CHAIN_NAMESPACE, "|".join(parts))


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, default=str))


# --------------------------------------------------------------------------- #
# Ledger (durable, so pre-existing job bindings stay cleanup-able)
# --------------------------------------------------------------------------- #


def _read_ledger() -> dict[str, Any]:
    try:
        return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {
            "namespace": str(DEMO_CHAIN_NAMESPACE),
            "creations": [],
            "publishing_jobs": [],
            "publishing_prediction_snapshots": [],
        }


def _write_ledger(ledger: dict[str, Any]) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(
        json.dumps(ledger, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )


def _ledger_add(key: str, values: list[Any]) -> None:
    ledger = _read_ledger()
    existing = [str(item) for item in ledger.get(key, [])]
    for value in values:
        if str(value) not in existing:
            existing.append(str(value))
    ledger[key] = existing
    ledger["updated_at"] = _utcnow().isoformat()
    _write_ledger(ledger)


# --------------------------------------------------------------------------- #
# Data helpers
# --------------------------------------------------------------------------- #


async def _clone_context(db) -> tuple[Workspace, User]:
    """The non-test Workspace and its Workspace admin, from the golden seed."""
    admin = (
        await db.execute(select(User).where(User.email == CONTENT_ADMIN_EMAIL))
    ).scalar_one_or_none()
    if admin is None or admin.workspace_id is None:
        raise RuntimeError(f"{CONTENT_ADMIN_EMAIL} is missing from the golden dataset")
    workspace = await db.get(Workspace, admin.workspace_id)
    if workspace is None:
        raise RuntimeError("golden.clone-admin Workspace is missing")
    if workspace.is_test:
        # prediction_service.py refuses Persona in test Workspaces.
        raise RuntimeError("golden.clone-admin Workspace must not be a test Workspace")
    return workspace, admin


async def _dam_reviewer(db) -> User:
    reviewer = (
        await db.execute(select(User).where(User.email == DAM_REVIEWER_EMAIL))
    ).scalar_one_or_none()
    if reviewer is None or reviewer.dam_actor_id is None:
        raise RuntimeError(f"{DAM_REVIEWER_EMAIL} has no DAM Actor binding")
    return reviewer


async def _ensure_demo_creation(
    db,
    *,
    workspace: Workspace,
    key: str,
    title: str,
    content_type: str,
    platform_id: str,
    extra_structured: dict[str, Any] | None = None,
) -> Creation:
    creation_id = _demo_id("creation", key)
    creation = await db.get(Creation, creation_id)
    structured = {
        "platform_id": platform_id,
        "platform": platform_id,
        "script_body": SCRIPT_BODY,
        "content_type": "video",
    }
    structured.update(extra_structured or {})
    if creation is None:
        creation = Creation(
            id=creation_id,
            workspace_id=workspace.id,
            title=f"{TITLE_PREFIX}{title}",
            content=SCRIPT_BODY,
            content_type=content_type,
            tags=["demo-chain", "acceptance"],
            source_app=SOURCE_APP,
            source_note="D27/D32 demo chain fixture (idempotent uuid5)",
            structured_content=structured,
        )
        db.add(creation)
    else:
        creation.workspace_id = workspace.id
        creation.title = f"{TITLE_PREFIX}{title}"
        creation.content = SCRIPT_BODY
        creation.content_type = content_type
        creation.structured_content = structured
    await db.commit()
    _ledger_add("creations", [creation.id])
    return creation


async def _prediction_task(
    db,
    *,
    creation: Creation,
    platform: str,
    task_params: dict[str, Any] | None = None,
) -> TaskRun:
    params: dict[str, Any] = {
        "platform": platform,
        "category": "轻食",
        "kol_niche": "food",
        "total_budget": 25000,
        "duration_sec": 15.0,
        "demo_chain": True,
    }
    params.update(task_params or {})
    task = await enqueue_task(
        db,
        task_type="predict.oransim",
        entity_type="creation",
        entity_id=creation.id,
        params=params,
        unique_key=f"predict.oransim:{creation.id}",
        max_attempts=2,
    )
    await db.commit()
    return task


async def _wait_task(task_id: uuid.UUID, *, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        async with async_session_factory() as session:
            task = await session.get(TaskRun, task_id)
            if task is not None:
                last = {
                    "id": str(task.id),
                    "status": task.status,
                    "attempts": task.attempts,
                    "error_message": task.error_message,
                }
        if last.get("status") in {"completed", "failed", "cancelled"}:
            return last
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    last["timed_out"] = True
    return last


async def _snapshot_for(creation_id: uuid.UUID, profile: str) -> dict[str, Any] | None:
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(PredictionSnapshot)
                .where(
                    PredictionSnapshot.creation_id == creation_id,
                    PredictionSnapshot.profile == profile,
                )
                .order_by(PredictionSnapshot.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        return {
            "id": str(row.id),
            "creation_id": str(row.creation_id),
            "profile": row.profile,
            "mode": row.mode,
            "platform": row.platform,
            "status": row.status,
            "model_version": row.model_version,
            "feature_version": row.feature_version,
            "input_snapshot_hash": row.input_snapshot_hash,
            "input_snapshot_hash_len": len(row.input_snapshot_hash or ""),
            "persona_source": row.persona_source,
            "failure_source": row.failure_source,
            "persona_provenance_count": len(row.persona_provenance or []),
            "persona_calibration": (row.prediction or {}).get("persona_calibration"),
            "roi_p50": (row.prediction or {}).get("roi_p50"),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }


async def _set_profile(db, *, workspace_id: uuid.UUID, profile: str) -> dict[str, Any]:
    before = await setting_service.get_workspace_prediction_settings(db, workspace_id)
    if str(before.effective.prediction_profile.value) != profile:
        await setting_service.update_workspace_prediction_settings(
            db, workspace_id, {"prediction_profile": profile}
        )
        await db.commit()
    after = await setting_service.get_workspace_prediction_settings(db, workspace_id)
    return {
        "requested": profile,
        "before": str(before.effective.prediction_profile.value),
        "after": str(after.effective.prediction_profile.value),
        "source": after.source,
        "changed": str(before.effective.prediction_profile.value) != str(after.effective.prediction_profile.value),
    }


# --------------------------------------------------------------------------- #
# HTTP product-path helpers
# --------------------------------------------------------------------------- #


def _golden_password() -> str:
    env_password = os.environ.get("DEMO_CHAIN_PASSWORD")
    if env_password:
        return env_password
    if not GOLDEN_SECRETS_PATH.is_file():
        raise RuntimeError(
            "Golden Seed private providers.env is not mounted; pass DEMO_CHAIN_PASSWORD"
        )
    for raw_line in GOLDEN_SECRETS_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("GOLDEN_SEED_ACCOUNT_PASSWORD="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("GOLDEN_SEED_ACCOUNT_PASSWORD is not present in providers.env")


async def _signin() -> str:
    async with httpx.AsyncClient(base_url=CONTENT_API_BASE, timeout=30) as client:
        response = await client.post(
            "/api/v1/auth/signin",
            json={"email": CONTENT_ADMIN_EMAIL, "password": _golden_password()},
        )
        response.raise_for_status()
        return str(response.json()["access_token"])


def _auth_headers(token: str, workspace_id: uuid.UUID) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Workspace-Id": str(workspace_id),
    }


async def _api_call(
    method: str,
    path: str,
    *,
    token: str,
    workspace_id: uuid.UUID,
    json_body: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    async with httpx.AsyncClient(base_url=CONTENT_API_BASE, timeout=120) as client:
        response = await client.request(
            method,
            path,
            json=json_body,
            headers=_auth_headers(token, workspace_id),
        )
        try:
            payload: Any = response.json()
        except ValueError:
            payload = response.text[:800]
        return response.status_code, payload


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #


async def cmd_scene() -> dict[str, Any]:
    async with async_session_factory() as db:
        providers = (
            await db.execute(
                select(LLMConfig).where(
                    LLMConfig.is_active.is_(True), LLMConfig.is_approved.is_(True)
                )
            )
        ).scalars().all()
        if len(providers) != 1:
            raise RuntimeError(
                f"expected exactly one active+approved LLM provider, found {len(providers)}"
            )
        provider = providers[0]
        before = await setting_service.get_llm_config_for_scene(
            db, "oransim_prediction", "text_llm"
        )
        await setting_service.update_scene_configs(
            db,
            LLMSceneConfigsUpdate(
                updates=[
                    SceneConfigUpdate(
                        scene_key="oransim_prediction",
                        model_type="text_llm",
                        config_id=str(provider.id),
                        model_name=provider.model_name,
                    )
                ]
            ),
        )
        after = await setting_service.get_llm_config_for_scene(
            db, "oransim_prediction", "text_llm"
        )
        workspace, _admin = await _clone_context(db)
        resolved = await setting_service.resolve_prediction_llm_config(db, workspace.id)
        return {
            "command": "scene",
            "provider": {
                "id": str(provider.id),
                "label": provider.label,
                "provider": provider.provider,
                "base_url": provider.base_url,
                "model_name": provider.model_name,
                "api_key_present": bool(provider.api_key),
            },
            "scene_before": None if before is None else before.model_name,
            "scene_after": None if after is None else {"model": after.model_name, "source": after.source},
            "resolved_for_workspace": None
            if resolved is None
            else {
                "provider": resolved.provider,
                "model": resolved.model_name,
                "base_url": resolved.base_url,
                "api_key_present": bool(resolved.api_key),
                "source": resolved.source,
            },
        }


async def cmd_fast() -> dict[str, Any]:
    async with async_session_factory() as db:
        workspace, _admin = await _clone_context(db)
        profile = await _set_profile(db, workspace_id=workspace.id, profile=FAST_PROFILE)
        plan: list[dict[str, Any]] = []
        for key, title, platform in (
            ("fast", "lightgbm_fast", "xiaohongshu"),
            ("script-review", "script review submission", "xiaohongshu"),
        ):
            creation = await _ensure_demo_creation(
                db,
                workspace=workspace,
                key=key,
                title=title,
                content_type="script",
                platform_id=platform,
            )
            task = await _prediction_task(db, creation=creation, platform=platform)
            plan.append(
                {
                    "creation_id": str(creation.id),
                    "title": creation.title,
                    "content_type": creation.content_type,
                    "platform": platform,
                    "task_id": str(task.id),
                }
            )
        workspace_profile = profile

    payload: dict[str, Any] = {
        "command": "fast",
        "workspace_profile": workspace_profile,
        "runs": [],
    }
    for item in plan:
        task = await _wait_task(uuid.UUID(item["task_id"]), timeout=DEFAULT_TASK_TIMEOUT_SECONDS)
        snapshot = await _snapshot_for(uuid.UUID(item["creation_id"]), FAST_PROFILE)
        payload["runs"].append({**item, "task": task, "snapshot": snapshot})
    return payload


async def cmd_persona() -> dict[str, Any]:
    async with async_session_factory() as db:
        workspace, _admin = await _clone_context(db)
        profile = await _set_profile(db, workspace_id=workspace.id, profile=PERSONA_PROFILE)
        creation = await _ensure_demo_creation(
            db,
            workspace=workspace,
            key="persona",
            title="lightgbm_persona_accuracy",
            content_type="script",
            platform_id="douyin",
        )
        task = await _prediction_task(db, creation=creation, platform="douyin")
        creation_id = creation.id
        task_id = task.id

    task_state = await _wait_task(task_id, timeout=PERSONA_TASK_TIMEOUT_SECONDS)
    snapshot = await _snapshot_for(creation_id, PERSONA_PROFILE)
    return {
        "command": "persona",
        "workspace_profile": profile,
        "creation_id": str(creation_id),
        "task": task_state,
        "snapshot": snapshot,
    }


async def cmd_bind() -> dict[str, Any]:
    """Bind existing PublishingJobs to real PredictionSnapshots (product hook)."""
    async with async_session_factory() as db:
        # The job-level binding uses the numeric LightGBM route, so force the
        # Workspace back off the Persona profile before queueing any work.
        clone_workspace, _admin = await _clone_context(db)
        profile = await _set_profile(
            db, workspace_id=clone_workspace.id, profile=FAST_PROFILE
        )
        jobs = (
            await db.execute(select(PublishingJob).order_by(PublishingJob.created_at.asc()))
        ).scalars().all()
        results: list[dict[str, Any]] = []
        todo: list[tuple[PublishingJob, Creation, str]] = []
        for job in jobs:
            creation = await db.get(Creation, job.creation_id)
            platform = job.source_platform_id or (job.payload_snapshot or {}).get("source_platform_id")
            entry: dict[str, Any] = {
                "publishing_job_id": str(job.id),
                "creation_id": str(creation.id) if creation else None,
                "platform": platform,
                "approval_status": job.approval_status,
            }
            if creation is None:
                entry["skipped"] = "creation_missing"
                results.append(entry)
                continue
            try:
                normalized = _resolve_platform(platform)
            except ValueError as exc:
                entry["skipped"] = f"unsupported_oransim_platform: {exc}"
                results.append(entry)
                continue
            entry["normalized_platform"] = normalized
            has_snapshot = await _snapshot_for(creation.id, FAST_PROFILE)
            entry["existing_fast_snapshot_id"] = (has_snapshot or {}).get("id")
            if has_snapshot is None:
                todo.append((job, creation, str(platform)))
            results.append(entry)

    # Queue the missing real predictions first, then bind.
    queued: list[dict[str, Any]] = []
    for job, creation, platform in todo:
        async with async_session_factory() as db:
            refreshed = await db.get(Creation, creation.id)
            if refreshed is None:
                continue
            try:
                task = await _prediction_task(db, creation=refreshed, platform=platform)
            except ValueError as exc:
                queued.append({"creation_id": str(creation.id), "error": str(exc)})
                continue
            queued.append({"creation_id": str(creation.id), "task_id": str(task.id)})
    for item in queued:
        if "task_id" not in item:
            continue
        item["task"] = await _wait_task(
            uuid.UUID(item["task_id"]), timeout=DEFAULT_TASK_TIMEOUT_SECONDS
        )

    bound: list[dict[str, Any]] = []
    async with async_session_factory() as db:
        for job, creation, _platform in todo:
            live_creation = await db.get(Creation, creation.id)
            live_job = await db.get(PublishingJob, job.id)
            if live_creation is None or live_job is None:
                continue
            try:
                binding = await freeze_publishing_prediction_snapshot(
                    db,
                    job=live_job,
                    creation=live_creation,
                    platform=str(job.source_platform_id),
                )
            except (ValueError, DamContractError) as exc:
                bound.append(
                    {
                        "publishing_job_id": str(job.id),
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
                continue
            if binding is None:
                bound.append(
                    {
                        "publishing_job_id": str(job.id),
                        "error": "no completed snapshot matched this job platform",
                    }
                )
                continue
            bound.append(
                {
                    "id": str(binding.id),
                    "publishing_job_id": str(binding.publishing_job_id),
                    "platform": binding.platform,
                    "prediction_snapshot_id": str(binding.prediction_snapshot_id),
                }
            )
        await db.commit()

    _ledger_add(
        "publishing_prediction_snapshots",
        [item["id"] for item in bound if item.get("id")],
    )
    return {
        "command": "bind",
        "workspace_profile": profile,
        "jobs": results,
        "queued_predictions": queued,
        "bindings": bound,
    }


async def cmd_dam() -> dict[str, Any]:
    async with async_session_factory() as db:
        workspace, admin = await _clone_context(db)
        reviewer = await _dam_reviewer(db)

    token = await _signin()

    creation_id = _demo_id("creation", "script-review")
    async with async_session_factory() as db:
        creation = await db.get(Creation, creation_id)
        if creation is None:
            raise RuntimeError("run `fast` first: the script fixture does not exist")
        snapshot = await _snapshot_for(creation_id, FAST_PROFILE)
        reused_batch = creation.review_batch_id

    steps: list[dict[str, Any]] = []

    # 0. Idempotency: a previous run already froze this submission.
    async with async_session_factory() as db:
        existing_job = (
            await db.execute(
                select(PublishingJob)
                .where(PublishingJob.creation_id == creation_id)
                .order_by(PublishingJob.created_at.asc())
            )
        ).scalars().first()
    if existing_job is not None and (existing_job.remote_refs or {}).get("dam_review"):
        steps.append(
            {
                "step": "reuse_existing_submission",
                "publishing_job_id": str(existing_job.id),
                "approval_status": existing_job.approval_status,
            }
        )
        return {
            "command": "dam",
            "idempotent_replay": True,
            "creation_id": str(creation_id),
            "review_batch_id": str(reused_batch) if reused_batch else None,
            "steps": steps,
            "approval_status_after": existing_job.approval_status,
            "confirmed": existing_job.approval_status == "confirmed",
        }

    # 1. Real review batch over the existing script Creation.
    if reused_batch is not None:
        status, probe = await _api_call(
            "GET",
            f"/api/v1/creations/review-list/{reused_batch}",
            token=token,
            workspace_id=workspace.id,
        )
        if status == 200:
            batch_id = str(reused_batch)
            steps.append(
                {"step": "reuse_review_batch", "http_status": status, "review_batch_id": batch_id}
            )
        else:
            reused_batch = None
    if reused_batch is None:
        status, batch = await _api_call(
            "POST",
            "/api/v1/creations/review-batches",
            token=token,
            workspace_id=workspace.id,
            json_body={"creation_ids": [str(creation_id)]},
        )
        steps.append({"step": "create_review_batch", "http_status": status, "body": batch})
        if status != 201:
            return {"command": "dam", "steps": steps, "blocked": "review batch was not created"}
        batch_id = batch["review_batch_id"]

    # 2. Real submit: freezes the immutable submission + queues dam.review.submit.
    status, submitted = await _api_call(
        "POST",
        f"/api/v1/creations/review-list/{batch_id}/submit",
        token=token,
        workspace_id=workspace.id,
        json_body={"items": [{"creation_id": str(creation_id)}]},
    )
    steps.append({"step": "submit_review_list", "http_status": status, "body": submitted})
    if status != 201:
        return {"command": "dam", "steps": steps, "blocked": "review list submit failed"}
    job_id = uuid.UUID(submitted["jobs"][0]["publishing_job_id"])
    _ledger_add("publishing_jobs", [job_id])

    async def job_facts() -> dict[str, Any]:
        async with async_session_factory() as db:
            job = await db.get(PublishingJob, job_id)
            if job is None:
                return {}
            refs = dict(job.remote_refs or {})
            return {
                "publishing_job_id": str(job.id),
                "review_status": job.review_status,
                "approval_status": job.approval_status,
                "status": job.status,
                "snapshot_hash": job.snapshot_hash,
                "confirmed_at": job.confirmed_at.isoformat() if job.confirmed_at else None,
                "last_error": job.last_error,
                "dam_review": refs.get("dam_review"),
            }

    before = await job_facts()
    steps.append({"step": "job_before_review", "job": before})

    # 3. Wait for the queued task to create the DAM ReviewTask.
    review_task_id = None
    deadline = time.monotonic() + REVIEW_TASK_TIMEOUT_SECONDS
    task_state: dict[str, Any] = {}
    while time.monotonic() < deadline:
        async with async_session_factory() as db:
            task = (
                await db.execute(
                    select(TaskRun)
                    .where(
                        TaskRun.task_type == "dam.review.submit",
                        TaskRun.entity_id == job_id,
                    )
                    .order_by(TaskRun.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if task is not None:
                task_state = {
                    "id": str(task.id),
                    "status": task.status,
                    "attempts": task.attempts,
                    "error_message": task.error_message,
                }
        facts = await job_facts()
        refs = facts.get("dam_review") or {}
        if refs.get("review_task_id"):
            review_task_id = uuid.UUID(str(refs["review_task_id"]))
            break
        if task_state.get("status") == "failed":
            break
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    steps.append({"step": "dam_review_submit_task", "task": task_state})
    if review_task_id is None:
        return {
            "command": "dam",
            "steps": steps,
            "blocked": "DAM ReviewTask was not created",
        }

    # 4. DAM-side approval over the signed service surface.
    async with async_session_factory() as db:
        binding = await dam_binding_resolver.resolve(
            db,
            local_user_id=admin.id,
            local_workspace_id=workspace.id,
        )
        client = get_dam_contract_client()
        projection = await client.review_task(
            binding=binding,
            task_id=review_task_id,
            action="approve",
            review_comment="demo-chain D32 acceptance approval",
            actor_id=reviewer.dam_actor_id,
        )
        reviewed = {
            "review_task_id": str(projection.review_task_id),
            "workspace_id": str(projection.workspace_id),
            "target_type": projection.target_type,
            "status": projection.status,
            "task_version": projection.task_version,
            "reviewer": None if projection.reviewer is None else str(projection.reviewer.reviewer_id),
            "reviewed_at": projection.reviewed_at.isoformat() if projection.reviewed_at else None,
        }
    steps.append({"step": "dam_approve", "reviewer_email": DAM_REVIEWER_EMAIL, "review_task": reviewed})

    # 5. Wait for the signed C-01 callback to land on Content.
    deadline = time.monotonic() + CALLBACK_TIMEOUT_SECONDS
    after = await job_facts()
    while time.monotonic() < deadline:
        after = await job_facts()
        if after.get("approval_status") in {"confirmed", "rejected"}:
            break
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    steps.append({"step": "job_after_callback", "job": after})

    return {
        "command": "dam",
        "creation_id": str(creation_id),
        "review_batch_id": batch_id,
        "prediction_snapshot_id": (snapshot or {}).get("id"),
        "steps": steps,
        "approval_status_before": before.get("approval_status"),
        "approval_status_after": after.get("approval_status"),
        "confirmed": after.get("approval_status") == "confirmed",
    }


async def cmd_status() -> dict[str, Any]:
    async with async_session_factory() as db:
        snapshots = (
            await db.execute(
                select(PredictionSnapshot)
                .join(Creation, Creation.id == PredictionSnapshot.creation_id)
                .where(Creation.source_app == SOURCE_APP)
                .order_by(PredictionSnapshot.created_at.asc())
            )
        ).scalars().all()
        bindings = (
            await db.execute(
                select(PublishingPredictionSnapshot).order_by(
                    PublishingPredictionSnapshot.created_at.asc()
                )
            )
        ).scalars().all()
        ledger = _read_ledger()
        jobs: list[dict[str, Any]] = []
        for job_id in ledger.get("publishing_jobs", []):
            job = await db.get(PublishingJob, uuid.UUID(job_id))
            if job is None:
                continue
            jobs.append(
                {
                    "publishing_job_id": str(job.id),
                    "creation_id": str(job.creation_id),
                    "review_status": job.review_status,
                    "approval_status": job.approval_status,
                    "status": job.status,
                    "snapshot_hash": job.snapshot_hash,
                    "confirmed_at": job.confirmed_at.isoformat() if job.confirmed_at else None,
                    "dam_review": (job.remote_refs or {}).get("dam_review"),
                }
            )
        from sqlalchemy import func

        totals = {
            "prediction_snapshots": int(
                (await db.execute(select(func.count()).select_from(PredictionSnapshot))).scalar_one()
            ),
            "publishing_prediction_snapshots": int(
                (
                    await db.execute(
                        select(func.count()).select_from(PublishingPredictionSnapshot)
                    )
                ).scalar_one()
            ),
            "publishing_jobs": int(
                (await db.execute(select(func.count()).select_from(PublishingJob))).scalar_one()
            ),
        }
    return {
        "command": "status",
        "counts": totals,
        "demo_chain_snapshots": [
            {
                "id": str(row.id),
                "creation_id": str(row.creation_id),
                "profile": row.profile,
                "mode": row.mode,
                "platform": row.platform,
                "status": row.status,
                "model_version": row.model_version,
                "feature_version": row.feature_version,
                "input_snapshot_hash": row.input_snapshot_hash,
                "persona_source": row.persona_source,
                "failure_source": row.failure_source,
                "persona_provenance_count": len(row.persona_provenance or []),
                "persona_calibration": (row.prediction or {}).get("persona_calibration"),
            }
            for row in snapshots
        ],
        "publishing_prediction_snapshots": [
            {
                "id": str(row.id),
                "publishing_job_id": str(row.publishing_job_id),
                "platform": row.platform,
                "prediction_snapshot_id": str(row.prediction_snapshot_id),
            }
            for row in bindings
        ],
        "d32_jobs": jobs,
        "ledger_path": str(LEDGER_PATH),
    }


async def cmd_cleanup() -> dict[str, Any]:
    """Delete exactly what this script created (see the ledger + uuid5 keys)."""
    from sqlalchemy import delete

    ledger = _read_ledger()
    removed: dict[str, Any] = {}
    async with async_session_factory() as db:
        binding_ids = [uuid.UUID(value) for value in ledger.get("publishing_prediction_snapshots", [])]
        if binding_ids:
            result = await db.execute(
                delete(PublishingPredictionSnapshot).where(
                    PublishingPredictionSnapshot.id.in_(binding_ids)
                )
            )
            removed["publishing_prediction_snapshots"] = int(result.rowcount or 0)
        job_ids = [uuid.UUID(value) for value in ledger.get("publishing_jobs", [])]
        if job_ids:
            await db.execute(
                delete(TaskRun).where(
                    TaskRun.entity_type == "publish_job", TaskRun.entity_id.in_(job_ids)
                )
            )
            result = await db.execute(
                delete(PublishingJob).where(PublishingJob.id.in_(job_ids))
            )
            removed["publishing_jobs"] = int(result.rowcount or 0)
        creation_ids = [uuid.UUID(value) for value in ledger.get("creations", [])]
        if creation_ids:
            await db.execute(
                delete(TaskRun).where(
                    TaskRun.entity_type == "creation", TaskRun.entity_id.in_(creation_ids)
                )
            )
        # Demote the Workspace prediction override back to the shipped default.
        async with async_session_factory() as session:
            workspace, _admin = await _clone_context(session)
            await setting_service.delete_workspace_prediction_settings(session, workspace.id)
            await session.commit()
        removed["workspace_prediction_override"] = "deleted"
        await db.commit()
        from sqlalchemy import func

        counts = {
            "prediction_snapshots": int(
                (await db.execute(select(func.count()).select_from(PredictionSnapshot))).scalar_one()
            ),
            "publishing_prediction_snapshots": int(
                (
                    await db.execute(
                        select(func.count()).select_from(PublishingPredictionSnapshot)
                    )
                ).scalar_one()
            ),
        }
    return {"command": "cleanup", "removed": removed, "counts_after": counts}


COMMANDS = {
    "scene": cmd_scene,
    "fast": cmd_fast,
    "persona": cmd_persona,
    "bind": cmd_bind,
    "dam": cmd_dam,
    "status": cmd_status,
    "cleanup": cmd_cleanup,
}


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.scripts.demo_chain",
        description=(
            "Drive the real Content -> Oransim prediction chain and the real "
            "D32 DAM review chain for the demo dataset (decisions D27/D32)."
        ),
    )
    parser.add_argument("command", choices=sorted(COMMANDS))
    args = parser.parse_args()
    result = asyncio.run(COMMANDS[args.command]())
    _emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
