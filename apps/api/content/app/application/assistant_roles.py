from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_ASSISTANT_ROLE_ID = "professional_advisor"
_ROLES_DIR = Path(__file__).resolve().parents[1] / "apps" / "assistant_roles"


@dataclass(frozen=True)
class AssistantRole:
    id: str
    name_zh: str
    name_en: str
    emoji: str
    description_zh: str
    description_en: str
    body: str
    sort_order: int = 100


_CACHE: dict[str, AssistantRole] | None = None


def list_assistant_roles() -> list[AssistantRole]:
    roles = _load_roles()
    return sorted(roles.values(), key=lambda role: (role.sort_order, role.id))


def get_assistant_role(role_id: str | None) -> AssistantRole:
    roles = _load_roles()
    return roles.get(role_id or "", roles[DEFAULT_ASSISTANT_ROLE_ID])


def _load_roles() -> dict[str, AssistantRole]:
    global _CACHE
    if _CACHE is not None:
        return _CACHE

    roles: dict[str, AssistantRole] = {}
    for path in sorted(_ROLES_DIR.glob("*.md")):
        role = _parse_role_file(path)
        if role:
            roles[role.id] = role

    if DEFAULT_ASSISTANT_ROLE_ID not in roles:
        raise RuntimeError(f"Missing default assistant role: {DEFAULT_ASSISTANT_ROLE_ID}")
    _CACHE = roles
    return roles


def _parse_role_file(path: Path) -> AssistantRole | None:
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        return None
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return None
    meta = _parse_frontmatter(parts[1])
    role_id = str(meta.get("id") or path.stem).strip()
    body = parts[2].strip()
    if not role_id or not body:
        return None
    return AssistantRole(
        id=role_id,
        name_zh=str(meta.get("name_zh") or role_id),
        name_en=str(meta.get("name_en") or meta.get("name_zh") or role_id),
        emoji=str(meta.get("emoji") or "AI"),
        description_zh=str(meta.get("description_zh") or ""),
        description_en=str(meta.get("description_en") or ""),
        body=body,
        sort_order=int(meta.get("sort_order") or 100),
    )


def _parse_frontmatter(text: str) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        data[key.strip()] = value
    return data
