"""Generic key-value system settings — stores Oransim config and other
app-level settings that don't warrant a dedicated table.

``key`` is unique; ``value`` is arbitrary JSON (dict, list, scalar).
"""

from __future__ import annotations

from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class SystemSetting(BaseModel):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    value: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        UniqueConstraint("key", name="uq_system_settings_key"),
    )
