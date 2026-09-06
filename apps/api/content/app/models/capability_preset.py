from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class CapabilityPreset(BaseModel):
    __tablename__ = "capability_presets"

    capability: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    preset_name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("media_provider_configs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    quota_policy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("account_quota_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    model_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    voice_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
