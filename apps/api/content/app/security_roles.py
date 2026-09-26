from __future__ import annotations

from typing import Literal


ContentRole = Literal["none", "super_admin", "workspace_admin", "content_user"]
CONTENT_ROLES: frozenset[str] = frozenset({"super_admin", "workspace_admin", "content_user"})
ADMIN_CONTENT_ROLES: frozenset[str] = frozenset({"super_admin", "workspace_admin"})


def content_access_enabled(user: object | None) -> bool:
    return bool(
        user
        and getattr(user, "is_active", False)
        and getattr(user, "content_role", None) in CONTENT_ROLES
    )


def effective_content_access(user: object | None, workspace_grant: object | None) -> bool:
    return bool(
        user
        and getattr(user, "is_active", False)
        and getattr(user, "content_role", None) in CONTENT_ROLES
        and getattr(workspace_grant, "enabled", False)
    )


DAM_ROLES: frozenset[str] = frozenset({"dam_admin", "dam_operator", "dam_editor", "dam_copywriter", "dam_downloader"})


def default_dam_role(content_role: str) -> str | None:
    return {"super_admin": "dam_admin", "workspace_admin": "dam_admin", "content_user": "dam_downloader"}.get(content_role)


def is_super_admin(user: object | None) -> bool:
    return content_access_enabled(user) and getattr(user, "content_role", None) == "super_admin"


def is_workspace_admin(user: object | None) -> bool:
    return content_access_enabled(user) and getattr(user, "content_role", None) == "workspace_admin"


def can_manage_content_accounts(user: object | None) -> bool:
    return content_access_enabled(user) and getattr(user, "content_role", None) in ADMIN_CONTENT_ROLES
