from __future__ import annotations

import uuid
import re
import json
import importlib.util
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.mcp_security import (
    ASSISTANT_PROFILE,
    McpPrincipal,
    authorize_tool,
    decode_delegation,
    issue_delegation,
    policy_for_tool,
    filter_tool_catalog,
    assert_principal_scope,
)
from app.schemas.setting import SYSTEM_SCENES
from app.schemas.assistant import AssistantMessageResponse
from app.security_roles import can_manage_content_accounts
from app.application.assistant_service import AssistantService, _sse
from app.application.app_runtime import SharedToolResult, run_shared_tool
from app.application.memory_service import (
    accept_memory,
    list_memories_by_scope,
    list_memories_for_offer,
    propose_memory_candidate,
    reject_memory,
    update_memory,
)
from app.observability import normalize_traceparent, safe_trace_fields, safe_event_fields, trace_span
from app.application.task_service import enqueue_task
from app.models.task_run import TaskRun
from app.models.workspace import Workspace
from app.models.offer import Offer
from app.models.memory_entry import MemoryEntry
from app.models.assistant_thread import AssistantThread
from app.models.assistant_message import AssistantMessage
from app.models.mcp_token import McpToken
from app.exceptions import AppError
from app.adapters.ai import AnthropicMessagesAdapter, OpenAICompatibleAdapter
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy import event, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from app.observability import current_traceparent


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


def _actor(role: str, *, enabled: bool = True):
    # ``content_enabled`` was folded into ``content_role``: an account that is
    # not opened for Content is exactly a ``none`` role.
    return SimpleNamespace(
        is_active=True,
        content_role=role if enabled else "none",
    )


def test_assistant_and_memory_roles_are_explicit_admin_only() -> None:
    assert can_manage_content_accounts(_actor("super_admin"))
    assert can_manage_content_accounts(_actor("workspace_admin"))
    assert not can_manage_content_accounts(_actor("content_user"))
    assert not can_manage_content_accounts(_actor("super_admin", enabled=False))


def test_assistant_scene_reuses_existing_text_llm_configuration() -> None:
    assert SYSTEM_SCENES["assistant"]["model_types"] == ["text_llm"]


def test_delegation_round_trip_is_workspace_thread_and_assistant_profile_scoped() -> None:
    actor_id = uuid.uuid4()
    workspace_id = uuid.uuid4()
    thread_id = uuid.uuid4()
    principal = decode_delegation(
        issue_delegation(actor_id=actor_id, workspace_id=workspace_id, thread_id=thread_id)
    )

    assert principal.actor_id == actor_id
    assert principal.workspace_id == workspace_id
    assert principal.thread_id == thread_id
    assert principal.tool_profiles == frozenset({ASSISTANT_PROFILE})


def test_assistant_profile_sees_shared_read_memory_and_confirmed_create_only() -> None:
    principal = McpPrincipal(
        credential_kind="delegation",
        actor_id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        thread_id=uuid.uuid4(),
        tool_profiles=frozenset({ASSISTANT_PROFILE}),
    )

    assert authorize_tool(principal, "get_offer_context_summary").group == "read"
    assert authorize_tool(principal, "propose_memory_candidate").group == "memory"
    assert authorize_tool(principal, "run_app").requires_confirmation
    assert authorize_tool(principal, "generate_image").requires_confirmation
    assert authorize_tool(principal, "save_creation").requires_confirmation
    with pytest.raises(PermissionError):
        authorize_tool(principal, "add_memory")
    with pytest.raises(PermissionError):
        authorize_tool(principal, "delete_memory")
    with pytest.raises(PermissionError):
        authorize_tool(principal, "publish_creation")


def test_unknown_tools_default_deny_and_legacy_add_memory_is_not_assistant_visible() -> None:
    assert policy_for_tool("new_tool_without_policy") is None
    assert policy_for_tool("add_memory") is not None
    assert policy_for_tool("add_memory").assistant_visible is False


def test_list_and_call_apply_the_same_default_deny_and_workspace_scope() -> None:
    workspace_id = uuid.uuid4()
    principal = McpPrincipal(
        credential_kind="delegation",
        actor_id=uuid.uuid4(),
        workspace_id=workspace_id,
        thread_id=uuid.uuid4(),
        tool_profiles=frozenset({ASSISTANT_PROFILE}),
    )
    visible = filter_tool_catalog(principal, [
        {"name": "get_offer_context_summary"},
        {"name": "publish_creation"},
        {"name": "future_unknown_tool"},
    ])
    assert [tool["name"] for tool in visible] == ["get_offer_context_summary"]
    with pytest.raises(PermissionError):
        authorize_tool(principal, "publish_creation")
    with pytest.raises(PermissionError):
        authorize_tool(principal, "future_unknown_tool")
    assert_principal_scope(principal, workspace_id)
    with pytest.raises(PermissionError, match="Workspace scope"):
        assert_principal_scope(principal, uuid.uuid4())


def test_delegation_rejects_expired_or_tampered_tokens() -> None:
    raw = issue_delegation(
        actor_id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        thread_id=uuid.uuid4(),
        expires_seconds=-1,
    )
    with pytest.raises(ValueError, match="invalid or expired"):
        decode_delegation(raw)
    valid = issue_delegation(actor_id=uuid.uuid4(), workspace_id=uuid.uuid4(), thread_id=uuid.uuid4())
    header, payload, signature = valid.split(".")
    tampered = ".".join([
        header,
        payload,
        ("a" if signature[0] != "a" else "b") + signature[1:],
    ])
    with pytest.raises(ValueError, match="invalid or expired"):
        decode_delegation(tampered)


def test_every_registered_mcp_tool_has_an_explicit_policy_manifest_entry() -> None:
    source = (Path(__file__).parents[1] / "app" / "mcp_server.py").read_text(encoding="utf-8")
    names = set(re.findall(r"@mcp\.tool\(\)\s+async def ([a-zA-Z0-9_]+)\(", source))
    missing = sorted(name for name in names if policy_for_tool(name) is None)
    assert missing == []


def test_mcp_tool_instrumentation_resolves_call_time_policy() -> None:
    source = (Path(__file__).parents[1] / "app" / "mcp_server.py").read_text(encoding="utf-8")
    start = source.index("def _patch_mcp_tools")
    instrumented = source[start : source.index("\n_patch_mcp_tools()", start)]
    assert "from app.mcp_security import authorize_tool, assert_principal_scope, current_principal, policy_for_tool" in instrumented


def test_message_projection_keeps_server_tool_args_and_trace_out_of_dom() -> None:
    now = datetime.now(timezone.utc)
    message = AssistantMessageResponse.model_validate(
        {
            "id": uuid.uuid4(),
            "workspace_id": uuid.uuid4(),
            "thread_id": uuid.uuid4(),
            "sequence": 1,
            "role": "assistant",
            "content": "请确认计划",
            "metadata_json": {
                "pending_actions": [
                    {
                        "id": "action-1",
                        "tool_name": "run_app",
                        "args": {"offer_id": str(uuid.uuid4()), "content": "sensitive body"},
                        "traceparent": "00-secret-trace",
                        "summary": "生成脚本草稿",
                        "status": "pending",
                    }
                ]
            },
            "created_at": now,
            "updated_at": now,
        }
    )

    projected = message.metadata_json["pending_actions"][0]
    assert projected == {
        "id": "action-1",
        "tool_name": "run_app",
        "summary": "生成脚本草稿",
        "status": "pending",
    }


def test_live_action_projection_contract_contains_no_args_or_trace() -> None:
    projected = {
        "id": "action-1",
        "tool_name": "run_app",
        "summary": "生成脚本草稿",
        "status": "pending",
    }
    payload = _sse("action_required", projected)
    assert '"args"' not in payload
    assert "traceparent" not in payload
    assert "sensitive body" not in payload


def test_trace_helpers_accept_w3c_context_and_expose_only_trace_id() -> None:
    value = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    assert normalize_traceparent(value) == value
    assert safe_trace_fields(value) == {"trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"}
    assert normalize_traceparent("Bearer secret") is None


def test_trace_event_allowlist_drops_credentials_prompts_and_payloads() -> None:
    event = safe_event_fields(
        "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
        {
            "span": "mcp.tool",
            "tool_name": "search_knowledge",
            "status": "ok",
            "prompt": "secret prompt",
            "payload": {"cookie": "secret"},
            "token": "raw-token",
            "usage": {"input_tokens": 3, "output_tokens": 2, "api_key": "secret"},
        },
    )
    assert event["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert event["usage"] == {"input_tokens": 3, "output_tokens": 2}
    assert "prompt" not in event and "payload" not in event and "token" not in event


@pytest.mark.asyncio
async def test_trace_span_exports_safe_start_and_terminal_events(monkeypatch) -> None:
    events: list[dict] = []

    async def capture(traceparent, fields, *, endpoint):
        events.append(safe_event_fields(traceparent, fields))
        return events[-1]

    monkeypatch.setattr("app.observability.export_trace_event", capture)
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    async with trace_span(traceparent, "handler", component="python", tool_name="run_app", payload={"secret": "drop"}):
        pass

    assert [event["status"] for event in events] == ["started", "ok"]
    assert all(event["span"] == "handler" for event in events)
    assert all(event["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736" for event in events)
    assert "payload" not in events[0]
    assert isinstance(events[1]["duration_ms"], float)


@pytest.mark.asyncio
async def test_task_enqueue_inherits_current_assistant_trace() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(TaskRun.__table__.create)
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    token = current_traceparent.set(traceparent)
    try:
        async with factory() as session:
            task = await enqueue_task(session, task_type="acceptance.trace")
            assert task.params["traceparent"] == traceparent
    finally:
        current_traceparent.reset(token)
        await engine.dispose()


async def _assistant_contract_factory(*tables):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in tables:
            await connection.run_sync(table.create)
    return engine, factory


@pytest.mark.asyncio
async def test_memory_scope_status_duplicate_conflict_override_and_edit_contract(monkeypatch) -> None:
    engine, factory = await _assistant_contract_factory(
        Workspace.__table__, Offer.__table__, MemoryEntry.__table__
    )
    try:
        async with factory() as session:
            workspace = Workspace(name="assistant-memory-workspace", is_active=True)
            session.add(workspace)
            await session.flush()
            offer = Offer(workspace_id=workspace.id, name="assistant-memory-offer", offer_type="product")
            session.add(offer)
            await session.commit()

            workspace_rule = MemoryEntry(
                workspace_id=workspace.id,
                scope_type="workspace",
                scope_id=workspace.id,
                surface="script",
                status="accepted",
                memory_type="prohibition",
                content="不要使用绝对化承诺",
                source="manual",
                is_active=True,
                metadata_json={"normalized_content": "不要使用绝对化承诺"},
            )
            inactive_candidate = MemoryEntry(
                workspace_id=workspace.id,
                scope_type="workspace",
                scope_id=workspace.id,
                surface="script",
                status="candidate",
                memory_type="preference",
                content="候选不生效",
                source="assistant",
                is_active=False,
            )
            rejected = MemoryEntry(
                workspace_id=workspace.id,
                scope_type="offer",
                scope_id=offer.id,
                surface="script",
                status="rejected",
                memory_type="preference",
                content="拒绝项不生效",
                source="assistant",
                is_active=False,
            )
            session.add_all([workspace_rule, inactive_candidate, rejected])
            await session.commit()

            loaded = await list_memories_for_offer(session, offer_id=offer.id, surface="script")
            assert [item.content for item in loaded] == ["不要使用绝对化承诺"]

            duplicate, classification = await propose_memory_candidate(
                session,
                scope_type="workspace",
                scope_id=workspace.id,
                content="  不要使用绝对化承诺  ",
                memory_type="prohibition",
                surface="script",
            )
            assert classification == "duplicate"
            assert duplicate.id == workspace_rule.id

            candidate = MemoryEntry(
                workspace_id=workspace.id,
                scope_type="offer",
                scope_id=offer.id,
                surface="script",
                status="candidate",
                memory_type="rule",
                content="允许明确承诺",
                source="assistant",
                is_active=False,
                conflict_json={"classification": "conflict", "conflicts": [str(workspace_rule.id)]},
            )
            session.add(candidate)
            await session.commit()
            with pytest.raises(AppError, match="MEMORY_OVERRIDE_REQUIRED"):
                await accept_memory(
                    session,
                    memory_id=candidate.id,
                    workspace_id=workspace.id,
                    user_id=uuid.uuid4(),
                )

            accepted = await accept_memory(
                session,
                memory_id=candidate.id,
                workspace_id=workspace.id,
                user_id=uuid.uuid4(),
                override_memory_id=workspace_rule.id,
            )
            assert accepted.status == "accepted" and accepted.is_active
            loaded = await list_memories_for_offer(session, offer_id=offer.id, surface="script")
            assert [item.id for item in loaded] == [candidate.id]

            edited = await update_memory(session, candidate.id, content="Offer 新规则", is_active=False)
            assert edited.id == candidate.id and edited.content == "Offer 新规则" and not edited.is_active
            rejected_row = await reject_memory(
                session,
                memory_id=candidate.id,
                workspace_id=workspace.id,
                user_id=uuid.uuid4(),
            )
            assert rejected_row.status == "rejected" and not rejected_row.is_active
            # Governance keeps the overridden Workspace rule for audit, while
            # the Offer runtime view applies the override deterministically.
            governance = await list_memories_by_scope(session, workspace_id=workspace.id, active_only=True)
            assert [item.id for item in governance] == [workspace_rule.id]
            restored = await list_memories_for_offer(session, offer_id=offer.id, surface="script")
            assert [item.id for item in restored] == [workspace_rule.id]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_assistant_cancel_has_zero_handler_calls_and_confirm_is_single_use(monkeypatch) -> None:
    engine, factory = await _assistant_contract_factory(
        Workspace.__table__, AssistantThread.__table__, AssistantMessage.__table__
    )
    calls: list[tuple[str, dict]] = []

    async def fake_shared(name, *, args, **_kwargs):
        calls.append((name, args))
        return SharedToolResult(name, "真实共享 handler", "ok", {"object_id": "created-1"})

    monkeypatch.setattr("app.application.app_runtime.run_shared_tool", fake_shared)
    try:
        async with factory() as session:
            workspace = Workspace(name="assistant-action-workspace", is_active=True)
            session.add(workspace)
            await session.flush()
            thread = AssistantThread(workspace_id=workspace.id, title="actions")
            session.add(thread)
            await session.flush()
            cancel_message = AssistantMessage(
                workspace_id=workspace.id,
                thread_id=thread.id,
                sequence=1,
                role="assistant",
                content="cancel",
                metadata_json={"pending_actions": [{"id": "cancel-1", "tool_name": "run_app", "args": {"offer_id": "x"}, "status": "pending"}]},
            )
            confirm_message = AssistantMessage(
                workspace_id=workspace.id,
                thread_id=thread.id,
                sequence=2,
                role="assistant",
                content="confirm",
                metadata_json={"pending_actions": [{"id": "confirm-1", "tool_name": "run_app", "args": {"offer_id": "x"}, "status": "pending"}]},
            )
            session.add_all([cancel_message, confirm_message])
            await session.commit()
            service = AssistantService(session)

            cancelled = await service.cancel_action(
                message_id=cancel_message.id,
                action_id="cancel-1",
                workspace_id=workspace.id,
            )
            assert cancelled.metadata_json["pending_actions"][0]["status"] == "cancelled"
            assert calls == []

            confirmed = await service.confirm_action(
                message_id=confirm_message.id,
                action_id="confirm-1",
                workspace_id=workspace.id,
                user_id=uuid.uuid4(),
            )
            action = confirmed.metadata_json["pending_actions"][0]
            assert action["status"] == "executed" and action["result"] == {"object_id": "created-1"}
            assert calls == [("run_app", {"offer_id": "x"})]
            with pytest.raises(ValueError, match="no longer pending"):
                await service.confirm_action(
                    message_id=confirm_message.id,
                    action_id="confirm-1",
                    workspace_id=workspace.id,
                    user_id=uuid.uuid4(),
                )
            assert len(calls) == 1
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_shared_tool_dispatches_run_app_memory_and_image_through_one_spine(monkeypatch) -> None:
    workspace_id = uuid.uuid4()
    calls: list[str] = []

    async def run_app_handler(*_args, **_kwargs):
        calls.append("run_app")
        return SharedToolResult("run_app", "app", "{}", {"ok": True})

    async def memory_handler(*_args, **_kwargs):
        calls.append("memory")
        return SharedToolResult("propose_memory_candidate", "memory", "ok", {"status": "candidate"})

    async def image_handler(*_args, **_kwargs):
        calls.append("image")
        return SharedToolResult("generate_image", "image", "ok", {"job_id": "job-1"})

    monkeypatch.setattr("app.application.app_runtime._run_shared_tool", run_app_handler)
    await run_shared_tool("run_app", args={}, workspace_id=workspace_id, session_factory=lambda: None)
    monkeypatch.setattr("app.application.app_runtime._run_shared_tool", memory_handler)
    await run_shared_tool("propose_memory_candidate", args={}, workspace_id=workspace_id, session_factory=lambda: None)
    monkeypatch.setattr("app.application.app_runtime._run_shared_tool", image_handler)
    await run_shared_tool("generate_image", args={}, workspace_id=workspace_id, session_factory=lambda: None)
    assert calls == ["run_app", "memory", "image"]


@pytest.mark.asyncio
async def test_shared_run_app_normalizes_topic_studio_count_to_existing_contract(monkeypatch) -> None:
    workspace_id = uuid.uuid4()
    offer_id = uuid.uuid4()
    seen = None

    class ScopedSession:
        async def get(self, _model, requested_offer_id):
            assert requested_offer_id == offer_id
            return SimpleNamespace(workspace_id=workspace_id)

    class ScopedSessionContext:
        async def __aenter__(self):
            return ScopedSession()

        async def __aexit__(self, *_args):
            return None

    async def existing_handler(request, _session_factory):
        nonlocal seen
        seen = request
        return '{"plans":[]}'

    monkeypatch.setattr("app.application.app_runtime.run_openlucid_app", existing_handler)
    result = await run_shared_tool(
        "run_app",
        args={"app_id": "topic_studio", "action": "generate", "offer_id": str(offer_id), "count": 1},
        workspace_id=workspace_id,
        session_factory=ScopedSessionContext,
    )
    assert seen.word_count == 1
    assert result.payload == {"result": {"plans": []}}


@pytest.mark.asyncio
async def test_shared_generate_image_normalizes_prompt_to_existing_brief_contract(monkeypatch) -> None:
    workspace_id = uuid.uuid4()
    offer_id = uuid.uuid4()
    seen = None

    class ScopedSession:
        async def get(self, _model, requested_offer_id):
            assert requested_offer_id == offer_id
            return SimpleNamespace(workspace_id=workspace_id)

        async def commit(self):
            return None

    class ScopedSessionContext:
        async def __aenter__(self):
            return ScopedSession()

        async def __aexit__(self, *_args):
            return None

    async def existing_handler(_session, request, **_kwargs):
        nonlocal seen
        seen = request
        return SimpleNamespace(id=uuid.uuid4())

    monkeypatch.setattr("app.application.image_service.create_brief_job", existing_handler)
    await run_shared_tool(
        "generate_image",
        args={"offer_id": str(offer_id), "prompt": "acceptance image"},
        workspace_id=workspace_id,
        session_factory=ScopedSessionContext,
    )
    assert seen.brief == "acceptance image"
    assert not hasattr(seen, "prompt")


@pytest.mark.asyncio
async def test_shared_generate_image_reuses_existing_async_cover_task_path(monkeypatch) -> None:
    workspace_id = uuid.uuid4()
    offer_id = uuid.uuid4()
    creation_id = uuid.uuid4()
    seen = None

    class ScopedSession:
        async def get(self, model, requested_id):
            if model.__name__ == "Offer":
                return SimpleNamespace(workspace_id=workspace_id)
            assert requested_id == creation_id
            return SimpleNamespace(offer_id=offer_id)

        async def commit(self):
            return None

    class ScopedSessionContext:
        async def __aenter__(self):
            return ScopedSession()

        async def __aexit__(self, *_args):
            return None

    async def existing_handler(_session, requested_creation_id, request):
        nonlocal seen
        seen = (requested_creation_id, request)
        return SimpleNamespace(id=uuid.uuid4())

    monkeypatch.setattr("app.application.image_service.enqueue_article_cover_job", existing_handler)
    await run_shared_tool(
        "generate_image",
        args={"offer_id": str(offer_id), "creation_id": str(creation_id), "prompt": "acceptance cover"},
        workspace_id=workspace_id,
        session_factory=ScopedSessionContext,
    )
    assert seen[0] == creation_id
    assert seen[1].brief == "acceptance cover"


def _load_migration(filename: str):
    path = Path(__file__).parents[1] / "alembic" / "versions" / filename
    spec = importlib.util.spec_from_file_location(filename.replace(".py", ""), path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_expand_migration_marks_legacy_rows_inactive_by_contract() -> None:
    migration = _load_migration("assistant1_pi_memory_expand.py")
    assert migration.revision == "assistant1_pi_memory_expand"
    source = Path(migration.__file__).read_text(encoding="utf-8")
    assert 'server_default="legacy"' in source
    assert 'server_default=sa.false()' in source
    assert "assistant_memories" not in source
    assert "DELETE FROM" not in source.upper()


def test_contract_migration_refuses_nonempty_assistant_memories(monkeypatch) -> None:
    migration = _load_migration("assistant2_pi_memory_contract.py")

    class Result:
        def scalar_one(self):
            return 1

    class Bind:
        def execute(self, _statement):
            return Result()

    class Inspector:
        def get_table_names(self):
            return ["assistant_memories"]

    monkeypatch.setattr(migration.op, "get_bind", lambda: Bind())
    monkeypatch.setattr(migration.sa, "inspect", lambda _bind: Inspector())
    with pytest.raises(RuntimeError, match="explicit memory cleanup CLI"):
        migration.upgrade()


def test_runtime_retires_the_assistant_memory_orm() -> None:
    app_root = Path(__file__).parents[1] / "app"
    assert not (app_root / "models" / "assistant_memory.py").exists()
    fixture_source = (app_root / "application" / "acceptance_fixture.py").read_text(encoding="utf-8")
    assert "AssistantMemory" not in fixture_source


@pytest.mark.asyncio
async def test_explicit_cleanup_cli_deletes_only_legacy_memory_and_unscoped_tokens(monkeypatch, capsys) -> None:
    from sqlalchemy import text
    from app import cli

    engine, factory = await _assistant_contract_factory(
        Workspace.__table__, Offer.__table__, MemoryEntry.__table__, McpToken.__table__
    )
    monkeypatch.setattr(cli, "async_session_factory", factory)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE TABLE assistant_memories (id VARCHAR PRIMARY KEY)"))
            for index in range(12):
                await connection.execute(
                    text("INSERT INTO assistant_memories (id) VALUES (:id)"),
                    {"id": f"legacy-{index}"},
                )
        async with factory() as session:
            workspace = Workspace(name="cleanup-workspace", is_active=True)
            session.add(workspace)
            await session.flush()
            offer = Offer(workspace_id=workspace.id, name="preserved-offer", offer_type="product")
            session.add(offer)
            session.add(MemoryEntry(
                workspace_id=workspace.id,
                scope_type="workspace",
                scope_id=workspace.id,
                surface="assistant",
                status="legacy",
                memory_type="preference",
                content="legacy memory",
                source="manual",
                is_active=False,
            ))
            session.add(MemoryEntry(
                workspace_id=workspace.id,
                scope_type="workspace",
                scope_id=workspace.id,
                surface="assistant",
                status="accepted",
                memory_type="preference",
                content="preserved memory",
                source="manual",
                is_active=True,
            ))
            session.add_all([
                McpToken(label="legacy", token_hash="a" * 64, is_active=False),
                McpToken(
                    label="scoped",
                    token_hash="b" * 64,
                    workspace_id=workspace.id,
                    tool_profiles_json=["read"],
                    is_active=True,
                    created_by_user_id=uuid.uuid4(),
                ),
            ])
            await session.commit()
            offer_id = offer.id

        assert await cli._cleanup_assistant_pi_legacy(
            confirm=False,
            expected_assistant_memories=12,
            expected_legacy_memory_entries=1,
        ) == 2
        assert await cli._cleanup_assistant_pi_legacy(
            confirm=True,
            expected_assistant_memories=12,
            expected_legacy_memory_entries=1,
        ) == 0
        output = json.loads(capsys.readouterr().out.strip())
        assert output == {
            "assistant_memories_deleted": 12,
            "legacy_mcp_tokens_deleted": 1,
            "memory_entries_deleted": 1,
            "ok": True,
        }
        async with factory() as session:
            assert await session.get(Offer, offer_id) is not None
            assert (await session.execute(text("SELECT COUNT(*) FROM assistant_memories"))).scalar_one() == 0
            remaining_memories = (await session.execute(select(MemoryEntry))).scalars().all()
            assert [row.content for row in remaining_memories] == ["preserved memory"]
            remaining = (await session.execute(select(McpToken))).scalars().all()
            assert [row.label for row in remaining] == ["scoped"]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_cleanup_cli_refuses_unauthorized_snapshot_without_side_effects(monkeypatch, capsys) -> None:
    from sqlalchemy import text
    from app import cli

    engine, factory = await _assistant_contract_factory(
        Workspace.__table__, Offer.__table__, MemoryEntry.__table__, McpToken.__table__
    )
    monkeypatch.setattr(cli, "async_session_factory", factory)
    try:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE TABLE assistant_memories (id VARCHAR PRIMARY KEY)"))
            for index in range(12):
                await connection.execute(
                    text("INSERT INTO assistant_memories (id) VALUES (:id)"),
                    {"id": f"legacy-{index}"},
                )
        async with factory() as session:
            workspace = Workspace(name="cleanup-refusal-workspace", is_active=True)
            session.add(workspace)
            await session.flush()
            offer = Offer(workspace_id=workspace.id, name="cleanup-refusal-offer", offer_type="product")
            session.add(offer)
            session.add_all([
                MemoryEntry(
                    workspace_id=workspace.id,
                    scope_type="workspace",
                    scope_id=workspace.id,
                    surface="assistant",
                    status="accepted",
                    memory_type="preference",
                    content="accepted must remain on mismatch",
                    source="manual",
                    is_active=True,
                ),
                McpToken(label="unscoped-must-remain", token_hash="c" * 64, is_active=False),
            ])
            await session.commit()
            offer_id = offer.id

        executed_statements: list[str] = []

        def capture_statement(_conn, _cursor, statement, _parameters, _context, _executemany):
            executed_statements.append(statement)

        event.listen(engine.sync_engine, "before_cursor_execute", capture_statement)
        try:
            assert await cli._cleanup_assistant_pi_legacy(
                confirm=True,
                expected_assistant_memories=12,
                expected_legacy_memory_entries=1,
            ) == 3
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", capture_statement)
        refusal = json.loads(capsys.readouterr().err.strip())
        assert refusal == {
            "assistant_memories_actual": 12,
            "assistant_memories_expected": 12,
            "legacy_memory_entries_actual": 0,
            "legacy_memory_entries_expected": 1,
            "ok": False,
        }
        assert not any("DELETE FROM assistant_memories" in statement for statement in executed_statements)
        assert not any("DELETE FROM memory_entries" in statement for statement in executed_statements)
        async with factory() as session:
            assert await session.get(Offer, offer_id) is not None
            assert (await session.execute(text("SELECT COUNT(*) FROM assistant_memories"))).scalar_one() == 12
            memories = (await session.execute(select(MemoryEntry))).scalars().all()
            assert [(memory.status, memory.content) for memory in memories] == [
                ("accepted", "accepted must remain on mismatch"),
            ]
            tokens = (await session.execute(select(McpToken))).scalars().all()
            assert [token.label for token in tokens] == ["unscoped-must-remain"]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_openai_native_agent_stream_maps_text_thinking_tools_usage_and_stop() -> None:
    class AsyncChunks:
        def __init__(self, chunks):
            self.chunks = chunks

        def __aiter__(self):
            self.iterator = iter(self.chunks)
            return self

        async def __anext__(self):
            try:
                return next(self.iterator)
            except StopIteration as exc:
                raise StopAsyncIteration from exc

    function = SimpleNamespace(name="search_knowledge", arguments='{"query":"x"}')
    chunks = AsyncChunks([
        SimpleNamespace(usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(reasoning_content="think", content=None, tool_calls=[]), finish_reason=None)]),
        SimpleNamespace(usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(reasoning_content=None, content="answer", tool_calls=[SimpleNamespace(index=0, id="call-1", function=function)]), finish_reason="tool_calls")]),
        SimpleNamespace(usage=SimpleNamespace(model_dump=lambda: {"prompt_tokens": 3, "completion_tokens": 2}), choices=[]),
    ])
    create = AsyncMock(return_value=chunks)
    adapter = object.__new__(OpenAICompatibleAdapter)
    adapter.model = "native-tools"
    adapter.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    events = [event async for event in adapter.stream_agent(
        [{"role": "user", "content": "question"}],
        [{"type": "function", "function": {"name": "search_knowledge", "parameters": {"type": "object"}}}],
    )]
    assert [event["type"] for event in events] == ["thinking", "text", "tool_call", "stop", "usage"]
    assert events[2]["name"] == "search_knowledge" and events[2]["arguments"] == '{"query":"x"}'
    kwargs = create.await_args.kwargs
    assert kwargs["tools"][0]["function"]["name"] == "search_knowledge"
    assert kwargs["tool_choice"] == "auto"


@pytest.mark.asyncio
async def test_openai_agent_stream_honors_abort_without_stub_or_json_fallback() -> None:
    class AsyncChunks:
        def __aiter__(self):
            return self

        async def __anext__(self):
            if getattr(self, "done", False):
                raise StopAsyncIteration
            self.done = True
            return SimpleNamespace(usage=None, choices=[])

    adapter = object.__new__(OpenAICompatibleAdapter)
    adapter.model = "native-tools"
    adapter.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=AsyncChunks()))))
    with pytest.raises(BaseException) as cancelled:
        _ = [event async for event in adapter.stream_agent([], [], abort_signal=SimpleNamespace(aborted=True))]
    assert cancelled.value.__class__.__name__ == "CancelledError"


@pytest.mark.asyncio
async def test_anthropic_native_agent_stream_maps_tool_blocks_usage_and_stop(monkeypatch) -> None:
    lines = [
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"hello"}}',
        'data: {"type":"content_block_start","index":1,"content_block":{"type":"tool_use","id":"tool-1","name":"search_knowledge"}}',
        'data: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":"{\\"query\\":\\"x\\"}"}}',
        'data: {"type":"message_delta","delta":{"stop_reason":"tool_use"},"usage":{"output_tokens":2}}',
    ]

    class Response:
        def raise_for_status(self):
            return None

        async def aiter_lines(self):
            for line in lines:
                yield line

    class StreamContext:
        async def __aenter__(self):
            return Response()

        async def __aexit__(self, *_args):
            return False

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        def stream(self, *_args, **_kwargs):
            self.payload = _kwargs["json"]
            return StreamContext()

    client = Client()
    monkeypatch.setattr("httpx.AsyncClient", lambda *args, **kwargs: client)
    adapter = AnthropicMessagesAdapter("secret", "https://anthropic.example", "claude-native")
    events = [event async for event in adapter.stream_agent(
        [{"role": "system", "content": "system"}, {"role": "user", "content": "question"}],
        [{"type": "function", "function": {"name": "search_knowledge", "description": "read", "parameters": {"type": "object"}}}],
    )]
    assert [event["type"] for event in events] == ["text", "tool_call", "tool_call", "stop", "usage"]
    assert events[1]["name"] == "search_knowledge"
    assert client.payload["tools"][0]["name"] == "search_knowledge"
    assert "secret" not in json.dumps(client.payload)
