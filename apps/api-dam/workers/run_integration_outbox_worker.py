"""Long-running DAM transport worker; domain facts remain in the API transaction.

One process runs three loops concurrently:

* ``ai-tags``  — ``process_pending_ai_tags_once`` claims ``UploadTask``
* ``outbox``   — ``process_pending_outbox_once`` claims ``IntegrationOutbox``
* ``folder``   — ``claim_pending_task``/``process_task`` claim ``FolderDownloadTask``

They used to be two containers (``dam-worker`` and ``dam-folder-worker``) built
from the same image, differing only in ``command:``. Their claim sets are
disjoint and both use ``with_for_update(skip_locked=True)``, so running them in
one process costs nothing in correctness and removes a near-duplicate service
block, a container and a readiness file.

Why asyncio tasks rather than one interleaved loop: the folder loop's payload is
a blocking multi-GB zip build handed to ``asyncio.to_thread`` while it holds a
300s lease renewed every ~100s. Serialising that behind outbox delivery would
let one large export delay every other DAM task. Each loop keeps its own
per-iteration ``except Exception`` so a failure in one does not stop the others.
"""
from __future__ import annotations

import asyncio
import logging
import os

from workers.readiness import heartbeat
from database import async_session_factory
from workers.process_integration_outbox import process_pending_outbox_once
from workers.process_ai_tagging import process_pending_ai_tags_once
from workers.process_folder_download_tasks import claim_pending_task as claim_folder_task
from workers.process_folder_download_tasks import process_task as process_folder_task

logger = logging.getLogger(__name__)


async def _run_loop(name: str, iteration, interval: float) -> None:
    """Poll ``iteration`` forever, surviving any single failure.

    The name is logged on every failure so an operator can tell which of the
    three loops is unhealthy without attaching a debugger.
    """
    while True:
        try:
            await iteration()
        except Exception as exc:
            logger.error("dam worker loop failed loop=%s error_type=%s", name, type(exc).__name__)
        await asyncio.sleep(interval)


async def _ai_tags_iteration() -> None:
    await process_pending_ai_tags_once()


async def _outbox_iteration() -> None:
    async with async_session_factory() as db:
        await process_pending_outbox_once(db)


async def _folder_iteration() -> None:
    async with async_session_factory() as db:
        task = await claim_folder_task(db)
    if task is not None:
        await process_folder_task(task)


async def main() -> None:
    readiness = os.getenv("DAM_WORKER_READINESS_FILE", "/tmp/dam-worker-readiness.json")
    async with heartbeat(readiness, "dam-worker"):
        await asyncio.gather(
            _run_loop("ai-tags", _ai_tags_iteration, 2),
            _run_loop("outbox", _outbox_iteration, 2),
            _run_loop("folder", _folder_iteration, 5),
        )


if __name__ == "__main__":
    asyncio.run(main())
