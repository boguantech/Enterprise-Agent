"""Exercise the real DAM media deletion -> Content lifecycle callback contract.

Run inside the Content API container after the real two-workspace acceptance
has created the media id below.  The script only records runtime ids/statuses;
it never relies on a manifest file or an out-of-band digest.
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid

import httpx
from sqlalchemy import func, select, text

from app.adapters.dam_contract import DamHmacSigner
from app.config import settings
from app.database import async_session_factory
from app.models.inbound_dam_receipt import InboundDamReceipt


DAM_WORKSPACE_ID = uuid.UUID(os.environ.get("C02_DAM_WORKSPACE_ID", "ebb37162-141d-59dd-8ca2-3533bbfecbdf"))
MEDIA_ID = uuid.UUID(os.environ.get("C02_MEDIA_ID", "9a77d06b-5e8a-46bf-a7f8-01c8495730fb"))
ACTOR_ID = uuid.UUID(os.environ.get("C02_ACTOR_ID", "a154fd94-4d3f-510c-b71e-a34a9c48880d"))
DAM_BASE = os.environ.get("DAM_API_BASE", "http://dam-api:8002")


async def main() -> None:
    async with async_session_factory() as db:
        before = int(
            (await db.execute(select(func.count()).select_from(InboundDamReceipt).where(InboundDamReceipt.event_id.is_not(None)))).scalar_one()
        )

    path = f"/api/v1/dam/{DAM_WORKSPACE_ID}/media/{MEDIA_ID}"
    headers = DamHmacSigner.from_settings().sign(
        service_id="content", method="DELETE", path=path,
        query_items={"actor_id": str(ACTOR_ID)}, body=None
    )
    headers["Idempotency-Key"] = f"c02-{uuid.uuid4()}"
    async with httpx.AsyncClient(base_url=DAM_BASE, timeout=20.0) as client:
        response = await client.delete(path, params={"actor_id": str(ACTOR_ID)}, headers=headers)
    if response.status_code != 204:
        raise RuntimeError(f"DAM delete failed: {response.status_code} {response.text[:500]}")

    receipt = None
    for _ in range(30):
        async with async_session_factory() as db:
            # Approval callbacks and lifecycle callbacks share the transport
            # receipt table. Select the C-02 response by aggregate id.
            rows = (
                await db.execute(
                    select(InboundDamReceipt)
                    .where(InboundDamReceipt.event_id.is_not(None))
                    .order_by(InboundDamReceipt.created_at.desc())
                )
            ).scalars().all()
            receipt = next(
                (
                    row for row in rows
                    if isinstance(row.safe_response_json, dict)
                    and str(row.safe_response_json.get("data", {}).get("aggregate_id")) == str(MEDIA_ID)
                ),
                None,
            )
            if receipt is not None:
                break
        await asyncio.sleep(1)

    if receipt is None or not receipt.safe_response_json:
        raise RuntimeError("Content did not receive a durable DAM lifecycle receipt")
    payload = receipt.safe_response_json
    if payload.get("data", {}).get("status") not in {"applied", "stale"}:
        raise RuntimeError(f"unexpected lifecycle response: {payload}")

    async with async_session_factory() as db:
        after = int(
            (await db.execute(select(func.count()).select_from(InboundDamReceipt).where(InboundDamReceipt.event_id.is_not(None)))).scalar_one()
        )
        event_payload = (
            await db.execute(
                text(
                    "SELECT payload_json FROM dam.integration_outbox "
                    "WHERE event_id = :event_id"
                ),
                {"event_id": receipt.event_id},
            )
        ).scalar_one()

    # Re-deliver the same event with a fresh nonce.  The event receipt unique
    # constraint must return the stored safe response instead of reapplying it.
    reverse_signer = DamHmacSigner(
        current_key_id=settings.DAM_SERVICE_HMAC_CURRENT_KEY_ID,
        current_secret=settings.DAM_SERVICE_HMAC_CURRENT_SECRET,
        previous_key_id=settings.DAM_SERVICE_HMAC_PREVIOUS_KEY_ID,
        previous_secret=settings.DAM_SERVICE_HMAC_PREVIOUS_SECRET,
        expected_service_id="content",
    )
    duplicate_headers = reverse_signer.sign(
        service_id="dam", method="POST", path="/api/v1/integrations/dam/events",
        query_items=None, body=event_payload,
    )
    duplicate_headers["Idempotency-Key"] = str(receipt.event_id)
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8001", timeout=20.0) as client:
        duplicate_response = await client.post(
            "/api/v1/integrations/dam/events", json=event_payload, headers=duplicate_headers
        )
    if duplicate_response.status_code != 200 or duplicate_response.json().get("data", {}).get("duplicate") is not True:
        raise RuntimeError(f"C-02 duplicate delivery was not deduplicated: {duplicate_response.status_code} {duplicate_response.text[:500]}")

    # A repeated event is deduplicated by the RequestReceipt-style event key.
    # The transport worker may retry; the resulting response must remain safe.
    print(json.dumps({
        "dam_delete_status": response.status_code,
        "event_id": str(receipt.event_id),
        "aggregate_id": str(MEDIA_ID),
        "content_receipt_status": payload["data"]["status"],
        "content_receipt_count_before": before,
        "content_receipt_count_after": after,
        "duplicate_delivery": True,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
