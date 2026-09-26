"""Keep the existing readiness file fresh during bounded asynchronous I/O."""
import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone


@asynccontextmanager
async def heartbeat(path: str, worker: str):
    async def pulse():
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        while True:
            with open(path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump({"worker": worker, "healthy": True,
                           "heartbeat_at": datetime.now(timezone.utc).isoformat()}, handle)
            os.replace(path + ".tmp", path)
            await asyncio.sleep(5)

    task = asyncio.create_task(pulse())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        if os.path.exists(path):
            os.remove(path)
