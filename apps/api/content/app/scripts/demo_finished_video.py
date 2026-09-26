"""Reproducible *real* finished-video chain for the DAM acceptance cards.

Why this exists
---------------
``dam.finished_videos`` was empty for the chain the acceptance cards actually
read.  The cards under C8 (成片链) — ``CAP-GATE-02``, ``UI-01``, ``A11Y-01``,
``WIRING-04``, ``ORPHAN-08``, ``DAMREAL-01`` — need a finished video that came
off the real Content contract, not a row written into DAM directly:

* ``source_script_submission_id`` must be a Content ``PublishingJob`` that is
  script-typed, in the same Workspace and ``approval_status='confirmed'``;
  DAM re-validates that by calling Content (C-04 ``get_script_detail``, wired
  through ``integrations/content_gateway.py``) and refuses otherwise
  (``source_script_invalid``).  Never bypassed here.
* the bytes must be a real MinIO object with an *observed* ``etag``/``checksum``
  (DAM's own S3 ``HEAD`` at confirm time).  A database-only row answers
  ``409 STORAGE_METADATA_UNVERIFIED`` on every read
  (``routers/videos.py::_contract_video_response``).
* it must end at ``review_status='approved'`` **and** ``availability='available'``
  — the exact pair Content's video selector requires
  (``publishing_service.py::create_job_from_dam_finished_video`` and the
  ``/api/v1/publish/finished-videos`` listing).

The real prerequisites (measured, not assumed)
---------------------------------------------
1. **Upload contract** — ``POST /api/v1/dam/{dam_ws}/upload-tasks`` with
   ``resource_type="finished_video"``.  The request schema's ``Literal`` admits
   ``media|script|scheme|finished_video`` (``schemas/upload_task.py``); anything
   else silently falls into the ``media`` branch of ``_finalize_upload_task``.
2. **Storage scheme** — ``_build_storage_key`` only special-cases ``script`` and
   ``scheme``; ``finished_video`` therefore lands on the **``media`` scheme**,
   ``{ws_name}-{ws_id}/media/{user_name}-{user_id}/{random}.mp4``.  There is no
   dedicated finished-video prefix to choose.
3. **Source** — ``script_ids`` on the upload request must carry exactly one id
   (``len != 1`` raises ``source_script_required``).  When that id is not a
   DAM-local ``Script`` row, DAM falls back to the C-04 source projection and
   demands same-Workspace + ``content_type='script'`` + ``approval_status='confirmed'``
   + a 64-char ``snapshot_hash``.
4. **Review** — ``confirm`` mints the ``pending_review`` ``ReviewTask`` for the
   new video in the same transaction; the card's terminal state is only reached
   by approving *that* task over the signed review contract
   (``execute_review``), which flips ``FinishedVideo.review_status`` to
   ``approved`` and emits the finished-video lifecycle event.

Everything is driven through the Content→DAM contract client
(``app.adapters.dam_contract``) — the same client ``/dam-proxy`` and the publish
surface use.  The only direct SQL is read-only reconciliation against the same
Postgres, so a re-run resolves to the row a previous run made instead of minting
a second one (DAM mints the row id and storage key, so neither can be chosen
here; the stable identity is the confirmed source submission).

Run with::

    docker compose exec content-api python -m app.scripts.demo_finished_video build
    docker compose exec content-api python -m app.scripts.demo_finished_video verify
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import httpx
from sqlalchemy import case, or_, select
from sqlalchemy.orm import noload

from app.adapters.dam_contract import DamContractError, get_dam_contract_client
from app.application.dam_identity_service import DamBindingError, dam_binding_resolver
from app.application.publishing_service import PublishingService
from app.database import async_session_factory
from app.models.publishing_job import PublishingJob
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.dam_integration import DamActorBinding, DamUploadTaskCreate

# Upload facts.  The title is only a display label; reconciliation is keyed on
# the confirmed source submission, because DAM mints the row id and storage key.
TITLE = "demo-finished-video：门店出餐流程成片"
FOLDER_NAME = "成片库"
FILENAME = "demo-finished-video.mp4"
CONTENT_TYPE = "video/mp4"

# Read-only demo media cache produced by scripts/demo-assets-fetch.ps1 and
# mounted into the container at /demo-assets.  The same 12415-byte file backs
# artifacts/video-acceptance/golden-seed-e2e.mp4.
ASSETS_CACHE_DIR = Path(os.environ.get("DEMO_ASSETS_CACHE", "/demo-assets"))
ASSET_FILE = "clip-store.mp4"

DAM_OBJECT_TIMEOUT_SECONDS = 60

# DAM presigns uploads against the *browser* endpoint (STORAGE_PUBLIC_ENDPOINT,
# http://localhost:9000 here) which is the host loopback and not reachable from
# inside this container.  SigV4's POST-policy signature covers the policy
# document, not the Host, so replaying the signed form against the
# container-internal endpoint stores the object under the key DAM minted.
DAM_STORAGE_INTERNAL_NETLOC = os.environ.get("DEMO_DAM_STORAGE_NETLOC", "minio:9000")


def _stable_key(purpose: str, *parts: Any) -> str:
    """Replay-safe ASCII idempotency key for a route that stores its response.

    Header values must be ASCII and the natural key here is a Chinese title, so
    the key carries a digest instead of the text.  Reusing it makes a retried
    create resolve to the task it already made instead of minting a second one.
    """
    natural = "|".join(str(part) for part in parts)
    digest = hashlib.sha256(f"{purpose}|{natural}".encode("utf-8")).hexdigest()[:32]
    return f"demo-finished-video:{purpose}:{digest}"


def _one_shot_key(purpose: str, subject: Any) -> str:
    """One-shot key for routes that persist only a receipt.

    ``upload-tasks/{id}/confirm`` keeps an idempotency receipt but no replayable
    response, so re-using its key would be answered ``409 IDEMPOTENCY_IN_PROGRESS``
    instead of re-executing.  A fresh suffix keeps the write genuinely repeatable
    while the *row* stays deterministic.
    """
    return f"demo-finished-video:{purpose}:{subject}:{uuid.uuid4().hex[:12]}"


# --------------------------------------------------------------------------- #
# Source, binding and identity resolution
# --------------------------------------------------------------------------- #


async def _source_job(db) -> PublishingJob:
    """The real confirmed script submission the finished video must hang off.

    Mirrors the C-04 gate exactly: script-typed, ``approval_status='confirmed'``,
    immutable ``snapshot_hash`` present, frozen ``confirmed_at`` present.  DAM
    re-checks all of this through Content, so the script must too.
    """
    job = (
        await db.execute(
            select(PublishingJob)
            .where(
                PublishingJob.approval_status == "confirmed",
                PublishingJob.payload_snapshot["review_mode"].as_string() == "dam_real",
                PublishingJob.payload_snapshot["content_type"].as_string() == "script",
                PublishingJob.snapshot_hash.is_not(None),
                PublishingJob.confirmed_at.is_not(None),
            )
            .order_by(PublishingJob.created_at.desc(), PublishingJob.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if job is None:
        raise RuntimeError(
            "no confirmed script submission exists; run `python -m app.scripts.demo_chain dam` first"
        )
    return job


async def _binding_for(db, workspace_id: uuid.UUID) -> DamActorBinding:
    """Resolve the signed DAM actor that owns the source Workspace's rows.

    DAM re-checks the *signed* actor's current role on every call, so the
    binding must be enabled and verified on both sides.  The golden global admin
    is preferred: it holds ``dam_admin`` in every DAM Workspace, which satisfies
    both the ``dam_editor`` floor on ``upload-tasks`` and the ``dam_operator``
    floor on ``review-tasks/{id}/review``.
    """
    workspace = (
        await db.execute(
            select(Workspace).options(noload(Workspace.offers)).where(Workspace.id == workspace_id)
        )
    ).scalar_one_or_none()
    if (
        workspace is None
        or workspace.dam_workspace_id is None
        or not workspace.dam_binding_enabled
        or workspace.dam_binding_verified_at is None
    ):
        raise RuntimeError(f"workspace {workspace_id} has no enabled, verified DAM binding")
    user = (
        await db.execute(
            select(User)
            .where(
                User.is_active.is_(True),
                User.dam_actor_id.is_not(None),
                User.dam_binding_enabled.is_(True),
                User.dam_binding_verified_at.is_not(None),
                or_(User.workspace_id == workspace.id, User.content_role == "super_admin"),
            )
            .order_by(case((User.content_role == "super_admin", 0), else_=1), User.email)
            .limit(1)
        )
    ).scalar_one_or_none()
    if user is None:
        raise RuntimeError(f"no verified DAM-bound actor can act for workspace {workspace_id}")
    try:
        return await dam_binding_resolver.resolve(
            db, local_user_id=user.id, local_workspace_id=workspace.id
        )
    except DamBindingError as exc:
        raise RuntimeError(f"DAM binding could not be resolved: {exc.code}") from exc


async def _review_task_for(client, binding: DamActorBinding, source_job_id: uuid.UUID):
    """The finished-video review task a previous run minted for this source.

    ``ReviewTask.source_submission_id`` is set to the confirmed script id when
    DAM materialises the video, so it is the one contract-visible identity that
    survives DAM minting the row id and storage key.  Matching on it (rather
    than on a title) is what makes a re-run an upsert.
    """
    page = await client.list_review_tasks(
        binding=binding,
        query={"target_type": "finished_video", "page": 1, "page_size": 100},
    )
    matches = [
        task
        for task in page.data
        if str(task.source_submission_id or "") == str(source_job_id)
    ]
    if not matches:
        return None
    matches.sort(key=lambda task: (task.created_at, str(task.review_task_id)), reverse=True)
    return matches[0]


# --------------------------------------------------------------------------- #
# Object storage
# --------------------------------------------------------------------------- #


def _internal_upload_url(upload_url: str) -> str:
    parsed = urlsplit(upload_url)
    if not parsed.netloc or parsed.netloc == DAM_STORAGE_INTERNAL_NETLOC:
        return upload_url
    return urlunsplit(
        (parsed.scheme, DAM_STORAGE_INTERNAL_NETLOC, parsed.path, parsed.query, parsed.fragment)
    )


async def _store_object(
    upload_url: str,
    fields: dict[str, str],
    *,
    filename: str,
    content_type: str,
    payload: bytes,
) -> None:
    """Send the bytes to the presigned target DAM's real S3 client issued."""
    parts: list[tuple[str, Any]] = [(name, (None, value)) for name, value in fields.items()]
    parts.append(("file", (filename, payload, content_type)))
    async with httpx.AsyncClient(timeout=DAM_OBJECT_TIMEOUT_SECONDS) as http:
        response = await http.post(_internal_upload_url(upload_url), files=parts)
    if response.status_code >= 400:
        raise RuntimeError(
            f"object upload rejected: HTTP {response.status_code} {response.text[:200]}"
        )


def head_object(storage_key: str) -> dict[str, Any]:
    """Real S3 ``HEAD`` of one object, signed with SigV4.

    Implemented with ``hashlib``/``hmac``/``httpx`` only: Content ships neither
    boto3 nor S3 settings (only DAM speaks S3), so this is the one place a real
    object observation can be made from the Content container without adding a
    runtime dependency or a second storage client layer.
    """
    endpoint = (os.environ.get("STORAGE_ENDPOINT") or "").rstrip("/")
    bucket = os.environ.get("STORAGE_BUCKET_NAME") or ""
    region = os.environ.get("STORAGE_REGION") or "us-east-1"
    access_key = os.environ.get("STORAGE_ACCESS_KEY_ID") or ""
    secret_key = os.environ.get("STORAGE_SECRET_ACCESS_KEY") or ""
    if not (endpoint and bucket and access_key and secret_key):
        raise RuntimeError("object storage credentials are not configured for this container")

    host = urlsplit(endpoint).netloc
    canonical_uri = f"/{bucket}/{quote(storage_key, safe='/-_.~')}"
    payload_hash = hashlib.sha256(b"").hexdigest()

    now = dt.datetime.now(dt.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")

    canonical_headers = (
        f"host:{host}\n"
        f"x-amz-content-sha256:{payload_hash}\n"
        f"x-amz-date:{amz_date}\n"
    )
    signed_headers = "host;x-amz-content-sha256;x-amz-date"
    canonical_request = "\n".join(
        ["HEAD", canonical_uri, "", canonical_headers, signed_headers, payload_hash]
    )
    scope = f"{date_stamp}/{region}/s3/aws4_request"
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )

    def _sign(key: bytes, message: str) -> bytes:
        return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()

    signing_key = _sign(f"AWS4{secret_key}".encode("utf-8"), date_stamp)
    signing_key = _sign(signing_key, region)
    signing_key = _sign(signing_key, "s3")
    signing_key = _sign(signing_key, "aws4_request")
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    headers = {
        "Host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
        "Authorization": (
            f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        ),
    }
    response = httpx.head(f"{endpoint}{canonical_uri}", headers=headers, timeout=15)
    return {
        "storage_key": storage_key,
        "status": response.status_code,
        "content_length": int(response.headers.get("Content-Length") or 0),
        "etag": str(response.headers.get("ETag") or "").strip('"'),
        "content_type": response.headers.get("Content-Type") or "",
    }


def _storage_key_from_presigned(url: str) -> str:
    """Recover the object key from a DAM presigned download URL.

    ``DamFinishedVideoProjection`` deliberately does not expose ``storage_key``,
    so the key is read off the presigned URL (which DAM signs with its own S3
    client) instead of reaching into ``dam.finished_videos`` directly.  The URL
    path is percent-encoded, so it is decoded back to the raw key the way DAM's
    own ``head_object`` would use it.
    """
    path = unquote(urlsplit(url).path).lstrip("/")
    bucket = os.environ.get("STORAGE_BUCKET_NAME") or ""
    if bucket and path.startswith(f"{bucket}/"):
        path = path[len(bucket) + 1 :]
    return path


# --------------------------------------------------------------------------- #
# Chain
# --------------------------------------------------------------------------- #


async def _create_video(client, binding: DamActorBinding, job: PublishingJob) -> uuid.UUID:
    """Upload one real object through DAM and confirm it into ``finished_videos``.

    Presign (DAM's S3 client) → store the bytes at the minted key → confirm
    (DAM HEADs the object and persists the observed ``etag``/``checksum`` plus the
    ``pending_review`` ReviewTask, all in one transaction).
    """
    source = ASSETS_CACHE_DIR / ASSET_FILE
    if not source.is_file():
        raise RuntimeError(f"{source} is missing; /demo-assets is not mounted")
    payload = source.read_bytes()

    request = DamUploadTaskCreate(
        filename=FILENAME,
        file_size=len(payload),
        content_type=CONTENT_TYPE,
        resource_type="finished_video",
        title=TITLE,
        note=(
            f"演示数据集：Content 已确认脚本 {job.id} 的真实成片"
            "（C-04 同源校验 + 真实 MinIO 对象 + 真实审批链）。"
        ),
        folder_name=FOLDER_NAME,
        relative_path=f"{FOLDER_NAME}/{FILENAME}",
        script_ids=[job.id],
    )
    try:
        created = await client.create_upload_task(
            binding=binding,
            request=request,
            idempotency_key=_stable_key("upload", job.id, TITLE),
        )
    except DamContractError as exc:
        # A receipt left by an earlier attempt that stored no response
        # (rejected body, interrupted command) can never be replayed, so it must
        # not block this row forever: mint a one-shot key instead.
        if getattr(exc, "code", "") not in {
            "IDEMPOTENCY_PAYLOAD_CONFLICT",
            "IDEMPOTENCY_IN_PROGRESS",
        }:
            raise
        created = await client.create_upload_task(
            binding=binding,
            request=request,
            idempotency_key=_one_shot_key("upload", job.id),
        )

    await _store_object(
        created.upload_url,
        created.fields,
        filename=FILENAME,
        content_type=CONTENT_TYPE,
        payload=payload,
    )
    confirmed = await client.confirm_upload_task(
        binding=binding,
        task_id=created.task_id,
        idempotency_key=_one_shot_key("confirm", created.task_id),
    )
    if confirmed.resource_id is not None:
        return confirmed.resource_id
    # Defensive: a replayed confirm of an already-``ready`` finished-video task
    # answers with the task's (unset) media_file_id.  The review task minted in
    # the same transaction still identifies the row.
    task = await _review_task_for(client, binding, job.id)
    if task is None:
        raise RuntimeError(f"confirmation of {TITLE} returned no video id and minted no review task")
    return task.target_id


async def _approve(client, binding: DamActorBinding, task) -> dict[str, Any]:
    projection = await client.review_task(
        binding=binding,
        task_id=task.review_task_id,
        action="approve",
        review_comment="演示数据集：C8 成片真实审批链（D32）。",
        actor_id=binding.dam_actor_id,
    )
    return {
        "review_task_id": str(projection.review_task_id),
        "target_type": projection.target_type,
        "status": projection.status,
        "task_version": projection.task_version,
        "reviewer_id": None if projection.reviewer is None else str(projection.reviewer.reviewer_id),
        "reviewed_at": projection.reviewed_at.isoformat() if projection.reviewed_at else None,
    }


async def build() -> dict[str, Any]:
    """Idempotently materialise the real finished video and drive it to terminal."""
    report: dict[str, Any] = {"command": "build", "ok": True, "problems": [], "steps": []}

    async with async_session_factory() as db:
        job = await _source_job(db)
        binding = await _binding_for(db, job.workspace_id)
        source_facts = {
            "publishing_job_id": str(job.id),
            "workspace_id": str(job.workspace_id),
            "creation_id": str(job.creation_id),
            "content_type": (job.payload_snapshot or {}).get("content_type"),
            "review_mode": (job.payload_snapshot or {}).get("review_mode"),
            "approval_status": job.approval_status,
            "snapshot_hash": job.snapshot_hash,
        }
    report["source_script"] = source_facts
    report["binding"] = {
        "local_workspace_id": str(binding.local_workspace_id),
        "dam_workspace_id": str(binding.dam_workspace_id),
        "dam_actor_id": str(binding.dam_actor_id),
    }

    client = get_dam_contract_client()

    task = await _review_task_for(client, binding, job.id)
    if task is None:
        video_id = await _create_video(client, binding, job)
        report["steps"].append({"step": "upload_and_confirm", "video_id": str(video_id)})
        task = await _review_task_for(client, binding, job.id)
        if task is None:
            report["ok"] = False
            report["problems"].append("DAM confirmed the upload but minted no finished-video review task")
            return report
    else:
        video_id = task.target_id
        report["steps"].append(
            {
                "step": "reuse_existing_video",
                "video_id": str(video_id),
                "review_status": task.status,
            }
        )

    report["review_task_id"] = str(task.review_task_id)
    if task.status == "approved":
        report["review"] = {"status": "already_approved"}
    elif task.status == "pending_review":
        report["review"] = await _approve(client, binding, task)
    else:
        report["ok"] = False
        report["problems"].append(
            f"the existing review task is '{task.status}'; delete it before re-running build"
        )
        return report

    # Read the row back through the DAM contract.  A missing observed
    # checksum/etag answers 409 STORAGE_METADATA_UNVERIFIED instead of a row.
    video = await client.get_video(binding=binding, video_id=video_id)
    report["finished_video"] = video.model_dump(mode="json")

    # ...and through the Content product path the UI actually calls
    # (``GET /api/v1/publish/finished-videos`` → PublishingService → DAM D-06).
    async with async_session_factory() as db:
        service = PublishingService(db)
        listing = await service.list_dam_finished_videos(
            local_user_id=binding.local_user_id,
            local_workspace_id=binding.local_workspace_id,
            page=1,
            page_size=50,
        )
        detail = await service.get_dam_finished_video(
            local_user_id=binding.local_user_id,
            local_workspace_id=binding.local_workspace_id,
            video_id=video_id,
        )
    report["content_proxy"] = {
        "list_total": listing.total,
        "list_ids": [str(item.id) for item in listing.data],
        "detail_id": str(detail.id),
        "detail_review_status": detail.review_status,
        "detail_availability": detail.availability,
    }

    # Real object observation.
    download = await client.get_video_download(binding=binding, video_id=video_id)
    head = head_object(_storage_key_from_presigned(download.url))
    report["object"] = head
    report["download_contract"] = {
        "resource_id": str(download.resource_id),
        "resource_version": download.resource_version,
        "mime_type": download.mime_type,
    }

    _assert_video(video, job, head, report)
    _assert_content_proxy(report, video_id)
    return report


def _assert_video(video, job: PublishingJob, head: dict[str, Any], report: dict[str, Any]) -> None:
    if str(video.source_script_submission_id) != str(job.id):
        report["ok"] = False
        report["problems"].append("finished video does not reference the confirmed script submission")
    if video.source_script_snapshot_hash != job.snapshot_hash:
        report["ok"] = False
        report["problems"].append("finished video snapshot hash does not match the confirmed submission")
    if video.review_status != "approved":
        report["ok"] = False
        report["problems"].append(f"review_status is {video.review_status}, expected approved")
    if video.availability != "available":
        report["ok"] = False
        report["problems"].append(f"availability is {video.availability}, expected available")
    if not video.checksum or not video.etag:
        report["ok"] = False
        report["problems"].append("observed checksum/etag are missing")
    if head.get("status") != 200:
        report["ok"] = False
        report["problems"].append(f"S3 HEAD of the storage key returned {head.get('status')}")
    elif int(head.get("content_length") or 0) != int(video.file_size or 0):
        report["ok"] = False
        report["problems"].append(
            f"S3 object length {head.get('content_length')} != recorded file_size {video.file_size}"
        )


def _assert_content_proxy(report: dict[str, Any], video_id: uuid.UUID) -> None:
    proxy = report.get("content_proxy") or {}
    if str(proxy.get("detail_id") or "") != str(video_id):
        report["ok"] = False
        report["problems"].append("Content proxy detail did not return the finished video")
    if str(video_id) not in set(proxy.get("list_ids") or []):
        report["ok"] = False
        report["problems"].append("Content proxy listing did not include the finished video")


async def verify() -> dict[str, Any]:
    """Re-read every fact ``build`` claims, from the contract and from S3."""
    report: dict[str, Any] = {"ok": True, "problems": []}

    async with async_session_factory() as db:
        job = await _source_job(db)
        binding = await _binding_for(db, job.workspace_id)
        source_facts = {
            "publishing_job_id": str(job.id),
            "approval_status": job.approval_status,
            "content_type": (job.payload_snapshot or {}).get("content_type"),
            "snapshot_hash": job.snapshot_hash,
        }
    report["source_script"] = source_facts
    if job.approval_status != "confirmed":
        report["ok"] = False
        report["problems"].append("source script submission is not confirmed")

    client = get_dam_contract_client()
    task = await _review_task_for(client, binding, job.id)
    if task is None:
        report["ok"] = False
        report["problems"].append(
            "no finished-video review task references the confirmed script submission (run build)"
        )
        return report
    report["review_task"] = {
        "review_task_id": str(task.review_task_id),
        "target_id": str(task.target_id),
        "status": task.status,
        "source_submission_id": str(task.source_submission_id),
        "snapshot_hash": task.snapshot_hash,
    }
    if task.status != "approved":
        report["ok"] = False
        report["problems"].append(f"review task status is {task.status}, expected approved")

    try:
        video = await client.get_video(binding=binding, video_id=task.target_id)
    except DamContractError as exc:
        report["ok"] = False
        report["problems"].append(
            f"DAM get_video failed: {exc.code} ({exc.status_code}) — {exc.message}"
        )
        return report

    report["finished_video"] = video.model_dump(mode="json")
    report["review_task_id"] = str(video.review_task_id)
    if str(video.review_task_id) != str(task.review_task_id):
        report["ok"] = False
        report["problems"].append("finished video does not point at the approved review task")

    # The real Content proxy the product surface uses.
    async with async_session_factory() as db:
        service = PublishingService(db)
        listing = await service.list_dam_finished_videos(
            local_user_id=binding.local_user_id,
            local_workspace_id=binding.local_workspace_id,
            page=1,
            page_size=50,
        )
        detail = await service.get_dam_finished_video(
            local_user_id=binding.local_user_id,
            local_workspace_id=binding.local_workspace_id,
            video_id=task.target_id,
        )
    report["content_proxy"] = {
        "list_total": listing.total,
        "list_ids": [str(item.id) for item in listing.data],
        "detail_id": str(detail.id),
        "detail_review_status": detail.review_status,
        "detail_availability": detail.availability,
    }

    download = await client.get_video_download(binding=binding, video_id=task.target_id)
    storage_key = _storage_key_from_presigned(download.url)
    head = head_object(storage_key)
    local_size = (ASSETS_CACHE_DIR / ASSET_FILE).stat().st_size if (ASSETS_CACHE_DIR / ASSET_FILE).is_file() else None
    report["object"] = {**head, "local_asset_size": local_size}

    _assert_video(video, job, head, report)
    _assert_content_proxy(report, task.target_id)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify"))
    args = parser.parse_args()
    result = asyncio.run(build() if args.command == "build" else verify())
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, default=str))
    if not result.get("ok", True):
        sys.exit(1)


if __name__ == "__main__":
    main()
