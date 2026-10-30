from __future__ import annotations

import asyncio
import builtins
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from tempfile import TemporaryDirectory

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import noload

from app.adapters.asset_parser import AssetParser, MetadataExtractor
from app.adapters.dam_contract import (
    DamContractError,
    get_dam_contract_client,
    require_real_mode_configuration,
)
from app.adapters.storage import StorageAdapter
from app.application.dam_identity_service import dam_binding_resolver
from app.exceptions import AppError, ConflictError, NotFoundError
from app.infrastructure.asset_repo import AssetProcessingJobRepository, AssetRepository, AssetSliceRepository
from app.models.asset import Asset
from app.models.asset_slice import AssetSlice
from app.models.task_run import TaskRun
from app.schemas.asset import AssetCopyCreate, AssetResponse, AssetUploadMeta
from app.schemas.dam_integration import DamMediaReconcileTaskParams

logger = logging.getLogger(__name__)

_AUTO_TAG_SEMAPHORE: asyncio.Semaphore | None = None
AUTO_TAG_TIMEOUT_SECONDS = 120
ASSET_UPLOAD_MAX_BYTES = 25 * 1024 * 1024


def _asset_job_timestamp() -> datetime:
    """Return UTC in the naive representation used by asset job columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _asset_source(asset: Asset) -> dict:
    metadata = asset.metadata_json if isinstance(asset.metadata_json, dict) else {}
    source = metadata.get("source")
    return dict(source) if isinstance(source, dict) else {}


def _dam_media_source_projection(projection: dict) -> dict:
    return {
        "domain": "dam",
        "resource_id": str(projection["id"]),
        "resource_version": int(projection["resource_version"]),
        "checksum": str(projection["checksum"]),
        "etag": str(projection["etag"]),
        "availability": str(projection["availability"]),
        "source_deleted": projection["availability"] == "deleted",
        "updated_at": projection.get("updated_at"),
    }


async def _stream_source_to_file(url: str, dest: Path) -> None:
    """Fetch a short-lived source URL into ``dest`` within the proxy size bound."""
    import httpx

    from app.config import settings

    async with httpx.AsyncClient(timeout=60.0, follow_redirects=False) as client:
        async with client.stream("GET", url) as remote:
            if remote.status_code != 200:
                raise DamContractError(
                    "SOURCE_FILE_UNRETRIEVABLE",
                    "Source file could not be retrieved",
                    502,
                )
            written = 0
            with dest.open("wb") as handle:
                async for chunk in remote.aiter_bytes():
                    written += len(chunk)
                    if written > settings.DAM_PROXY_MAX_BYTES:
                        raise DamContractError(
                            "SOURCE_FILE_TOO_LARGE",
                            "Source file exceeds the parse size limit",
                            413,
                        )
                    handle.write(chunk)


def _auto_tag_semaphore() -> asyncio.Semaphore:
    """Limit concurrent vision tagging calls per app process.

    Local vision models such as Ollama/qwen3-vl can stall when several
    multi-megabyte image requests hit at once. Keep upload parsing moving by
    serializing the expensive AI tagging phase; metadata extraction and slice
    generation still run normally before this point.
    """
    global _AUTO_TAG_SEMAPHORE
    if _AUTO_TAG_SEMAPHORE is None:
        _AUTO_TAG_SEMAPHORE = asyncio.Semaphore(1)
    return _AUTO_TAG_SEMAPHORE


class AssetService:
    def __init__(self, session: AsyncSession, storage: StorageAdapter):
        self.session = session
        self.repo = AssetRepository(session)
        self.slice_repo = AssetSliceRepository(session)
        self.job_repo = AssetProcessingJobRepository(session)
        self.storage = storage

    def _stored_file_exists(self, storage_uri: str | None) -> bool:
        if not storage_uri or self.storage is None:
            return False
        try:
            return os.path.isfile(self.storage.get_absolute_path(storage_uri))
        except (OSError, ValueError):
            return False

    def project_asset(self, asset: Asset) -> AssetResponse:
        """Project byte availability without mutating persisted processing state."""
        if asset.source_domain == "dam":
            source_availability = str(_asset_source(asset).get("availability") or "unavailable")
            availability = (
                source_availability
                if source_availability in {"available", "unavailable", "deleted"}
                else "unavailable"
            )
            # DAM references do not persist local previews; their cover is read through the DAM contract.
            preview_availability = "unavailable"
        elif asset.asset_type == "copy":
            availability = "available"
            preview_availability = "unavailable"
        else:
            original_available = self._stored_file_exists(asset.storage_uri)
            preview_available = asset.preview_uri != asset.storage_uri and self._stored_file_exists(asset.preview_uri)
            availability = "available" if original_available else "unavailable"
            if preview_available:
                preview_availability = "available"
            else:
                preview_availability = "unavailable"

        return AssetResponse.model_validate(asset).model_copy(
            update={
                "availability": availability,
                "preview_availability": preview_availability,
            }
        )

    def project_assets(self, assets: builtins.list[Asset]) -> builtins.list[AssetResponse]:
        return [self.project_asset(asset) for asset in assets]

    async def upload(
        self,
        file_content: bytes,
        file_name: str,
        mime_type: str | None,
        meta: AssetUploadMeta,
    ) -> Asset:
        if len(file_content) > ASSET_UPLOAD_MAX_BYTES:
            raise AppError("ASSET_FILE_TOO_LARGE", "单个素材文件不能超过 25 MiB。", 413)
        import hashlib
        file_hash = hashlib.sha256(file_content).hexdigest()
        storage_uri = await self.storage.save_file(
            file_content, file_name, sub_path=str(meta.scope_id)
        )
        return await self.repo.create(
            scope_type=meta.scope_type.value,
            scope_id=meta.scope_id,
            asset_type=meta.asset_type.value,
            file_name=file_name,
            mime_type=mime_type,
            storage_uri=storage_uri,
            language=meta.language,
            file_hash=file_hash,
        )

    async def check_duplicate(
        self,
        file_hash: str,
        scope_type: str | None = None,
        scope_id: uuid.UUID | None = None,
    ) -> Asset | None:
        return await self.repo.find_by_hash(file_hash, scope_type=scope_type, scope_id=scope_id)

    async def reference_dam_media(
        self,
        *,
        local_user_id: uuid.UUID,
        local_workspace_id: uuid.UUID,
        media_id: uuid.UUID,
    ) -> Asset:
        """Create a local soft reference without copying bytes or short-lived URLs."""
        require_real_mode_configuration()
        binding = await dam_binding_resolver.resolve(
            self.session,
            local_user_id=local_user_id,
            local_workspace_id=local_workspace_id,
        )
        media = await get_dam_contract_client().get_media(
            binding=binding,
            media_id=media_id,
        )
        if media.workspace_id != binding.dam_workspace_id:
            raise DamContractError("WORKSPACE_MISMATCH", "Media belongs to another Workspace", 403)
        if media.availability != "available":
            raise DamContractError(
                "SOURCE_UNAVAILABLE",
                "Only available media can be referenced",
                409,
            )

        existing = await self._find_dam_asset(local_workspace_id, media.id)
        if existing is not None:
            await self._refresh_dam_asset_source(existing, media.model_dump(mode="json"))
            return existing

        source = _dam_media_source_projection(media.model_dump(mode="json"))
        asset = Asset(
            scope_type="workspace",
            scope_id=local_workspace_id,
            asset_type=media.file_type,
            file_name=media.original_filename,
            title=media.title,
            mime_type=media.mime_type,
            storage_uri=None,
            preview_uri=None,
            metadata_json={"source": source},
            parse_status="pending",
            status="ready",
            tags_json=None,
            source_domain="dam",
            source_resource_id=str(media.id),
        )
        try:
            async with self.session.begin_nested():
                self.session.add(asset)
                await self.session.flush()
            return asset
        except IntegrityError:
            existing = await self._find_dam_asset(local_workspace_id, media.id)
            if existing is None:
                raise
            await self._refresh_dam_asset_source(existing, media.model_dump(mode="json"))
            return existing

    async def list_dam_media(
        self,
        *,
        local_user_id: uuid.UUID,
        local_workspace_id: uuid.UUID,
        page: int,
        page_size: int,
        q: str | None = None,
    ):
        require_real_mode_configuration()
        binding = await dam_binding_resolver.resolve(
            self.session,
            local_user_id=local_user_id,
            local_workspace_id=local_workspace_id,
        )
        query: dict[str, object] = {
            "availability": "available",
            "page": page,
            "page_size": page_size,
        }
        if str(q or "").strip():
            query["q"] = str(q).strip()
        return await get_dam_contract_client().list_media(
            binding=binding,
            query=query,
        )

    async def get_dam_media_access(
        self,
        asset: Asset,
        *,
        local_user_id: uuid.UUID,
        representation: Literal["original", "thumbnail"],
    ):
        require_real_mode_configuration()
        if asset.source_domain != "dam" or not asset.source_resource_id:
            raise ConflictError("Asset is not a DAM media reference")
        source = _asset_source(asset)
        if source.get("availability") != "available":
            raise DamContractError("SOURCE_UNAVAILABLE", "Source media is unavailable", 409)
        binding = await dam_binding_resolver.resolve(
            self.session,
            local_user_id=local_user_id,
            local_workspace_id=asset.scope_id,
        )
        client = get_dam_contract_client()
        operation = client.get_media_download if representation == "original" else client.get_media_preview
        access = await operation(
            binding=binding,
            media_id=uuid.UUID(asset.source_resource_id),
            audience="service",
        )
        if (
            access.resource_id != uuid.UUID(asset.source_resource_id)
            or access.resource_version != int(source.get("resource_version") or 0)
        ):
            raise DamContractError(
                "SOURCE_VERSION_CONFLICT",
                "Short-lived access does not match the referenced media version",
                409,
            )
        expires_at = access.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise DamContractError(
                "SOURCE_ACCESS_EXPIRED",
                "Short-lived source access is already expired",
                502,
            )
        return access

    async def apply_dam_media_lifecycle(
        self,
        *,
        local_workspace_id: uuid.UUID,
        media_id: uuid.UUID,
        resource_version: int,
        data: dict,
    ) -> tuple[Asset | None, str]:
        asset = await self._find_dam_asset(local_workspace_id, media_id)
        if asset is None:
            return None, "stale"
        source = _asset_source(asset)
        current_version = int(source.get("resource_version") or 0)
        if resource_version <= current_version:
            return asset, "stale"
        current_availability = str(source.get("availability") or "unavailable")
        next_availability = str(data.get("availability") or current_availability)
        if current_availability == "deleted" and next_availability != "deleted":
            raise DamContractError(
                "SOURCE_TERMINAL_CONFLICT",
                "Deleted media cannot become available again",
                409,
            )
        source.update(
            {
                "resource_version": resource_version,
                "availability": next_availability,
                "source_deleted": next_availability == "deleted",
                "updated_at": data.get("occurred_at"),
            }
        )
        metadata = dict(asset.metadata_json or {})
        metadata["source"] = source
        asset.metadata_json = metadata
        await self.session.flush()
        return asset, "applied"

    async def _find_dam_asset(
        self,
        local_workspace_id: uuid.UUID,
        media_id: uuid.UUID,
    ) -> Asset | None:
        return (
            await self.session.execute(
                select(Asset).options(noload(Asset.slices)).where(
                    Asset.scope_type == "workspace",
                    Asset.scope_id == local_workspace_id,
                    Asset.source_domain == "dam",
                    Asset.source_resource_id == str(media_id),
                )
            )
        ).scalar_one_or_none()

    async def _refresh_dam_asset_source(self, asset: Asset, projection: dict) -> None:
        source = _asset_source(asset)
        incoming = _dam_media_source_projection(projection)
        current_version = int(source.get("resource_version") or 0)
        incoming_version = int(incoming["resource_version"])
        if incoming_version < current_version:
            return
        if incoming_version == current_version and source:
            if (
                source.get("checksum") != incoming.get("checksum")
                or source.get("etag") != incoming.get("etag")
            ):
                raise DamContractError(
                    "SOURCE_VERSION_CONFLICT",
                    "Media version was reused with different evidence",
                    409,
                )
            return
        if source.get("availability") == "deleted" and incoming.get("availability") != "deleted":
            raise DamContractError(
                "SOURCE_TERMINAL_CONFLICT",
                "Deleted media cannot become available again",
                409,
            )
        metadata = dict(asset.metadata_json or {})
        metadata["source"] = incoming
        asset.metadata_json = metadata
        await self.session.flush()

    async def create_copy(self, data: AssetCopyCreate) -> Asset:
        """Create a copy (text) asset — no file, parse_status immediately done."""
        tags_json = data.tags if data.tags else None
        return await self.repo.create(
            scope_type=data.scope_type.value,
            scope_id=data.scope_id,
            asset_type="copy",
            file_name=data.title,
            title=data.title,
            content_text=data.content_text,
            tags_json=tags_json,
            language=data.language,
            parse_status="done",
        )

    async def get(self, asset_id: uuid.UUID) -> Asset:
        asset = await self.repo.get_by_id(asset_id)
        if not asset:
            raise NotFoundError("Asset", str(asset_id))
        return asset

    async def list(
        self,
        scope_type: str | None = None,
        scope_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Asset], int]:
        offset = (page - 1) * page_size
        return await self.repo.list(
            scope_type=scope_type, scope_id=scope_id, offset=offset, limit=page_size
        )

    async def search(
        self,
        q: str | None = None,
        asset_type: str | None = None,
        tags: builtins.list[str] | None = None,
        status: str | None = None,
        scope_type: str | None = None,
        scope_id: uuid.UUID | None = None,
        content_form: builtins.list[str] | None = None,
        campaign_type: builtins.list[str] | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[builtins.list[Asset], int]:
        offset = (page - 1) * page_size
        return await self.repo.search(
            q=q,
            asset_type=asset_type,
            tags=tags,
            status=status,
            scope_type=scope_type,
            scope_id=scope_id,
            content_form=content_form,
            campaign_type=campaign_type,
            offset=offset,
            limit=page_size,
        )

    async def get_highlights(
        self,
        scope_type: str | None = None,
        scope_id: uuid.UUID | None = None,
        min_hook_score: float = 0.0,
        min_proof_score: float = 0.0,
        min_reuse_score: float = 0.0,
        slice_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[builtins.list[AssetSlice], int]:
        offset = (page - 1) * page_size
        return await self.repo.get_highlights(
            scope_type=scope_type,
            scope_id=scope_id,
            min_hook_score=min_hook_score,
            min_proof_score=min_proof_score,
            min_reuse_score=min_reuse_score,
            slice_type=slice_type,
            offset=offset,
            limit=page_size,
        )

    async def get_tag_analytics(
        self,
        scope_type: str | None = None,
        scope_id: uuid.UUID | None = None,
        asset_type: str | None = None,
        category: str | None = None,
    ) -> builtins.list[dict]:
        return await self.repo.get_tag_analytics(
            scope_type=scope_type,
            scope_id=scope_id,
            asset_type=asset_type,
            category=category,
        )

    async def get_processing_jobs(self, asset_id: uuid.UUID):
        await self.get(asset_id)
        return await self.job_repo.list_by_asset(asset_id)

    async def create_processing_job(self, asset_id: uuid.UUID):
        await self.get(asset_id)
        return await self.job_repo.create(asset_id=asset_id, job_type="parse", status="pending")

    async def get_slices(self, asset_id: uuid.UUID) -> builtins.list[AssetSlice]:
        await self.get(asset_id)
        return await self.slice_repo.list_by_asset(asset_id)

    async def update_asset(
        self,
        asset_id: uuid.UUID,
        title: str | None = None,
        tags_json: dict | builtins.list | None = None,
    ) -> Asset:
        asset = await self.get(asset_id)
        kwargs: dict = {}
        if title is not None:
            kwargs["title"] = title
        if tags_json is not None:
            kwargs["tags_json"] = tags_json
        if kwargs:
            await self.repo.update(asset, **kwargs)
        await self.session.commit()
        await self.session.refresh(asset)
        return asset

    async def prepare_parse(self, asset_id: uuid.UUID) -> Asset:
        """Make a reparse observable before its durable task is queued."""
        asset = await self.get(asset_id)
        await self.repo.update(
            asset,
            parse_status="pending",
            tags_json={},
            confidence=None,
            hook_score=None,
            reuse_score=None,
        )
        return asset

    async def delete_asset(self, asset_id: uuid.UUID) -> None:
        asset = await self.get(asset_id)
        # Delete stored files
        for uri in [asset.storage_uri, asset.preview_uri]:
            if uri:
                try:
                    await self.storage.delete_file(uri)
                except Exception as e:
                    logger.warning("Failed to delete file %s: %s", uri, e)
        # TaskRun uses a polymorphic entity pointer without a database FK.
        # Remove only parse work owned by this exact Asset before deleting the
        # fact so public DELETE cannot leave queued or terminal orphan tasks.
        await self.session.execute(
            delete(TaskRun).where(
                TaskRun.task_type == "asset.parse",
                TaskRun.entity_type == "asset",
                TaskRun.entity_id == asset_id,
            )
        )
        await self.session.delete(asset)
        await self.session.flush()
        await self.session.commit()

    async def run_parse(
        self,
        asset_id: uuid.UUID,
        extractor: MetadataExtractor,
        parser: AssetParser,
        *,
        local_user_id: uuid.UUID | None = None,
    ) -> Asset:
        """Execute metadata extraction + slice generation for an asset."""
        asset = await self.get(asset_id)
        processing_job = await self.job_repo.latest_by_asset(asset_id)
        if processing_job is None:
            processing_job = await self.create_processing_job(asset_id)

        # Mark as processing
        await self.repo.update(asset, parse_status="processing")
        processing_job.status = "processing"
        processing_job.started_at = _asset_job_timestamp()
        processing_job.finished_at = None
        processing_job.error_msg = None
        await self.session.commit()

        # Hoisted so the except block can clean up an orphaned new
        # preview file when a later step (parser.parse, slice writes)
        # forces a rollback. Without this, the DB reverts to the old
        # preview_uri but the newly-written file sits on disk forever.
        new_preview_uri: str | None = None
        # DAM references keep no local bytes: their source is fetched into a
        # transient directory for this run only and removed in ``finally``.
        dam_source_dir: TemporaryDirectory | None = None

        try:
            if asset.source_domain == "dam":
                if local_user_id is None:
                    raise ConflictError(
                        "Referencing actor is required to read the DAM source"
                    )
                dam_source_dir = TemporaryDirectory(prefix="dam_source_")
                access = await self.get_dam_media_access(
                    asset, local_user_id=local_user_id, representation="original"
                )
                file_path = str(
                    Path(dam_source_dir.name)
                    / f"{asset.id}{Path(asset.file_name or '').suffix or '.bin'}"
                )
                await _stream_source_to_file(access.url, Path(file_path))
            else:
                file_path = self.storage.get_absolute_path(asset.storage_uri)
            mime = asset.mime_type or ""

            # Step 1: extract metadata. For a DAM reference the source
            # provenance block is the asset's identity/version/availability
            # fact (short-lived access and lifecycle reconciliation read it),
            # so it is preserved rather than replaced by the extracted fields.
            dam_source = _asset_source(asset) if asset.source_domain == "dam" else None
            metadata = await extractor.extract(file_path, mime)
            if dam_source is not None:
                metadata = {**(metadata or {}), "source": dam_source}
            await self.repo.update(asset, metadata_json=metadata)

            # Step 2: generate thumbnail.
            #
            # Convention shared by all visual asset types:
            #   - Fit within 512×512 box (shrink-only, never upscale)
            #   - JPEG quality 85 (sweet spot; <70 looks degraded, >90
            #     wastes bytes for marginal gain)
            #   - Stored under ``preview_uri``, served via
            #     /api/v1/assets/{id}/thumbnail
            #
            # Not extracted to a ThumbnailGenerator base class because we
            # have only two visual types (image, video) and they use
            # very different libraries (PIL vs ffmpeg). If a third type
            # ever genuinely needs a thumbnail (PDF first page, audio
            # waveform, 3D model render), revisit. Audio uses a generic
            # icon today, no thumbnail needed.
            #
            # Old-preview cleanup: when a re-parse runs (e.g. user
            # triggers a refresh, or the parse pipeline restarts after
            # a crash), the new thumbnail saves with a fresh UUID and
            # the old file is orphaned. We capture the previous URI
            # here but DEFER the actual deletion until after the final
            # ``session.commit()`` succeeds — otherwise a later step
            # (parser.parse, slice writes) could throw, the outer
            # except would rollback the DB to the old preview_uri,
            # and we'd be pointing at a file we already deleted.
            old_preview_uri = asset.preview_uri
            pending_old_preview_to_delete: str | None = None
            # DAM references must not copy the source bytes into Content
            # storage, so a derived preview is never persisted for them.
            if asset.source_domain != "dam" and mime.startswith("video/"):
                new_preview_uri = await self._generate_video_thumbnail(asset, file_path)
            elif asset.source_domain != "dam" and mime.startswith("image/"):
                new_preview_uri = await self._generate_image_thumbnail(asset, file_path)
            if new_preview_uri:
                await self.repo.update(asset, preview_uri=new_preview_uri)
                if old_preview_uri and old_preview_uri != new_preview_uri:
                    pending_old_preview_to_delete = old_preview_uri

            # Step 3: generate slices
            slices_data = await parser.parse(str(asset.id), file_path, mime)
            for s in slices_data:
                await self.slice_repo.create(**s)

            # Step 4: AI auto-tagging. Keep the status as "processing"
            # while waiting for the per-process AI slot; only the asset
            # actively calling the vision model should show "tagging".
            async with _auto_tag_semaphore():
                # Clear stale AI output before the provider boundary. Provider
                # failure must escape to the outer lifecycle handler so both
                # Asset and TaskRun become failed instead of "done" with
                # previous or empty tags.
                await self.repo.update(
                    asset,
                    parse_status="tagging",
                    tags_json={},
                    confidence=None,
                    hook_score=None,
                    reuse_score=None,
                )
                await self.session.commit()
                await asyncio.wait_for(
                    self._auto_tag(
                        asset,
                        metadata,
                        image_path=file_path if asset.source_domain == "dam" else None,
                    ),
                    timeout=AUTO_TAG_TIMEOUT_SECONDS,
                )

            # Mark done
            await self.repo.update(asset, parse_status="done")
            processing_job.status = "done"
            processing_job.finished_at = _asset_job_timestamp()
            await self.session.commit()

            # Now that the new preview_uri is durably committed, it's
            # safe to delete the orphaned old file. If we deleted it
            # earlier, a parser.parse / slice-write failure would
            # rollback the DB to the OLD uri while the file was
            # already gone — a guaranteed broken-thumbnail state.
            # A failure here is non-fatal: the orphan wastes a few
            # KB until the next reprocess (or a janitor sweep).
            if pending_old_preview_to_delete:
                try:
                    await self.storage.delete_file(pending_old_preview_to_delete)
                except Exception as e:
                    logger.warning(
                        "Failed to delete old preview %s after parse for asset %s: %s",
                        pending_old_preview_to_delete, asset.id, e,
                    )

            logger.info("Parse completed for asset %s: %d slices", asset_id, len(slices_data))
            return asset

        except Exception as e:
            logger.error("Parse failed for asset %s: %s", asset_id, e)
            await self.session.rollback()
            # If we successfully wrote a new preview file but a later
            # step (parser.parse, slice insert) crashed, the rollback
            # above restored the DB's preview_uri to its prior value
            # (old uri or null) — the newly-written file is now
            # orphaned. Best-effort delete so retries don't accumulate
            # garbage thumbnails. Symmetric to the old-preview
            # deletion in the success path.
            if new_preview_uri:
                try:
                    await self.storage.delete_file(new_preview_uri)
                except Exception as cleanup_err:
                    logger.warning(
                        "Failed to clean up orphaned new preview %s "
                        "after parse error for asset %s: %s",
                        new_preview_uri, asset_id, cleanup_err,
                    )
            # Re-fetch after rollback
            asset = await self.repo.get_by_id(asset_id)
            if asset:
                await self.repo.update(asset, parse_status="failed")
            processing_job = await self.job_repo.latest_by_asset(asset_id)
            if processing_job:
                processing_job.status = "failed"
                processing_job.finished_at = _asset_job_timestamp()
                processing_job.error_msg = str(e)[:2000]
                await self.session.commit()
            raise
        finally:
            if dam_source_dir is not None:
                dam_source_dir.cleanup()

    async def _auto_tag(
        self,
        asset: Asset,
        metadata: dict,
        *,
        image_path: str | None = None,
    ) -> None:
        """Use AI (vision LLM preferred) to generate structured tags from asset."""
        from app.adapters.ai import get_ai_adapter, StubAIAdapter

        ai = await get_ai_adapter(self.session, scene_key="asset_tagging", model_type="vision_llm")
        if isinstance(ai, StubAIAdapter):
            raise RuntimeError("asset_tagging vision provider is not configured")

        # 1. Load Offer context
        offer_context = None
        language = asset.language or "zh-CN"
        if asset.scope_type == "offer":
            from app.infrastructure.offer_repo import OfferRepository
            from app.infrastructure.knowledge_repo import KnowledgeItemRepository

            offer_repo = OfferRepository(self.session)
            offer = await offer_repo.get_by_id(asset.scope_id)
            if offer:
                language = offer.locale or language
                knowledge_repo = KnowledgeItemRepository(self.session)
                knowledge_items, _ = await knowledge_repo.list(
                    scope_type="offer",
                    scope_id=asset.scope_id,
                    knowledge_type=[
                        "selling_point",
                        "scenario",
                        "audience",
                        "pain_point",
                        "objection",
                        "proof",
                    ],
                    offset=0,
                    limit=30,
                )
                offer_context = {
                    "name": offer.name,
                    "positioning": offer.positioning,
                    "core_selling_points": offer.core_selling_points_json or [],
                    "target_scenarios": offer.target_scenarios_json or [],
                    "target_audience": offer.target_audience_json or [],
                    "knowledge_items": [
                        {
                            "knowledge_type": item.knowledge_type,
                            "title": item.title,
                            "content_raw": item.content_raw or "",
                        }
                        for item in knowledge_items
                    ],
                }

        # 2. Collect existing tags by category for consistency. Keep visual
        # subject tags out of the sample: they are facts about the current
        # image, and reusing old subject tags can hallucinate people/objects.
        existing_assets, _ = await self.repo.list(
            scope_type=asset.scope_type, scope_id=asset.scope_id, offset=0, limit=5
        )
        reusable_categories = (
            "usage", "selling_point", "scenario", "channel_fit",
            "content_form", "campaign_type",
        )
        existing_tags_by_category: dict[str, builtins.list[str]] = {
            cat: [] for cat in reusable_categories
        }
        for ea in existing_assets:
            if ea.tags_json and isinstance(ea.tags_json, dict):
                for cat in reusable_categories:
                    tags_list = ea.tags_json.get(cat)
                    if not isinstance(tags_list, list):
                        continue
                    for tag in tags_list:
                        if isinstance(tag, str) and tag not in existing_tags_by_category[cat]:
                            existing_tags_by_category[cat].append(tag)

        # 3. Build image path. For IMAGES, always feed the vision LLM
        # the original — packaging fine print, multi-subject photos,
        # poster captions, sale-tag text all degrade through the
        # 512×512 grid thumbnail and tag quality drops with them.
        # Pre-thumbnail-feature this happened naturally because images
        # had no preview_uri; once the thumbnail generator landed, the
        # AI pipeline silently switched to the smaller image. Forcing
        # storage_uri for image assets restores prior tagging quality.
        # Videos still use preview_uri because they have no other still
        # frame the model can analyze without expensive sampling.
        if image_path is None:
            if asset.asset_type == "image" and asset.storage_uri:
                image_path = self.storage.get_absolute_path(asset.storage_uri)
            elif asset.preview_uri:
                image_path = self.storage.get_absolute_path(asset.preview_uri)

        # 4. Call AI
        tag_input = {
            "file_name": asset.file_name,
            "asset_type": asset.asset_type,
            "mime_type": asset.mime_type,
            "existing_tags_sample": {
                cat: tags[:10]
                for cat, tags in existing_tags_by_category.items()
                if tags
            },
            **(metadata or {}),
        }
        result = await ai.extract_asset_tags(
            tag_input, image_path=image_path,
            offer_context=offer_context, language=language,
        )

        # 5. Store structured tags + scores
        # Wave 4: style/emotion dropped (0 consumers, generic noise);
        # content_form + campaign_type added as closed-vocabulary enums loaded
        # from app/apps/{content_forms,campaign_types}/*.md.
        tag_categories = ("subject", "usage", "selling_point", "scenario",
                          "channel_fit", "content_form", "campaign_type")
        tags_dict = {k: v for k, v in result.items()
                     if k in tag_categories and isinstance(v, list)}

        # Filter closed-vocabulary fields to valid ids only — AI occasionally
        # paraphrases or invents ids even when instructed not to.
        from app.application.campaign_types import list_campaign_types
        from app.application.content_forms import list_content_forms
        valid_content_form_ids = {cf.id for cf in list_content_forms()}
        valid_campaign_type_ids = {ct.id for ct in list_campaign_types()}
        if "content_form" in tags_dict:
            tags_dict["content_form"] = [
                x for x in tags_dict["content_form"] if x in valid_content_form_ids
            ]
        if "campaign_type" in tags_dict:
            tags_dict["campaign_type"] = [
                x for x in tags_dict["campaign_type"] if x in valid_campaign_type_ids
            ]

        confidence = result.get("confidence", 0.0)
        hook_score = result.get("hook_score")
        reuse_score = result.get("reuse_score")

        update_kwargs: dict = {"tags_json": tags_dict, "confidence": confidence}
        if hook_score is not None:
            update_kwargs["hook_score"] = float(hook_score)
        if reuse_score is not None:
            update_kwargs["reuse_score"] = float(reuse_score)

        await self.repo.update(asset, **update_kwargs)
        await self.session.commit()
        tag_count = sum(len(v) for v in tags_dict.values())
        logger.info("Auto-tagged asset %s with %d structured tags (confidence=%.2f)", asset.id, tag_count, confidence)

    async def _generate_video_thumbnail(self, asset: Asset, file_path: str) -> str | None:
        """Use ffmpeg to extract frame at 1s and store as thumbnail.

        Scales the frame to fit within a 512×512 box without upscaling
        small inputs. Pre-fix this method emitted full-resolution
        frames, wasting bandwidth in the offer grid (~96-280px display)
        and the broll picker (96px). Convention matches the image
        thumbnail (PIL ``thumbnail((512, 512))``): both shrink-only,
        both bounded by a 512×512 box, both JPEG ~85.
        """
        import tempfile
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                tmp_path = tmp.name

            cmd = [
                "ffmpeg", "-y",
                "-i", file_path,
                "-ss", "00:00:01",
                "-frames:v", "1",
                # Fit within a 512×512 box, preserve aspect, never
                # upscale. The ``min(iw,512):min(ih,512)`` target makes
                # this shrink-only — without ``min`` ffmpeg's
                # ``decrease`` mode still scales up to the requested
                # dimensions when the input is smaller (verified: a
                # 200×200 input became 512×512). ``decrease`` then
                # adjusts the output to keep aspect within that target.
                "-vf", "scale='min(iw,512)':'min(ih,512)':force_original_aspect_ratio=decrease",
                "-q:v", "3",  # roughly JPEG quality ~85 in libjpeg's q-table
                tmp_path,
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.communicate()

            if proc.returncode == 0 and os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
                with open(tmp_path, "rb") as f:
                    thumb_bytes = f.read()
                uri = await self.storage.save_file(
                    thumb_bytes, f"{asset.id}_thumb.jpg", sub_path=str(asset.scope_id)
                )
                logger.info("Thumbnail generated for asset %s", asset.id)
                return uri

        except FileNotFoundError:
            logger.warning("ffmpeg not found, skipping thumbnail for asset %s", asset.id)
        except Exception as e:
            logger.warning("Thumbnail generation failed for asset %s: %s", asset.id, e)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

        return None

    async def _generate_image_thumbnail(self, asset: Asset, file_path: str) -> str | None:
        """Use Pillow to produce a short-edge 512px JPEG thumbnail.

        Image grids in offer.html, the B-roll picker, and the matched-
        asset card all need a small thumbnail; pre-fix they pulled the
        original file (sometimes 4MB+ for a 96px display). The original
        image is preserved on disk and remains the source for AI
        first_frame submission — only display paths shift to the
        compact thumbnail via ``preview_uri`` / ``/thumbnail`` endpoint.
        """
        import tempfile
        tmp_path = None
        try:
            from PIL import Image, ImageOps
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                tmp_path = tmp.name

            with Image.open(file_path) as im:
                # ``ImageOps.exif_transpose`` honours camera orientation
                # so a portrait phone shot doesn't render rotated; many
                # PNG / WebP exports skip this and look wrong.
                im = ImageOps.exif_transpose(im)
                # ``thumbnail`` shrinks in-place preserving aspect, never
                # upscales — exactly what we want for a "short-edge cap".
                im.thumbnail((512, 512), Image.LANCZOS)
                # JPEG can't carry alpha; flatten transparent PNGs to
                # white. Animated GIFs only use the first frame.
                if im.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    if im.mode == "P":
                        im = im.convert("RGBA")
                    bg.paste(im, mask=im.split()[-1] if im.mode in ("RGBA", "LA") else None)
                    im = bg
                elif im.mode != "RGB":
                    im = im.convert("RGB")
                im.save(tmp_path, "JPEG", quality=85, optimize=True)

            with open(tmp_path, "rb") as f:
                thumb_bytes = f.read()
            uri = await self.storage.save_file(
                thumb_bytes, f"{asset.id}_thumb.jpg", sub_path=str(asset.scope_id)
            )
            logger.info(
                "Image thumbnail generated for asset %s (%d bytes)",
                asset.id, len(thumb_bytes),
            )
            return uri

        except ImportError:
            logger.warning("Pillow not available, skipping image thumbnail for asset %s", asset.id)
        except Exception as e:
            logger.warning("Image thumbnail generation failed for asset %s: %s", asset.id, e)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

        return None


async def execute_dam_media_reconcile_task(session: AsyncSession, task: TaskRun) -> None:
    params = DamMediaReconcileTaskParams.model_validate_json(
        json.dumps(task.params or {}),
        strict=True,
    )
    require_real_mode_configuration()
    binding = await dam_binding_resolver.resolve(
        session,
        local_user_id=params.local_user_id,
        local_workspace_id=params.local_workspace_id,
        observed_dam_actor_id=params.observed_dam_actor_id,
        observed_dam_workspace_id=params.observed_dam_workspace_id,
    )
    client = get_dam_contract_client()
    service = AssetService(session, storage=None)
    page_number = 1
    reconciled = 0
    while True:
        page = await client.list_media(
            binding=binding,
            query={"page": page_number, "page_size": params.page_size},
        )
        for candidate in page.data:
            existing = await service._find_dam_asset(params.local_workspace_id, candidate.id)
            if existing is None:
                continue
            current = await client.get_media(binding=binding, media_id=candidate.id)
            await service._refresh_dam_asset_source(
                existing,
                current.model_dump(mode="json"),
            )
        reconciled += len(page.data)
        if not page.data or reconciled >= page.total:
            break
        page_number += 1
    await session.flush()
