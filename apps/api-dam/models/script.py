"""
拍摄脚本模型。
存储脚本文本内容和可选的 OSS 附件（Word/PDF 文档）。
"""
import uuid
from sqlalchemy import String, BigInteger, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from models.base import UUIDBase


class Script(UUIDBase):
    """
    拍摄脚本表。
    一个脚本可以有文本内容（content），也可以上传附件（storage_key）。
    """
    __tablename__ = "scripts"
    __table_args__ = {"schema": "dam"}

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 脚本文本内容

    # OSS 附件（可选）
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    # 状态: pending_review(待审核) / approved(已通过) / rejected(已驳回) / archived(已归档)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending_review", index=True)

    # 数据来源：为未来 Content / DAM 双来源共存预留
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="dam_local")

    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.users.id"), nullable=False, index=True
    )
