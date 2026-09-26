"""Run real DAM -> Content C-03/C-04 typed consumer calls."""
from __future__ import annotations

import asyncio
import json
import uuid

from integrations.content_gateway import ContentGateway


async def main() -> None:
    gateway = ContentGateway()
    rows = []
    for workspace_id in (
        "ebb37162-141d-59dd-8ca2-3533bbfecbdf",
        "f6ccffac-d8f4-5ab3-9fe5-62dabe2788f3",
    ):
        workspace = uuid.UUID(workspace_id)
        listing = await gateway.get_published_scripts(workspace, page=1, page_size=50)
        detail_ids = []
        for item in listing.data:
            detail = await gateway.get_script_detail(workspace, item.publishing_job_id)
            detail_ids.append(str(detail.publishing_job_id) if detail else None)
        rows.append(
            {
                "workspace_id": workspace_id,
                "c03_total": listing.total,
                "c03_items": len(listing.data),
                "c04_ids": detail_ids,
            }
        )
    print(json.dumps(rows, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
