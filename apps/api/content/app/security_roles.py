from __future__ import annotations

from typing import Literal


ContentRole = Literal["super_admin", "workspace_admin", "content_user"]
CONTENT_ROLES: frozenset[str] = frozenset({"super_admin", "workspace_admin", "content_user"})
ADMIN_CONTENT_ROLES: frozenset[str] = frozenset({"super_admin", "workspace_admin"})


def content_access_enabled(user: object | None) -> bool:
    return bool(
        user
        and getattr(user, "is_active", False)
        and getattr(user, "content_enabled", False)
        and getattr(user, "content_role", None) in CONTENT_ROLES
    )


def is_super_admin(user: object | None) -> bool:
    return content_access_enabled(user) and getattr(user, "content_role", None) == "super_admin"


def is_workspace_admin(user: object | None) -> bool:
    return content_access_enabled(user) and getattr(user, "content_role", None) == "workspace_admin"


def can_manage_content_accounts(user: object | None) -> bool:
    return content_access_enabled(user) and getattr(user, "content_role", None) in ADMIN_CONTENT_ROLES
