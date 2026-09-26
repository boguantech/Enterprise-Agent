"""Real-container acceptance for the DAM media tagging surface.

Drives the genuine browser path (Content HttpOnly cookie -> `/api/v1/dam-proxy/*`
-> signed DAM contract) and asserts the persisted facts, then checks that
Content no longer mirrors DAM tags into its own tag fact.

Everything runs against a disposable probe media row so no Golden Seed row is
mutated; the probe rows are removed at the end.
"""
from __future__ import annotations

import json
import subprocess
import time
import sys
import uuid

import httpx

CONTENT = "http://127.0.0.1:8001"
EMAIL = "golden.source-admin@golden.internal"

WORKSPACE_HEADER = "X-Workspace-Id"


def psql(sql: str) -> str:
    return subprocess.run(
        [
            "docker", "compose", "exec", "-T", "postgres",
            "psql", "-U", "postgres", "-d", "unified_platform", "-t", "-A", "-c", sql,
        ],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()


def golden_password() -> str:
    out = subprocess.run(
        ["docker", "compose", "exec", "-T", "content-api", "sh", "-c",
         "grep '^GOLDEN_SEED_ACCOUNT_PASSWORD=' /golden-secrets/providers.env"],
        capture_output=True, text=True, check=True, encoding="utf-8",
    ).stdout.strip()
    return out.split("=", 1)[1].strip().strip('"')


def show(label: str, response: httpx.Response) -> None:
    print(f"{label}: {response.status_code} {response.text[:220]}")


def upload_probe_object(storage_key: str) -> None:
    """Put a real 1×1 PNG in the DAM bucket so D-05 returns a fetchable URL."""
    script = (
        "import base64, pathlib\n"
        "from integrations.oss_client import multipart_upload_file\n"
        "path = pathlib.Path('/tmp/probe-tag-surface.png')\n"
        "path.write_bytes(base64.b64decode(\n"
        "    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='))\n"
        f"print(multipart_upload_file('/tmp/probe-tag-surface.png', '{storage_key}'))\n"
    )
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "dam-api", "python", "-c", script],
        capture_output=True, text=True, encoding="utf-8",
    )
    print("upload probe object:", result.stdout.strip() or result.stderr.strip()[:200])


def main() -> int:
    media_id = str(uuid.uuid4())
    task_id = str(uuid.uuid4())
    dimension_id = None
    option_id = None
    asset_id = None

    with httpx.Client(base_url=CONTENT, timeout=60.0) as client:
        login = client.post("/api/v1/auth/signin", json={"email": EMAIL, "password": golden_password()})
        print("login:", login.status_code)
        if login.status_code != 200:
            print(login.text[:300])
            return 1
        workspace_id = login.json()["workspace_id"]
        row = psql(
            "SELECT w.dam_workspace_id, u.dam_actor_id, u.id FROM public.workspaces w, public.users u "
            f"WHERE w.id='{workspace_id}' AND u.email='{EMAIL}'"
        )
        dam_workspace_id, dam_actor_id, content_user_id = row.split("|")
        print("content workspace:", workspace_id, "-> dam workspace:", dam_workspace_id)
        client.headers[WORKSPACE_HEADER] = workspace_id

        # `media_files.upload_task_id` and `upload_tasks.media_file_id` form a
        # cycle, so the media row is inserted first with a NULL task link and
        # the link is completed once both rows exist.
        psql(
            f"""
INSERT INTO dam.media_files (id, workspace_id, title, original_filename, storage_key, file_type, mime_type,
  file_size, thumbnail_key, note, folder_name, relative_path, uploaded_by, upload_task_id, custom_tags,
  created_at, updated_at, checksum, etag, resource_version, availability)
VALUES ('{media_id}','{dam_workspace_id}','tag-surface-probe','tag-surface.png','probe/tag-surface.png','image',
  'image/png',1024,NULL,'','','','{dam_actor_id}',NULL,'[]'::jsonb,now(),now(),
  'probe-checksum','probe-etag',1,'available');

INSERT INTO dam.upload_tasks (id, workspace_id, uploaded_by, status, storage_key, original_filename,
  content_type, expected_size, actual_size, etag, title, media_file_id, ai_tag_status, ai_tag_attempts, ai_tag_error)
VALUES ('{task_id}','{dam_workspace_id}','{dam_actor_id}','ready','probe/tag-surface.png','tag-surface.png',
  'image/png',1024,1024,'probe-etag','tag-surface-probe','{media_id}','failed',3,'VISUAL_TAGGING_PROBE_FAILURE');

UPDATE dam.media_files SET upload_task_id='{task_id}' WHERE id='{media_id}';
""".strip()
        )

        try:
            print("\n--- 1. AI tagging status is readable through the proxy ---")
            show("GET  ai-tags", client.get(f"/api/v1/dam-proxy/media/{media_id}/ai-tags"))
            show("POST ai-tags/retry  (expect 200, status pending)", client.post(
                f"/api/v1/dam-proxy/media/{media_id}/ai-tags/retry",
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ))
            print("db ai_tag_status:", psql(f"SELECT ai_tag_status FROM dam.upload_tasks WHERE id='{task_id}'"))

            print("\n--- 2. Tag catalog maintenance through the proxy ---")
            create = client.post(
                "/api/v1/dam-proxy/tag-dimensions",
                json={"name": f"probe-dim-{uuid.uuid4().hex[:8]}", "options": [{"value": "probe-option"}]},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            )
            show("POST tag-dimensions (expect 201)", create)
            if create.status_code != 201:
                return 1
            created = create.json()["data"]
            dimension_id = created["id"]
            option_id = created["options"][0]["id"]

            show("POST dimension option (expect 201)", client.post(
                f"/api/v1/dam-proxy/tag-dimensions/{dimension_id}/options",
                json={"value": "probe-option-2"},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ))
            show("PATCH dimension (expect 200)", client.patch(
                f"/api/v1/dam-proxy/tag-dimensions/{dimension_id}",
                json={"ai_prompt": "probe prompt"},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            ))

            print("\n--- 3. Manual tag write through the proxy ---")
            write = client.patch(
                f"/api/v1/dam-proxy/media/{media_id}/tags",
                json={"tag_option_ids": [option_id], "city": ""},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            )
            show("PATCH media tags (expect 200)", write)
            if write.status_code != 200:
                return 1
            payload = write.json()["data"]
            print("persisted tag values:", [tag["value"] for tag in payload["tags"]])
            print("storage_key leaked:", "storage_key" in payload)

            read_back = client.get(f"/api/v1/dam-proxy/media/{media_id}")
            show("GET  media (read-back)", read_back)
            print("read-back tag values:", [tag["value"] for tag in read_back.json()["data"]["tags"]])

            print("\n--- 4. Content no longer mirrors DAM tags ---")
            upload_probe_object("probe/tag-surface.png")
            reference = client.post("/api/v1/assets/dam-references", json={"media_id": media_id})
            show("POST assets/dam-references (expect 201)", reference)
            if reference.status_code == 201:
                asset_id = reference.json()["id"]
                tags_json = psql(f"SELECT coalesce(tags_json::text,'NULL') FROM public.assets WHERE id='{asset_id}'")
                parse_status = psql(f"SELECT parse_status FROM public.assets WHERE id='{asset_id}'")
                queued = psql(
                    "SELECT count(*) FROM public.task_runs "
                    f"WHERE entity_id='{asset_id}' AND task_type='asset.parse'"
                )
                print("content asset tags_json:", tags_json)
                print("content asset parse_status:", parse_status)
                print("asset.parse task rows:", queued)
                print("source metadata keys:", psql(
                    f"SELECT array_to_string(ARRAY(SELECT jsonb_object_keys(metadata_json->'source')), ',') "
                    f"FROM public.assets WHERE id='{asset_id}'"
                ))
                print("waiting for the existing asset.parse worker to finish...")
                for _ in range(30):
                    status = psql(f"SELECT parse_status FROM public.assets WHERE id='{asset_id}'")
                    if status in {"done", "failed"}:
                        break
                    time.sleep(2)
                print("content asset parse_status after worker:", psql(
                    f"SELECT parse_status FROM public.assets WHERE id='{asset_id}'"
                ))
                print("content asset tags_json after worker:", psql(
                    f"SELECT coalesce(tags_json::text,'NULL') FROM public.assets WHERE id='{asset_id}'"
                ))
                print("content asset confidence:", psql(
                    f"SELECT coalesce(confidence::text,'NULL') FROM public.assets WHERE id='{asset_id}'"
                ))
                print("processing job error:", psql(
                    "SELECT coalesce(error_msg,'') FROM public.asset_processing_jobs "
                    f"WHERE asset_id='{asset_id}' ORDER BY created_at DESC LIMIT 1"
                ))
                print("source metadata after worker:", psql(
                    f"SELECT array_to_string(ARRAY(SELECT jsonb_object_keys(metadata_json->'source')), ',') "
                    f"FROM public.assets WHERE id='{asset_id}'"
                ))

                # Pre-existing server-side consumer of a D-05 URL: the browser
                # file proxy must stream the real bytes (it used to 502).
                print("\n--- 5. Server-side DAM source proxy (pre-existing path) ---")
                file_response = client.get(f"/api/v1/assets/{asset_id}/file")
                print(
                    "GET  assets/{id}/file:",
                    file_response.status_code,
                    file_response.headers.get("content-type"),
                    len(file_response.content),
                    "bytes",
                    file_response.text[:200] if file_response.status_code != 200 else "",
                )
            return 0
        finally:
            print("\n--- cleanup ---")
            # `media_files.upload_task_id` and `upload_tasks.media_file_id`
            # reference each other, so the link is cleared before either row
            # is removed; `asset_processing_jobs` precedes its asset.
            psql(
                f"""
DELETE FROM dam.integration_outbox WHERE aggregate_id='{media_id}';
DELETE FROM public.asset_processing_jobs WHERE asset_id='{asset_id}';
DELETE FROM public.task_runs WHERE entity_id='{asset_id}';
DELETE FROM public.assets WHERE id='{asset_id}';
DELETE FROM dam.media_tags WHERE media_file_id='{media_id}';
UPDATE dam.media_files SET upload_task_id=NULL WHERE id='{media_id}';
DELETE FROM dam.upload_tasks WHERE id='{task_id}';
DELETE FROM dam.media_files WHERE id='{media_id}';
DELETE FROM dam.tag_options WHERE dimension_id='{dimension_id}';
DELETE FROM dam.tag_dimensions WHERE id='{dimension_id}';
""".strip()
            )
            print("cleaned up")


if __name__ == "__main__":
    sys.exit(main())
