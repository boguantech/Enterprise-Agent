import uuid
from datetime import datetime

from sqlalchemy import DateTime, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from models.base import UUIDBase


class RequestReceipt(UUIDBase):
    """Inbound nonce/idempotency receipt shared by contract commands."""

    __tablename__ = "request_receipts"
    __table_args__ = (
        UniqueConstraint("service_id", "nonce", name="uq_request_receipt_service_nonce"),
        UniqueConstraint("service_id", "idempotency_key", name="uq_request_receipt_service_idempotency"),
        {"schema": "dam"},
    )

    service_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    key_id: Mapped[str] = mapped_column(String(120), nullable=False)
    nonce: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    body_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int | None] = mapped_column(nullable=True)
    safe_response_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
