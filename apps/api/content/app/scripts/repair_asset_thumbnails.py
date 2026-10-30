"""Repair missing/original-sized offer previews within one Workspace; defaults to dry-run."""
import argparse
import asyncio
import json
from pathlib import Path
from uuid import UUID
from sqlalchemy import select, update, or_, text
from app.database import async_session_factory, engine
from app.adapters.storage import LocalStorageAdapter
from app.application.asset_service import AssetService
from app.models.asset import Asset
from app.models.offer import Offer


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace-id', type=UUID, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    storage = LocalStorageAdapter()
    scope = (Offer.workspace_id == args.workspace_id, Asset.scope_type == 'offer', Asset.asset_type == 'image',
        Asset.status == 'ready', or_(Asset.source_domain.is_(None), Asset.source_domain != 'dam'))
    async with async_session_factory() as db:
        await db.execute(text('SET TRANSACTION READ ONLY'))
        rows = (await db.execute(select(Asset.id, Asset.scope_id, Asset.storage_uri, Asset.preview_uri, Asset.file_name)
            .join(Offer, Offer.id == Asset.scope_id).where(*scope).order_by(Asset.id))).all()
        candidates = [dict(r._mapping) for r in rows if r.storage_uri and (not r.preview_uri or
            r.preview_uri == r.storage_uri or not Path(storage.get_absolute_path(r.preview_uri)).is_file())]
    print(json.dumps({'workspace_id': str(args.workspace_id), 'mode': 'apply' if args.apply else 'dry-run',
        'candidates': [{'id': str(r['id']), 'filename': r['file_name'],
            'source_exists': Path(storage.get_absolute_path(r['storage_uri'])).is_file(),
            'reason': 'original_as_preview' if r['preview_uri'] == r['storage_uri'] else 'missing_preview'} for r in candidates]}, ensure_ascii=False))
    failures = 0
    if args.apply:
        for row in candidates:
            try:
                async with async_session_factory() as db:
                    preview = await AssetService(db, storage)._generate_image_thumbnail(
                        Asset(id=row['id'], scope_id=row['scope_id']), storage.get_absolute_path(row['storage_uri']))
                    if not preview:
                        raise RuntimeError('thumbnail_generation_failed')
                    valid_offer_ids = select(Offer.id).where(Offer.workspace_id == args.workspace_id)
                    result = await db.execute(update(Asset).where(Asset.id == row['id'], Asset.scope_type == 'offer',
                        Asset.scope_id.in_(valid_offer_ids), Asset.storage_uri == row['storage_uri'],
                        Asset.preview_uri == row['preview_uri']).values(preview_uri=preview))
                    await db.commit()
                    if not result.rowcount:
                        await storage.delete_file(preview)
                    print(json.dumps({'id': str(row['id']), 'result': 'updated' if result.rowcount else 'changed_concurrently',
                        'preview_bytes': Path(storage.get_absolute_path(preview)).stat().st_size if result.rowcount else None}))
            except Exception as exc:
                failures += 1
                print(json.dumps({'id': str(row['id']), 'result': 'failed', 'error_type': type(exc).__name__}))
    await engine.dispose()
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    asyncio.run(main())
