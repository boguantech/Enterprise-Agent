from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class LLMConfig(BaseModel):
    __tablename__ = "llm_configs"

    label: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    api_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Global-admin governance gate. A credential is usable by prediction only
    # when both is_active and is_approved are true.
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    secret_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    secret_redacted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
