from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.provider_catalog import CAPABILITY_BUSINESS_META
from app.application.provider_access_service import assert_provider_authorized
from app.models.capability_preset import CapabilityPreset
from app.models.media_provider_config import MediaProviderConfig
from app.models.usage_event import UsageEvent
from app.schemas.capability import CapabilityStatusResponse, PublicCapabilityItem


async def get_default_preset(db: AsyncSession, capability: str) -> CapabilityPreset | None:
    row = (
        await db.execute(
            select(CapabilityPreset).where(
                CapabilityPreset.capability == capability,
                CapabilityPreset.is_default.is_(True),
                CapabilityPreset.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if row:
        return row
    return (
        await db.execute(
            select(CapabilityPreset).where(
                CapabilityPreset.capability == capability,
                CapabilityPreset.is_active.is_(True),
            ).order_by(CapabilityPreset.created_at.asc())
        )
    ).scalars().first()


async def resolve_capability_provider(
    db: AsyncSession,
    capability: str,
) -> tuple[CapabilityPreset | None, MediaProviderConfig | None]:
    preset = await get_default_preset(db, capability)
    if not preset or not preset.provider_config_id:
        return preset, None
    provider = await db.get(MediaProviderConfig, preset.provider_config_id)
    return preset, provider


async def build_public_capability_status(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID | None,
) -> CapabilityStatusResponse:
    items: list[PublicCapabilityItem] = []
    for capability, meta in CAPABILITY_BUSINESS_META.items():
        preset, provider = await resolve_capability_provider(db, capability)
        available = False
        if preset and provider and provider.is_active:
            try:
                await assert_provider_authorized(
                    db,
                    provider_kind="media",
                    provider_config_id=provider.id,
                    workspace_id=workspace_id,
                    capability=capability,
                )
            except Exception:
                available = False
            else:
                available = True
        items.append(
            PublicCapabilityItem(
                capability=capability,
                label=meta["label"],
                icon=meta["icon"],
                description=meta["description"],
                enabled=available,
            )
        )
    return CapabilityStatusResponse(capabilities=items)


async def migrate_media_defaults_to_presets(db: AsyncSession) -> None:
    from app.models.media_capability_default import MediaCapabilityDefault

    existing = (
        await db.execute(select(CapabilityPreset.id).limit(1))
    ).scalar_one_or_none()
    if existing:
        return
    rows = (await db.execute(select(MediaCapabilityDefault))).scalars().all()
    for row in rows:
        db.add(
            CapabilityPreset(
                capability=row.capability,
                preset_name=f"default-{row.capability}",
                provider_config_id=row.provider_config_id,
                model_code=row.model_code,
                voice_id=row.voice_id,
                is_default=True,
            )
        )
    await db.flush()
