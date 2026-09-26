"""Real Content↔DAM acceptance against the running Compose stack.

Run inside the Content API container.  The script uses the Golden Seed
password only in memory, creates one disposable real submission per curated
Workspace, and prints only stable IDs/statuses.  It exercises the actual
Content Cookie, DAM proxy, DAM worker, PostgreSQL projections and MinIO
presigned upload path; it never returns a synthetic response.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from pathlib import Path

import httpx
from sqlalchemy import select

from app.database import async_session_factory
from app.models.user import User
from app.models.workspace import Workspace


BASE_URL = "http://127.0.0.1:8001"


def _golden_password() -> str:
    path = Path("/golden-secrets/providers.env")
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("GOLDEN_SEED_ACCOUNT_PASSWORD="):
            value = line.split("=", 1)[1].strip()
            if value:
                return value
    raise RuntimeError("Golden Seed password is not configured")


async def _json_request(client: httpx.AsyncClient, method: str, path: str, **kwargs):
    response = await client.request(method, f"{BASE_URL}{path}", **kwargs)
    if response.status_code >= 400:
        raise RuntimeError(f"{method} {path} returned HTTP {response.status_code}")
    if response.status_code == 204:
        return None
    return response.json()


async def _login(client: httpx.AsyncClient, email: str, password: str, workspace_id: uuid.UUID):
    await _json_request(
        client,
        "POST",
        "/api/v1/auth/signin",
        json={"email": email, "password": password},
    )
    client.headers.update({"X-Workspace-Id": str(workspace_id)})
    status = await _json_request(
        client,
        "GET",
        f"/api/v1/publish/dam-integration-status?workspace_id={workspace_id}",
    )
    if status.get("mode") != "real" or status.get("ready") is not True:
        raise RuntimeError(f"real DAM preflight did not pass for {workspace_id}")


async def _wait_for_job(client: httpx.AsyncClient, job_id: uuid.UUID, predicate, timeout: float = 45.0):
    deadline = time.monotonic() + timeout
    latest = None
    while time.monotonic() < deadline:
        latest = await _json_request(client, "GET", f"/api/v1/publish/jobs/{job_id}")
        if predicate(latest):
            return latest
        await asyncio.sleep(1)
    raise RuntimeError(f"job {job_id} did not reach expected state: {latest}")


async def _submit_and_approve(
    client: httpx.AsyncClient,
    *,
    email: str,
    workspace_id: uuid.UUID,
    password: str,
    label: str,
) -> dict:
    await _login(client, email, password, workspace_id)
    creation = await _json_request(
        client,
        "POST",
        "/api/v1/creations",
        json={
            "title": f"acceptance-dam-real-{label}-{uuid.uuid4().hex[:8]}",
            "content": "真实 DAM C-01/C-04 联调脚本，完成后保留为可审计事实。",
            "content_type": "script",
            "source_app": "acceptance-real-dam",
            "tags": ["acceptance", "dam-real"],
        },
    )
    creation_id = uuid.UUID(creation["id"])
    batch = await _json_request(
        client,
        "POST",
        "/api/v1/creations/review-batches",
        json={"creation_ids": [str(creation_id)]},
    )
    batch_id = uuid.UUID(batch["review_batch_id"])
    submission = await _json_request(
        client,
        "POST",
        f"/api/v1/creations/review-list/{batch_id}/submit",
        json={"items": [{"creation_id": str(creation_id)}]},
    )
    job_id = uuid.UUID(submission["jobs"][0]["publishing_job_id"])
    delivered = await _wait_for_job(
        client,
        job_id,
        lambda value: value.get("review_status") == "delivered" and value.get("approval_status") == "pending",
    )

    tasks = await _json_request(client, "GET", "/api/v1/dam-proxy/review-tasks?review_status=pending_review")
    task = next(
        item for item in tasks["data"] if item.get("source_submission_id") == str(job_id)
    )
    task_id = uuid.UUID(task["review_task_id"])
    detail = await _json_request(client, "GET", f"/api/v1/dam-proxy/review-tasks/{task_id}")
    frozen_hash = (delivered.get("payload_snapshot") or {}).get("dam_submission", {}).get("hash")
    if detail["data"]["snapshot_hash"] != frozen_hash:
        raise RuntimeError("DAM review detail did not preserve the Content snapshot hash")
    approved = await _json_request(
        client,
        "POST",
        f"/api/v1/dam-proxy/review-tasks/{task_id}/review",
        json={"action": "approve", "review_comment": "real joint acceptance"},
    )
    if approved["data"]["status"] != "approved":
        raise RuntimeError("DAM approval did not reach approved")
    confirmed = await _wait_for_job(
        client,
        job_id,
        lambda value: value.get("approval_status") == "confirmed" and value.get("dispatch_status") == "not_requested",
    )
    scripts = await _json_request(client, "GET", "/api/v1/dam-proxy/scripts?page=1&page_size=50")
    if not any(item.get("publishing_job_id") == str(job_id) for item in scripts["data"]):
        raise RuntimeError("confirmed script was not exposed through the Content DAM proxy")
    return {
        "workspace_id": str(workspace_id),
        "creation_id": str(creation_id),
        "publishing_job_id": str(job_id),
        "review_task_id": str(task_id),
        "review_status": confirmed["review_status"],
        "approval_status": confirmed["approval_status"],
        "dispatch_status": confirmed["dispatch_status"],
    }


async def _upload_and_reference(client: httpx.AsyncClient, workspace_id: uuid.UUID) -> dict:
    key = f"acceptance/dam-real-{uuid.uuid4().hex}.txt"
    policy = await _json_request(
        client,
        "POST",
        "/api/v1/dam-proxy/upload-tasks",
        headers={"Idempotency-Key": f"acceptance-upload-{uuid.uuid4()}"},
        json={
            "filename": "acceptance.txt",
            "file_size": 18,
            "content_type": "text/plain",
            "resource_type": "media",
            "title": "acceptance real media",
            "folder_name": "acceptance-real",
        },
    )
    task = policy["data"]
    upload_url = task["upload_url"].replace("http://localhost:9000", "http://minio:9000")
    form = dict(task["fields"])
    async with httpx.AsyncClient(timeout=20) as storage:
        uploaded = await storage.post(
            upload_url,
            data=form,
            files={"file": ("acceptance.txt", b"dam-real-upload\n", "text/plain")},
        )
    if uploaded.status_code not in {200, 201, 204}:
        raise RuntimeError(f"MinIO presigned upload returned HTTP {uploaded.status_code}")
    confirmed = await _json_request(
        client,
        "POST",
        f"/api/v1/dam-proxy/upload-tasks/{task['task_id']}/confirm",
        headers={"Idempotency-Key": f"acceptance-confirm-{uuid.uuid4()}"},
    )
    media_id = uuid.UUID(confirmed["data"]["resource_id"])
    media = await _json_request(client, "GET", f"/api/v1/dam-proxy/media/{media_id}")
    candidates = await _json_request(client, "GET", "/api/v1/assets/dam-candidates?page=1&page_size=50")
    if not any(item.get("id") == str(media_id) for item in candidates["data"]):
        raise RuntimeError("confirmed DAM media was not visible to the Content consumer")
    first = await _json_request(client, "POST", "/api/v1/assets/dam-references", json={"media_id": str(media_id)})
    second = await _json_request(client, "POST", "/api/v1/assets/dam-references", json={"media_id": str(media_id)})
    if first["id"] != second["id"]:
        raise RuntimeError("repeated DAM media reference created more than one Content Asset")
    return {
        "workspace_id": str(workspace_id),
        "media_id": str(media_id),
        "asset_id": str(first["id"]),
        "availability": media["data"]["availability"],
        "resource_version": media["data"]["resource_version"],
    }


async def main() -> None:
    password = _golden_password()
    async with async_session_factory() as db:
        rows = (
            await db.execute(
                select(User.email, User.workspace_id)
                .where(User.email.in_(["golden.source-admin@golden.internal", "golden.clone-admin@golden.internal"]))
            )
        ).all()
    workspace_by_email = {email: workspace_id for email, workspace_id in rows}
    if len(workspace_by_email) != 2:
        raise RuntimeError("Golden Seed dual Workspace admins are not available")
    source_workspace = workspace_by_email["golden.source-admin@golden.internal"]
    clone_workspace = workspace_by_email["golden.clone-admin@golden.internal"]

    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as source_client:
        source_result = await _submit_and_approve(
            source_client,
            email="golden.source-admin@golden.internal",
            workspace_id=source_workspace,
            password=password,
            label="source",
        )
        source_media = await _upload_and_reference(source_client, source_workspace)
        source_client.headers["X-Workspace-Id"] = str(clone_workspace)
        cross_workspace = await source_client.get(f"{BASE_URL}/api/v1/dam-proxy/media?page=1&page_size=10")
        if cross_workspace.status_code != 403:
            raise RuntimeError(f"cross Workspace request returned HTTP {cross_workspace.status_code}")

    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as clone_client:
        clone_result = await _submit_and_approve(
            clone_client,
            email="golden.clone-admin@golden.internal",
            workspace_id=clone_workspace,
            password=password,
            label="clone",
        )

    print(
        json.dumps(
            {
                "preflight": "real",
                "source": source_result,
                "clone": clone_result,
                "source_media": source_media,
                "cross_workspace_status": 403,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
