import uuid

from sqlalchemy import Boolean, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class KOLProfile(BaseModel):
    __tablename__ = "kol_profiles"
    __table_args__ = (
        UniqueConstraint("platform", "handle", name="uq_kol_profiles_platform_handle"),
    )

    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    handle: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    niche: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    follower_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engagement_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="zh-CN")
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)
    price_tier: Mapped[str | None] = mapped_column(String(32), nullable=True)
    content_style_tags: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    profile_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
