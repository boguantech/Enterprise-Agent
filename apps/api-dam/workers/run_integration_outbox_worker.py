"""Long-running DAM transport worker; domain facts remain in the API transaction."""
from __future__ import annotations

import asyncio
import logging
import os

from workers.readiness import heartbeat
from database import async_session_factory
from workers.process_integration_outbox import process_pending_outbox_once
from workers.process_ai_tagging import process_pending_ai_tags_once

logger = logging.getLogger(__name__)


async def main() -> None:
    readiness = os.getenv("DAM_WORKER_READINESS_FILE", "/tmp/dam-worker-readiness.json")
    async with heartbeat(readiness, "dam-worker"):
      while True:
        # One failing iteration (DB blip, handler raise) must not kill the
        # process: log a stable error type and keep polling. Mirrors the
        # folder worker loop.
        try:
            await process_pending_ai_tags_once()
            async with async_session_factory() as db:
                await process_pending_outbox_once(db)
        except Exception as exc:
            logger.error("dam worker iteration failed error_type=%s", type(exc).__name__)
        await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(main())
