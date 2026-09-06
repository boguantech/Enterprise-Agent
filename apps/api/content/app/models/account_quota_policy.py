from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class AccountQuotaPolicy(BaseModel):
    __tablename__ = "account_quota_policies"

    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    daily_image_requests: Mapped[int | None] = mapped_column(Integer, nullable=True)
    daily_video_requests: Mapped[int | None] = mapped_column(Integer, nullable=True)
    daily_tts_characters: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_concurrent_jobs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
