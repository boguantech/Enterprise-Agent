import uuid
from sqlalchemy import String, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from models.base import UUIDBase


class User(UUIDBase):
    """
    Content-owned identity projection in the DAM schema.
    """
    __tablename__ = "users"
    __table_args__ = {"schema": "dam"}

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    # Content owns credentials.  DAM stores only the projected identity and
    # capability status; the historical password column is removed by
    # migration 008. DAM has no local authentication router.
    is_super_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    # active / pending / disabled
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    memberships: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="user", lazy="select"
    )


class Workspace(UUIDBase):
    """全局共享 Workspace 表。"""
    __tablename__ = "workspaces"
    __table_args__ = {"schema": "dam"}

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # 是否已开通 Content 域
    content_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    # active / disabled
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    members: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="workspace", lazy="select"
    )


class WorkspaceMember(UUIDBase):
    """
    全局共享成员角色表。
    dam_role: dam_admin / dam_operator / dam_editor / dam_copywriter / dam_downloader / dam_pending
    content_role: content_admin / none
    """
    __tablename__ = "workspace_members"
    __table_args__ = (
        UniqueConstraint("user_id", "workspace_id", name="uq_workspace_member"),
        {"schema": "dam"},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.users.id", ondelete="CASCADE"), nullable=False
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dam.workspaces.id", ondelete="CASCADE"), nullable=False
    )
    dam_role: Mapped[str] = mapped_column(String(30), default="dam_pending", nullable=False)
    content_role: Mapped[str] = mapped_column(String(30), default="none", nullable=False)

    user: Mapped["User"] = relationship(back_populates="memberships")
    workspace: Mapped["Workspace"] = relationship(back_populates="members")
