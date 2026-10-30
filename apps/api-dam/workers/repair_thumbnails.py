"""Workspace-scoped thumbnail repair; preview by default, --apply after approval."""
import argparse
import asyncio
import json
from sqlalchemy import select, or_, update, text
from database import async_session_factory, engine
from models.media_file import MediaFile
from models.upload_task import UploadTask
from services.upload_task_service import _store_thumbnail
from integrations.oss_client import head_object
from uuid import UUID


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace-id', type=UUID, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    missing = or_(MediaFile.thumbnail_key.is_(None), MediaFile.thumbnail_key == '')
    scope = (MediaFile.workspace_id == args.workspace_id, MediaFile.availability == 'available',
        MediaFile.file_type.in_(['image', 'video']), missing)
    async with async_session_factory() as db:
        await db.execute(text('SET TRANSACTION READ ONLY'))
        rows = (await db.execute(select(MediaFile.id, MediaFile.original_filename, MediaFile.file_size)
            .where(*scope).order_by(MediaFile.id))).all()
        candidates = [{'id': str(r.id), 'filename': r.original_filename, 'bytes': r.file_size} for r in rows]
    print(json.dumps({'workspace_id': str(args.workspace_id), 'mode': 'apply' if args.apply else 'dry-run',
        'candidates': candidates}, ensure_ascii=False))
    failures = 0
    if args.apply:
        for candidate in candidates:
            try:
                async with async_session_factory() as db:
                    media = (await db.execute(select(MediaFile).where(MediaFile.id == UUID(candidate['id']), *scope))).scalar_one_or_none()
                    if media is None:
                        continue
                    task = UploadTask(storage_key=media.storage_key, original_filename=media.original_filename,
                        content_type=media.mime_type)
                    await db.commit()
                    key = await _store_thumbnail(task)
                    info = await asyncio.to_thread(head_object, key)
                    if not info:
                        raise RuntimeError('thumbnail_object_missing')
                    result = await db.execute(update(MediaFile).where(MediaFile.id == UUID(candidate['id']), *scope)
                        .values(thumbnail_key=key))
                    await db.commit()
                    print(json.dumps({'id': candidate['id'], 'result': 'updated' if result.rowcount else 'changed_concurrently',
                        'preview_bytes': info['content_length']}))
            except Exception as exc:
                failures += 1
                print(json.dumps({'id': candidate['id'], 'result': 'failed', 'error_type': type(exc).__name__}))
    await engine.dispose()
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    asyncio.run(main())
