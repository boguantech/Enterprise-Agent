"""Real DAM -> Content outbox round trip for ``media.tags_changed``.

Drives the genuine service-to-service path:
  1. seed the minimum DAM projection (workspace/user/member/media/tag option)
  2. PATCH /api/v1/dam/{ws}/media/{id}/tags with a real RFC-8785 HMAC signature
  3. inspect the persisted outbox payload against the dam-content.v1 contract
  4. let the running dam-worker deliver it and report the terminal status

Everything is cleaned up at the end. Uses only real production code paths: the
tags handler, the outbox table, the worker loop and the Content inbound route.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import httpx
import rfc8785

DAM_BASE = "http://127.0.0.1:8002"
KEY_ID = "content-dam-current"
SECRET_FILE = "/tmp/dam_hmac_secret.txt"

WS = "ebb37162-141d-59dd-8ca2-3533bbfecbdf"   # DAM workspace bound to ef8919c1
ACTOR = "ded73dd5-1f4a-546a-b9eb-7c266ddb038a"  # golden.source-admin's dam_actor_id
MEDIA = str(uuid.uuid4())
DIM = str(uuid.uuid4())
OPT = str(uuid.uuid4())


def psql(sql: str) -> str:
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "postgres",
         "psql", "-U", "postgres", "-d", "unified_platform", "-t", "-A", "-c", sql],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()


def seed() -> None:
    psql(f"""
INSERT INTO dam.workspaces (id,name,content_enabled,status,created_at,updated_at)
VALUES ('{WS}','Outbox Probe WS',true,'active',now(),now())
ON CONFLICT (id) DO NOTHING;

INSERT INTO dam.users (id,email,display_name,is_super_admin,status,created_at,updated_at)
VALUES ('{ACTOR}','outbox-probe@example.test','Outbox Probe',false,'active',now(),now())
ON CONFLICT (id) DO NOTHING;

INSERT INTO dam.workspace_members (id,user_id,workspace_id,dam_role,content_role,created_at,updated_at)
SELECT gen_random_uuid(),'{ACTOR}','{WS}','dam_editor','workspace_admin',now(),now()
WHERE NOT EXISTS (SELECT 1 FROM dam.workspace_members WHERE user_id='{ACTOR}' AND workspace_id='{WS}');

INSERT INTO dam.media_files (id,workspace_id,title,original_filename,storage_key,file_type,mime_type,
  file_size,thumbnail_key,note,folder_name,relative_path,uploaded_by,upload_task_id,custom_tags,
  created_at,updated_at,checksum,etag,resource_version,availability)
VALUES ('{MEDIA}','{WS}','outbox-probe','probe.jpg','probe/probe.jpg','image','image/jpeg',
  1024,NULL,'','','','{ACTOR}',NULL,'[]'::jsonb,now(),now(),'probe-checksum','probe-etag',1,'available')
ON CONFLICT (id) DO NOTHING;

INSERT INTO dam.tag_dimensions (id,workspace_id,name,is_system,ai_prompt,"order",created_at,updated_at)
VALUES ('{DIM}','{WS}','Outbox Probe Dim',false,'',0,now(),now())
ON CONFLICT (id) DO NOTHING;

INSERT INTO dam.tag_options (id,dimension_id,value,ai_style_prompt,"order",created_at,updated_at)
VALUES ('{OPT}','{DIM}','Outbox Probe Value','',0,now(),now())
ON CONFLICT (id) DO NOTHING;
""".strip())
    print("seeded media", MEDIA)


def cleanup() -> None:
    # ``WS``/``ACTOR`` are the *shared* Golden Seed DAM projection rows: the
    # seed above only writes them ON CONFLICT DO NOTHING, so they already
    # exist and belong to the environment, not to this probe. Deleting them
    # here strips the golden binding for every later run (observed once:
    # DAM then answered ACTOR_NOT_AUTHORIZED for all golden actors). Only
    # probe-owned rows are removed.
    psql(f"""
DELETE FROM dam.integration_outbox WHERE aggregate_id='{MEDIA}';
DELETE FROM dam.media_tags WHERE media_file_id='{MEDIA}';
DELETE FROM dam.media_files WHERE id='{MEDIA}';
DELETE FROM dam.tag_options WHERE id='{OPT}';
DELETE FROM dam.tag_dimensions WHERE id='{DIM}';
""".strip())
    print("cleaned up")


def patch_tags() -> dict:
    secret = subprocess.run(
        ["docker", "compose", "exec", "-T", "dam-api", "sh", "-c",
         "printenv CONTENT_SERVICE_HMAC_CURRENT_SECRET"],
        capture_output=True, text=True, check=True, encoding="utf-8",
    ).stdout.strip()
    body = {"tag_option_ids": [OPT], "city": ""}
    raw = rfc8785.dumps(body)
    body_hash = hashlib.sha256(raw).hexdigest()
    nonce = str(uuid.uuid4())
    timestamp = int(time.time())
    path = f"/api/v1/dam/{WS}/media/{MEDIA}/tags"
    query = f"actor_id={ACTOR}"
    signing = "\n".join(["PATCH", path, query, body_hash, str(timestamp), nonce])
    signature = hmac.new(secret.encode(), signing.encode(), hashlib.sha256).hexdigest()

    headers = {
        "X-Service-Id": "content",
        "X-Key-Id": KEY_ID,
        "X-Timestamp": str(timestamp),
        "X-Nonce": nonce,
        "X-Content-Signature": f"v1={signature}",
        "X-Correlation-Id": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
        "Content-Type": "application/json; charset=utf-8",
    }
    response = httpx.patch(
        f"{DAM_BASE}{path}", params={"actor_id": ACTOR}, content=raw,
        headers=headers, timeout=60.0,
    )
    print("PATCH tags:", response.status_code, response.text[:200])
    return response.json() if response.status_code < 300 else {}


def outbox_row() -> dict | None:
    row = psql(
        "SELECT json_build_object('status',status,'event_type',event_type,"
        "'attempt_count',attempt_count,'last_error_code',last_error_code,"
        "'payload',payload_json) FROM dam.integration_outbox "
        f"WHERE aggregate_id='{MEDIA}' ORDER BY created_at DESC LIMIT 1;"
    )
    return json.loads(row) if row else None


def wait_for_terminal(timeout: float = 45.0) -> dict | None:
    deadline = time.time() + timeout
    row = None
    while time.time() < deadline:
        row = outbox_row()
        if row and row["status"] in {"delivered", "dead_letter"}:
            return row
        time.sleep(2)
    return row


def main() -> int:
    seed()
    try:
        patch_tags()

        pending = outbox_row()
        print("\n--- persisted outbox payload ---")
        print("status:", pending.get("status") if pending else None)
        print("event_type:", pending.get("event_type") if pending else None)
        payload = pending.get("payload") if pending else None
        if isinstance(payload, str):
            payload = json.loads(payload)
        if payload:
            print("envelope keys:", sorted(payload))
            print("actor keys:", sorted(payload.get("actor", {})))
            print("data:", json.dumps(payload.get("data"), ensure_ascii=False))
            occurred = payload.get("occurred_at")
            print("occurred_at parses:", bool(datetime.fromisoformat(occurred)))

        print("\n--- waiting for dam-worker delivery ---")
        final = wait_for_terminal()
        print("final status:", final.get("status") if final else None)
        print("attempt_count:", final.get("attempt_count") if final else None)
        print("last_error_code:", final.get("last_error_code") if final else None)
        return 0 if (final and final["status"] == "delivered") else 1
    finally:
        cleanup()


if __name__ == "__main__":
    sys.exit(main())
