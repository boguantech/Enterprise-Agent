"""Prepare bounded visual input; Content owns credentials and execution."""
from __future__ import annotations

import asyncio
import base64
import os
import subprocess
import tempfile
import uuid

from integrations.content_gateway import content_gateway, VisualTagError
from integrations.oss_client import open_file_stream


def _visual_input(storage_key: str, file_type: str) -> str:
    if file_type not in {"image", "video"}:
        raise VisualTagError("MEDIA_NOT_VISUAL", retryable=False)
    with tempfile.TemporaryDirectory(prefix="dam-vision-") as directory:
        source_path = os.path.join(directory, "source")
        stream = open_file_stream(storage_key)
        try:
            with open(source_path, "wb") as target:
                size = 0
                while chunk := stream.read(64 * 1024):
                    size += len(chunk)
                    if size > 512 * 1024 * 1024:
                        raise VisualTagError("VISUAL_INPUT_TOO_LARGE", retryable=False)
                    target.write(chunk)
        finally:
            stream.close()
        output = os.path.join(directory, "frame.jpg")
        try:
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", source_path,
                            "-frames:v", "1", "-vf", "scale=1024:1024:force_original_aspect_ratio=decrease",
                            "-q:v", "3", output], check=True, capture_output=True, timeout=30)
            with open(output, "rb") as handle:
                image = handle.read(1_000_001)
            if len(image) > 1_000_000:
                raise VisualTagError("VISUAL_INPUT_TOO_LARGE", retryable=False)
            return "data:image/jpeg;base64," + base64.b64encode(image).decode("ascii")
        except (subprocess.SubprocessError, OSError) as exc:
            raise VisualTagError("VISUAL_INPUT_INVALID", retryable=False) from exc


async def generate_tags_for_media(storage_key: str, file_type: str, *, workspace_id: uuid.UUID,
                                  actor_id: uuid.UUID, upload_task_id: uuid.UUID) -> list[str]:
    image = await asyncio.to_thread(_visual_input, storage_key, file_type)
    return await content_gateway.generate_visual_tags(workspace_id=workspace_id, actor_id=actor_id,
                                                     upload_task_id=upload_task_id, image=image)
