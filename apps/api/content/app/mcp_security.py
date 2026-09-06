"""Shared MCP Principal and server-side tool policy.

This module is intentionally independent of FastMCP transport details. Both
the in-process Assistant delegation and external scoped tokens are normalized
to the same principal before a tool is listed or called.
"""
from __future__ import annotations

import hashlib
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from app.config import settings

ALGORITHM = "HS256"
DELEGATION_AUDIENCE = "content-mcp"
TOOL_GROUPS = frozenset({"read", "content_create", "memory", "destructive", "external"})
ASSISTANT_PROFILE = "assistant-v1"
current_principal: ContextVar["McpPrincipal | None"] = ContextVar("mcp_principal", default=None)


@dataclass(frozen=True)
class McpPrincipal:
    credential_kind: str
    actor_id: uuid.UUID
    workspace_id: uuid.UUID
    tool_profiles: frozenset[str]
    thread_id: uuid.UUID | None = None

    def allows(self, tool_group: str, *, assistant_visible: bool = True) -> bool:
        if tool_group not in TOOL_GROUPS:
            return False
        if self.credential_kind == "delegation" and ASSISTANT_PROFILE in self.tool_profiles:
            return assistant_visible and tool_group in {"read", "content_create", "memory"}
        return tool_group in self.tool_profiles


@dataclass(frozen=True)
class ToolPolicy:
    name: str
    group: str
    requires_confirmation: bool = False
    assistant_visible: bool = False
    risk: str = "read"


TOOL_POLICY_MANIFEST: dict[str, ToolPolicy] = {
    "create_workspace": ToolPolicy("create_workspace", "content_create", requires_confirmation=True, risk="write"),
    "delete_workspace": ToolPolicy("delete_workspace", "destructive", requires_confirmation=True, risk="destructive"),
    "list_workspaces": ToolPolicy("list_workspaces", "read"),
    "create_offer": ToolPolicy("create_offer", "content_create", requires_confirmation=True, risk="write"),
    "update_offer": ToolPolicy("update_offer", "content_create", requires_confirmation=True, risk="write"),
    "delete_offer": ToolPolicy("delete_offer", "destructive", requires_confirmation=True, risk="destructive"),
    "infer_knowledge_for_offer": ToolPolicy("infer_knowledge_for_offer", "content_create", requires_confirmation=True, risk="write"),
    "get_knowledge_inference_prompt": ToolPolicy("get_knowledge_inference_prompt", "read"),
    "list_offers": ToolPolicy("list_offers", "read", assistant_visible=True),
    "get_brandkit": ToolPolicy("get_brandkit", "read", assistant_visible=True),
    "add_knowledge_item": ToolPolicy("add_knowledge_item", "content_create", requires_confirmation=True, risk="write"),
    "update_knowledge_item": ToolPolicy("update_knowledge_item", "content_create", requires_confirmation=True, risk="write"),
    "delete_knowledge_item": ToolPolicy("delete_knowledge_item", "destructive", requires_confirmation=True, risk="destructive"),
    "list_knowledge": ToolPolicy("list_knowledge", "read", assistant_visible=True),
    "search_assets": ToolPolicy("search_assets", "read", assistant_visible=True),
    "get_offer_context_summary": ToolPolicy("get_offer_context_summary", "read", assistant_visible=True, risk="read"),
    "search_knowledge": ToolPolicy("search_knowledge", "read", assistant_visible=True, risk="read"),
    "list_memories": ToolPolicy("list_memories", "memory", assistant_visible=True, risk="memory"),
    "list_oransim_results": ToolPolicy("list_oransim_results", "read", assistant_visible=True, risk="read"),
    "propose_memory_candidate": ToolPolicy("propose_memory_candidate", "memory", assistant_visible=True, risk="memory"),
    "create_strategy_unit": ToolPolicy("create_strategy_unit", "content_create", requires_confirmation=True, risk="write"),
    "list_strategy_units": ToolPolicy("list_strategy_units", "read", assistant_visible=True),
    "link_knowledge_to_strategy_unit": ToolPolicy("link_knowledge_to_strategy_unit", "content_create", requires_confirmation=True, risk="write"),
    "link_asset_to_strategy_unit": ToolPolicy("link_asset_to_strategy_unit", "content_create", requires_confirmation=True, risk="write"),
    "list_apps": ToolPolicy("list_apps", "read", assistant_visible=True),
    "get_app_config": ToolPolicy("get_app_config", "read", assistant_visible=True),
    "run_app": ToolPolicy("run_app", "content_create", requires_confirmation=True, assistant_visible=True, risk="write"),
    "get_workspace_overview": ToolPolicy("get_workspace_overview", "read", assistant_visible=True),
    "generate_image": ToolPolicy("generate_image", "content_create", requires_confirmation=True, assistant_visible=True, risk="write"),
    "save_creation": ToolPolicy("save_creation", "content_create", requires_confirmation=True, assistant_visible=True, risk="write"),
    "list_creations": ToolPolicy("list_creations", "read", assistant_visible=True),
    "get_creation": ToolPolicy("get_creation", "read", assistant_visible=True),
    "refine_creation_sections": ToolPolicy("refine_creation_sections", "content_create", requires_confirmation=True, assistant_visible=True, risk="write"),
    "update_creation_section": ToolPolicy("update_creation_section", "content_create", requires_confirmation=True, assistant_visible=True, risk="write"),
    "ask_kb": ToolPolicy("ask_kb", "read", assistant_visible=True),
    "generate_topics": ToolPolicy("generate_topics", "content_create", requires_confirmation=True, assistant_visible=True, risk="write"),
    "match_broll_assets": ToolPolicy("match_broll_assets", "read", assistant_visible=True),
    "list_topic_plans": ToolPolicy("list_topic_plans", "read", assistant_visible=True),
    "get_topic_plan": ToolPolicy("get_topic_plan", "read", assistant_visible=True),
    "list_media_providers": ToolPolicy("list_media_providers", "read"),
    "list_avatars": ToolPolicy("list_avatars", "read"),
    "list_voices": ToolPolicy("list_voices", "read"),
    "submit_video": ToolPolicy("submit_video", "external", requires_confirmation=True, risk="external"),
    "get_video": ToolPolicy("get_video", "read"),
    "list_videos_for_creation": ToolPolicy("list_videos_for_creation", "read"),
    "create_copy_asset": ToolPolicy("create_copy_asset", "content_create", requires_confirmation=True, risk="write"),
    "upload_asset_from_url": ToolPolicy("upload_asset_from_url", "external", requires_confirmation=True, risk="external"),
    "get_asset": ToolPolicy("get_asset", "read", assistant_visible=True),
    "get_asset_processing_jobs": ToolPolicy("get_asset_processing_jobs", "read"),
    "update_asset": ToolPolicy("update_asset", "content_create", requires_confirmation=True, risk="write"),
    "delete_asset": ToolPolicy("delete_asset", "destructive", requires_confirmation=True, risk="destructive"),
    "create_publish_job": ToolPolicy("create_publish_job", "external", requires_confirmation=True, risk="external"),
    "list_publish_jobs": ToolPolicy("list_publish_jobs", "read"),
    "confirm_publish_job": ToolPolicy("confirm_publish_job", "external", requires_confirmation=True, risk="external"),
    "reject_publish_job": ToolPolicy("reject_publish_job", "external", requires_confirmation=True, risk="external"),
    "retry_publish_job": ToolPolicy("retry_publish_job", "external", requires_confirmation=True, risk="external"),
    "list_publish_channels": ToolPolicy("list_publish_channels", "read"),
    "publish_creation": ToolPolicy("publish_creation", "external", requires_confirmation=True, risk="external"),
    "list_publishing_jobs": ToolPolicy("list_publishing_jobs", "read"),
    "list_memories": ToolPolicy("list_memories", "memory", assistant_visible=True, risk="memory"),
    "delete_memory": ToolPolicy("delete_memory", "destructive", requires_confirmation=True, risk="destructive"),
    "assistant_get_offer_context_summary": ToolPolicy("assistant_get_offer_context_summary", "read", assistant_visible=True, risk="read"),
    "assistant_search_knowledge": ToolPolicy("assistant_search_knowledge", "read", assistant_visible=True, risk="read"),
    "assistant_list_memories": ToolPolicy("assistant_list_memories", "memory", assistant_visible=True, risk="memory"),
    # Candidate creation is the only memory write visible to Assistant.  The
    # legacy add_memory tool remains available only to explicitly-scoped
    # external administrators and never to the assistant-v1 profile.
    "add_memory": ToolPolicy("add_memory", "memory", assistant_visible=False, risk="memory"),
}


def policy_for_tool(tool_name: str) -> ToolPolicy | None:
    """Resolve stable shared names and safe read-only catalog entries.

    Unknown tools deliberately return ``None``: adding a new ``@mcp.tool``
    never silently grants it to an existing token/profile.
    """
    return TOOL_POLICY_MANIFEST.get(tool_name)


def filter_tool_catalog(principal: McpPrincipal, tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply the same policy at discovery time; unknown tools stay hidden."""
    visible: list[dict[str, Any]] = []
    for tool in tools:
        name = str(tool.get("name") or "")
        policy = policy_for_tool(name)
        if policy is None or not principal.allows(policy.group, assistant_visible=policy.assistant_visible):
            continue
        item = dict(tool)
        item["x-policy"] = {"group": policy.group, "risk": policy.risk, "requires_confirmation": policy.requires_confirmation}
        visible.append(item)
    return visible


def assert_principal_scope(principal: McpPrincipal, workspace_id: uuid.UUID | str | None) -> None:
    """Reject model-supplied Workspace widening before any domain handler."""
    if workspace_id is None:
        return
    try:
        requested = uuid.UUID(str(workspace_id))
    except (TypeError, ValueError) as exc:
        raise PermissionError("Invalid Workspace scope") from exc
    if requested != principal.workspace_id:
        raise PermissionError("Workspace scope is not authorized for this principal")


def assert_principal_object_scope(principal: McpPrincipal, *, workspace_id: uuid.UUID | str | None = None, offer_workspace_id: uuid.UUID | str | None = None) -> None:
    """Validate both explicit workspace ids and resolved Offer ownership."""
    assert_principal_scope(principal, workspace_id)
    if offer_workspace_id is not None and uuid.UUID(str(offer_workspace_id)) != principal.workspace_id:
        raise PermissionError("Offer is not accessible for this principal")


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_delegation(*, actor_id: uuid.UUID, workspace_id: uuid.UUID, thread_id: uuid.UUID, expires_seconds: int = 300) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(actor_id),
        "actor_id": str(actor_id),
        "workspace_id": str(workspace_id),
        "thread_id": str(thread_id),
        "profile": ASSISTANT_PROFILE,
        "aud": DELEGATION_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_seconds)).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_delegation(raw_token: str) -> McpPrincipal:
    try:
        payload: dict[str, Any] = jwt.decode(
            raw_token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            audience=DELEGATION_AUDIENCE,
        )
        actor_id = uuid.UUID(str(payload["actor_id"]))
        workspace_id = uuid.UUID(str(payload["workspace_id"]))
        thread_id = uuid.UUID(str(payload["thread_id"]))
        if payload.get("profile") != ASSISTANT_PROFILE:
            raise ValueError("unsupported delegation profile")
    except (JWTError, KeyError, TypeError, ValueError) as exc:
        raise ValueError("invalid or expired MCP delegation") from exc
    return McpPrincipal("delegation", actor_id, workspace_id, frozenset({ASSISTANT_PROFILE}), thread_id)


def principal_from_scoped_token(token: Any) -> McpPrincipal:
    if not getattr(token, "workspace_id", None) or not getattr(token, "is_active", False):
        raise ValueError("MCP token is revoked or has no Workspace scope")
    expires_at = getattr(token, "expires_at", None)
    if expires_at and expires_at <= datetime.now(timezone.utc):
        raise ValueError("MCP token is expired")
    actor_id = getattr(token, "created_by_user_id", None)
    if not actor_id:
        raise ValueError("MCP token has no actor scope")
    profiles = frozenset(getattr(token, "tool_profiles_json", None) or [])
    if not profiles or not profiles.issubset(TOOL_GROUPS | {ASSISTANT_PROFILE}):
        raise ValueError("MCP token has invalid tool profiles")
    return McpPrincipal("token", actor_id, token.workspace_id, profiles)


def authorize_tool(principal: McpPrincipal, tool_name: str) -> ToolPolicy:
    policy = policy_for_tool(tool_name)
    if policy is None or not principal.allows(policy.group, assistant_visible=policy.assistant_visible):
        raise PermissionError("MCP tool is not authorized for this principal")
    return policy
