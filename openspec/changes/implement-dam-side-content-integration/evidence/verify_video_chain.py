"""Run a real Content script -> DAM finished-video -> D-06/D-08 chain."""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path

import httpx
from sqlalchemy import select

from app.database import async_session_factory
from app.models.publishing_job import PublishingJob
from app.models.user import User


BASE_URL = "http://127.0.0.1:8001"


def password() -> str:
    for line in Path("/golden-secrets/providers.env").read_text(encoding="utf-8").splitlines():
        if line.startswith("GOLDEN_SEED_ACCOUNT_PASSWORD="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("Golden Seed password is unavailable")


async def request(client: httpx.AsyncClient, method: str, path: str, **kwargs):
    response = await client.request(method, f"{BASE_URL}{path}", **kwargs)
    if response.status_code >= 400:
        raise RuntimeError(f"{method} {path}: HTTP {response.status_code} {response.text[:500]}")
    return None if response.status_code == 204 else response.json()


async def main() -> None:
    async with async_session_factory() as db:
        row = (
            await db.execute(
                select(User.workspace_id)
                .where(User.email == "golden.source-admin@golden.internal")
            )
        ).scalar_one()
        job = (
            await db.execute(
                select(PublishingJob)
                .where(
                    PublishingJob.workspace_id == row,
                    PublishingJob.approval_status == "confirmed",
                    PublishingJob.payload_snapshot["content_type"].as_string() == "script",
                )
                .order_by(PublishingJob.confirmed_at.desc())
                .limit(1)
            )
        ).scalar_one()
    workspace_id = uuid.UUID(str(row))
    script_id = uuid.UUID(str(job.id))

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        await request(
            client,
            "POST",
            "/api/v1/auth/signin",
            json={"email": "golden.source-admin@golden.internal", "password": password()},
        )
        client.headers["X-Workspace-Id"] = str(workspace_id)
        status = await request(client, "GET", f"/api/v1/publish/dam-integration-status?workspace_id={workspace_id}")
        if status.get("mode") != "real" or status.get("ready") is not True:
            raise RuntimeError("real DAM preflight did not pass")

        create = await request(
            client,
            "POST",
            "/api/v1/dam-proxy/upload-tasks",
            headers={"Idempotency-Key": f"video-upload-{uuid.uuid4()}"},
            json={
                "filename": "acceptance-finished-video.mp4",
                "file_size": 19,
                "content_type": "video/mp4",
                "resource_type": "finished_video",
                "title": "acceptance finished video",
                "folder_name": "acceptance-real",
                "script_ids": [str(script_id)],
            },
        )
        task = create["data"]
        upload_url = task["upload_url"].replace("http://localhost:9000", "http://minio:9000")
        async with httpx.AsyncClient(timeout=30) as storage:
            uploaded = await storage.post(
                upload_url,
                data=task["fields"],
                files={"file": ("acceptance-finished-video.mp4", b"fake-video-bytes\n", "video/mp4")},
            )
        if uploaded.status_code not in {200, 201, 204}:
            raise RuntimeError(f"MinIO video upload failed: {uploaded.status_code}")

        confirmed = await request(
            client,
            "POST",
            f"/api/v1/dam-proxy/upload-tasks/{task['task_id']}/confirm",
            headers={"Idempotency-Key": f"video-confirm-{uuid.uuid4()}"},
        )
        if confirmed["data"]["resource_type"] != "finished_video":
            raise RuntimeError("upload confirm did not preserve finished_video resource type")

        pending = await request(
            client,
            "GET",
            "/api/v1/dam-proxy/review-tasks?target_type=finished_video&review_status=pending_review&page_size=50",
        )
        task_row = next(
            item for item in pending["data"] if item["target_type"] == "finished_video"
        )
        video_id = uuid.UUID(str(task_row["target_id"]))
        review_id = uuid.UUID(str(task_row["review_task_id"]))
        approved = await request(
            client,
            "POST",
            f"/api/v1/dam-proxy/review-tasks/{review_id}/review",
            headers={"Idempotency-Key": f"video-review-{review_id}"},
            json={"action": "approve", "review_comment": "real D-06/D-08 acceptance"},
        )
        if approved["data"]["status"] != "approved":
            raise RuntimeError("finished video did not approve")

        source_after = await request(client, "GET", f"/api/v1/publish/jobs/{script_id}")
        if source_after.get("approval_status") != "confirmed":
            raise RuntimeError("source script approval fact changed during video review")
        approved_tasks = await request(
            client,
            "GET",
            "/api/v1/dam-proxy/review-tasks?target_type=finished_video&review_status=approved&page_size=50",
        )
        if sum(1 for item in approved_tasks["data"] if item.get("target_id") == str(video_id)) != 1:
            raise RuntimeError("finished video does not have exactly one approval fact")

        videos = None
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            videos = await request(client, "GET", "/api/v1/dam-proxy/videos?page=1&page_size=50")
            if any(str(item["id"]) == str(video_id) for item in videos["data"]):
                break
            await asyncio.sleep(1)
        else:
            raise RuntimeError("approved finished video not visible through D-06 list")

        detail = await request(client, "GET", f"/api/v1/dam-proxy/videos/{video_id}")
        download = await request(client, "GET", f"/api/v1/dam-proxy/videos/{video_id}/download")
        if detail["data"]["review_status"] != "approved" or detail["data"]["availability"] != "available":
            raise RuntimeError("D-07 detail did not preserve approved+available state")
        if not download["data"].get("url") or download["data"]["resource_id"] != str(video_id):
            raise RuntimeError("D-08 did not return a short-lived access result")

        print(json.dumps({
            "workspace_id": str(workspace_id),
            "source_script_submission_id": str(script_id),
            "video_id": str(video_id),
            "review_task_id": str(review_id),
            "d06_items": len(videos["data"]),
            "d07_review_status": detail["data"]["review_status"],
            "d07_availability": detail["data"]["availability"],
            "d08_resource_version": download["data"]["resource_version"],
        }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
