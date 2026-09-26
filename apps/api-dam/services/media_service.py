"""
素材管理 service。
媒体相关的复杂查询和业务规则，从 router 层抽出。
"""
import uuid
import hashlib
from datetime import datetime
from sqlalchemy import select, and_, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from models.media_file import MediaFile, MediaTag, TagOption, TagDimension
from models.media_script_relation import MediaScriptRelation
from models.script import Script
from integrations.contract import body_hash
from integrations.content_gateway import ContentGatewayError


async def get_media_or_404(db: AsyncSession, media_id: uuid.UUID, workspace_id: uuid.UUID) -> MediaFile:
    result = await db.execute(
        select(MediaFile).where(
            MediaFile.id == media_id,
            MediaFile.workspace_id == workspace_id,
        )
    )
    media = result.scalar_one_or_none()
    if media is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Media file not found")
    return media


async def update_media_tags(
    db: AsyncSession,
    media: MediaFile,
    tag_option_ids: list[uuid.UUID],
    city: str,
) -> None:
    """
    更新素材结构化标签。
    旧: FileTagUpdateView.patch()

    处理步骤:
    1. 删除现有 manual 标签（保留 AI 标签）
    2. 写入新选的标签
    3. 处理城市标签（特殊维度）
    """
    # 删除现有 manual 来源标签
    existing = await db.execute(
        select(MediaTag).where(
            MediaTag.media_file_id == media.id,
            MediaTag.source == "manual",
        )
    )
    for tag in existing.scalars().all():
        await db.delete(tag)

    # 区分城市维度和普通标签
    region_dim = await db.execute(
        select(TagDimension).where(
            TagDimension.name == "地域维度",
            TagDimension.workspace_id == media.workspace_id,
        )
    )
    region_dim_obj = region_dim.scalar_one_or_none()

    for option_id in tag_option_ids:
        # 如果有地域维度，跳过地域维度选项（用 city 字段处理）
        if region_dim_obj:
            opt_result = await db.execute(
                select(TagOption).where(TagOption.id == option_id)
            )
            opt = opt_result.scalar_one_or_none()
            if opt and opt.dimension_id == region_dim_obj.id:
                continue

        tag = MediaTag(
            workspace_id=media.workspace_id,
            media_file_id=media.id,
            tag_option_id=option_id,
            source="manual",
            created_by=media.uploaded_by,
        )
        db.add(tag)

    # 处理城市标签
    if city:
        from services.upload_task_service import _get_or_create_city_option
        city_opt = await _get_or_create_city_option(db, media.workspace_id, city)
        if city_opt:
            tag = MediaTag(
                workspace_id=media.workspace_id,
                media_file_id=media.id,
                tag_option_id=city_opt.id,
                source="manual",
                created_by=media.uploaded_by,
            )
            db.add(tag)

    await db.flush()


async def update_media_scripts(
    db: AsyncSession,
    media: MediaFile,
    script_ids: list[uuid.UUID],
    *,
    actor_id: uuid.UUID | None = None,
    gateway=None,
) -> None:
    """
    更新素材关联脚本。
    旧: FileUpdateScriptsView.patch()
    新: 软引用存在 media_files 的 script_ids JSON 字段（第一版），
        或独立关联表（第二版）。
    Each source ID is validated against the Content C-03 projection before a
    relation is persisted. The relation table is the sole source of truth.
    """
    if gateway is None:
        from integrations.content_gateway import content_gateway
        gateway = content_gateway

    validated: list[MediaScriptRelation] = []
    for script_id in dict.fromkeys(script_ids):
        local_result = await db.execute(
            select(Script).where(
                Script.id == script_id,
                Script.workspace_id == media.workspace_id,
            )
        )
        local = local_result.scalar_one_or_none() if hasattr(local_result, "scalar_one_or_none") else None
        if local is not None:
            if local.status != "approved":
                raise ValueError("script_not_confirmed")
            source_domain = "dam"
            snapshot_hash = body_hash({"title": local.title, "content": local.content})
            updated_at = local.updated_at
        else:
            try:
                projection = await gateway.get_script_detail(media.workspace_id, script_id)
            except ContentGatewayError as exc:
                raise ValueError("script_contract_unavailable") from exc
            if not projection:
                raise ValueError("script_not_confirmed")
            projection_workspace_id = getattr(projection, "workspace_id", None)
            if projection_workspace_id is None and isinstance(projection, dict):
                projection_workspace_id = projection.get("workspace_id")
            if str(projection_workspace_id) != str(media.workspace_id):
                raise ValueError("script_workspace_mismatch")
            projection_status = getattr(projection, "approval_status", None)
            if projection_status is None and isinstance(projection, dict):
                projection_status = projection.get("approval_status")
            if projection_status != "confirmed":
                raise ValueError("script_not_confirmed")
            source_domain = "content"
            snapshot_hash = str(getattr(projection, "snapshot_hash", None) or (projection.get("snapshot_hash") if isinstance(projection, dict) else ""))
            updated_at_raw = getattr(projection, "updated_at", None) or (projection.get("updated_at") if isinstance(projection, dict) else None)
            if len(snapshot_hash) != 64 or not updated_at_raw:
                raise ValueError("script_contract_invalid")
            try:
                updated_at = datetime.fromisoformat(str(updated_at_raw).replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("script_contract_invalid") from exc
        validated.append(
            MediaScriptRelation(
                workspace_id=media.workspace_id,
                media_file_id=media.id,
                source_domain=source_domain,
                source_id=script_id,
                content_publishing_job_id=script_id if source_domain == "content" else None,
                observed_snapshot_hash=snapshot_hash,
                observed_updated_at=updated_at,
                created_by=actor_id,
            )
        )

    await db.execute(
        delete(MediaScriptRelation).where(MediaScriptRelation.media_file_id == media.id)
    )
    db.add_all(validated)
    await db.flush()


async def list_media_script_ids(db: AsyncSession, media_id: uuid.UUID) -> list[uuid.UUID]:
    result = await db.execute(
        select(MediaScriptRelation.source_id)
        .where(MediaScriptRelation.media_file_id == media_id)
        .order_by(MediaScriptRelation.created_at.asc())
    )
    return list(result.scalars().all())
