"""
DAM 权限检查依赖。
旧: users/permissions.py IsEditor / IsOperatorOrAdmin / IsDownloaderOrAbove
新: FastAPI Depends，基于 workspace_id + dam_role 做权限判断。

角色层级（低到高）:
  dam_pending < dam_downloader < dam_copywriter < dam_editor < dam_operator < dam_admin

旧角色映射:
  admin    → dam_admin
  operator → dam_operator
  editor   → dam_editor
  copywriter → dam_copywriter
  downloader → dam_downloader
  pending  → dam_pending
"""
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.auth import get_current_user_or_service
from models.user import User, WorkspaceMember

# 角色顺序（index 越高权限越大）
_ROLE_RANK = {
    "dam_pending": 0,
    "dam_downloader": 1,
    "dam_copywriter": 2,
    "dam_editor": 3,
    "dam_operator": 4,
    "dam_admin": 5,
}


def _rank(role: str) -> int:
    return _ROLE_RANK.get(role, -1)


async def _get_member(
    workspace_id: uuid.UUID,
    user: User,
    db: AsyncSession,
) -> WorkspaceMember | None:
    """获取当前用户在 workspace 内的成员记录。super_admin 返回 None（不需要成员记录）。"""
    if user.is_super_admin:
        return None
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    return result.scalar_one_or_none()


def _check_role(member: WorkspaceMember | None, is_super_admin: bool, min_role: str) -> str:
    """
    验证用户是否满足最低角色要求，返回实际 dam_role。
    super_admin 视为 dam_admin 处理。
    """
    if is_super_admin:
        return "dam_admin"
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this workspace",
        )
    role = member.dam_role
    if role == "dam_pending":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Role not assigned yet. Contact workspace admin.",
        )
    if _rank(role) < _rank(min_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient role. Required: {min_role}, actual: {role}",
        )
    return role


# ── 具体权限依赖工厂 ──────────────────────────────────────────────────────────

def require_signed_actor_role(min_role: str):
    """
    工厂函数，生成要求最低 dam_role 的依赖。

    用法:
        @router.post(...)
        async def my_view(
            workspace_id: uuid.UUID,
            _: str = Depends(require_signed_actor_role("dam_editor")),
        ): ...
    """
    async def _dep(
        workspace_id: uuid.UUID,
        request: Request,
        current_user: Annotated[User, Depends(get_current_user_or_service)],
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> str:
        member = await _get_member(workspace_id, current_user, db)
        role = _check_role(member, current_user.is_super_admin, min_role)
        request.state.actor_id = current_user.id
        request.state.actor_role = role
        request.state.actor_workspace_id = workspace_id
        return role

    return _dep


# ── 常用权限依赖（旧角色类对应） ──────────────────────────────────────────────

# 旧 IsDownloaderOrAbove（dam_downloader 及以上）
RequireViewer = Depends(require_signed_actor_role("dam_downloader"))

# 旧 IsEditor（dam_editor 及以上）
RequireEditor = Depends(require_signed_actor_role("dam_editor"))

# 旧 IsOperatorOrAdmin（dam_operator 及以上）
RequireOperator = Depends(require_signed_actor_role("dam_operator"))

# dam_admin only
RequireAdmin = Depends(require_signed_actor_role("dam_admin"))


def get_dam_role(
    member: WorkspaceMember | None,
    is_super_admin: bool,
) -> str:
    """从已查询的 member 对象获取 dam_role（用于 service 层权限判断）。"""
    if member is None:
        return "dam_pending"
    return member.dam_role


def is_owner_or_admin(
    resource_owner_id: uuid.UUID,
    current_user_id: uuid.UUID,
    dam_role: str,
) -> bool:
    """兼容旧调用方：资源是否可由当前用户删除/修改（owner 或 admin）。"""
    return current_user_id == resource_owner_id or _rank(dam_role) >= _rank("dam_admin")


def is_owner_or_operator_or_admin(
    resource_owner_id: uuid.UUID,
    current_user_id: uuid.UUID,
    dam_role: str,
) -> bool:
    """资源是否可由当前用户删除/修改（owner 或 operator/admin）。"""
    return current_user_id == resource_owner_id or _rank(dam_role) >= _rank("dam_operator")


def can_review(dam_role: str) -> bool:
    """是否有审核权限（operator 及以上）。"""
    return _rank(dam_role) >= _rank("dam_operator")

