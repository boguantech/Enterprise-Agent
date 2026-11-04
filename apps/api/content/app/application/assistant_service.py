from __future__ import annotations

import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.ai import get_ai_adapter
from app.application.assistant_roles import DEFAULT_ASSISTANT_ROLE_ID, get_assistant_role
from app.application.pi_runtime_client import stream_pi_turn
from app.application.memory_service import (
    accept_memory as accept_memory_entry,
    list_memories_by_scope,
    list_memories_for_offer,
    reject_memory as reject_memory_entry,
    render_memories_block,
    update_memory as update_memory_entry,
)
from app.exceptions import NotFoundError
from app.models.memory_entry import MemoryEntry
from app.models.assistant_message import AssistantMessage
from app.models.assistant_thread import AssistantThread
from app.models.offer import Offer
from app.observability import current_traceparent, export_trace_event, normalize_traceparent
from app.config import settings

logger = logging.getLogger(__name__)

DEFAULT_CONTEXT_WINDOW_TOKENS = 200000
RECENT_MESSAGE_LIMIT = 18
COMPRESSION_KEEP_MESSAGES = 12
THINK_OPEN_TAG = "<think>"
THINK_CLOSE_TAG = "</think>"


class AssistantService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_threads(
        self,
        *,
        workspace_id: uuid.UUID,
        status: str = "active",
        limit: int = 50,
    ) -> list[AssistantThread]:
        stmt = (
            select(AssistantThread)
            .where(AssistantThread.workspace_id == workspace_id)
            .order_by(AssistantThread.last_message_at.desc().nullslast(), AssistantThread.created_at.desc())
            .limit(max(1, min(limit, 100)))
        )
        if status != "all":
            stmt = stmt.where(AssistantThread.status == status)
        return list((await self.session.execute(stmt)).scalars().all())

    async def create_thread(
        self,
        *,
        workspace_id: uuid.UUID,
        title: str | None,
        focus_offer_id: uuid.UUID | None,
        created_by_user_id: uuid.UUID | None,
        role_id: str | None = None,
    ) -> AssistantThread:
        if focus_offer_id is not None:
            await self._ensure_offer_in_workspace(focus_offer_id, workspace_id)
        role = get_assistant_role(role_id)
        thread = AssistantThread(
            workspace_id=workspace_id,
            focus_offer_id=focus_offer_id,
            role_id=role.id,
            title=(title or "新对话").strip()[:255],
            status="active",
            channel="webui",
            context_window_tokens=DEFAULT_CONTEXT_WINDOW_TOKENS,
            created_by_user_id=created_by_user_id,
        )
        self.session.add(thread)
        await self.session.flush()
        await self.session.refresh(thread)
        return thread

    async def get_thread(self, *, thread_id: uuid.UUID, workspace_id: uuid.UUID) -> AssistantThread:
        thread = await self.session.get(AssistantThread, thread_id)
        if thread is None or thread.workspace_id != workspace_id:
            raise NotFoundError("AssistantThread", str(thread_id))
        return thread

    async def update_thread(
        self,
        *,
        thread_id: uuid.UUID,
        workspace_id: uuid.UUID,
        title: str | None = None,
        focus_offer_id: uuid.UUID | None = None,
        focus_offer_id_provided: bool = False,
        role_id: str | None = None,
        status: str | None = None,
    ) -> AssistantThread:
        thread = await self.get_thread(thread_id=thread_id, workspace_id=workspace_id)
        if title is not None:
            thread.title = title.strip()[:255]
        if focus_offer_id_provided:
            if focus_offer_id is not None:
                await self._ensure_offer_in_workspace(focus_offer_id, workspace_id)
            thread.focus_offer_id = focus_offer_id
        if role_id is not None:
            thread.role_id = get_assistant_role(role_id).id
        if status is not None:
            if status not in ("active", "archived"):
                raise ValueError("status must be active or archived")
            thread.status = status
            thread.archived_at = datetime.now(timezone.utc) if status == "archived" else None
        await self.session.flush()
        await self.session.refresh(thread)
        return thread

    async def delete_thread(self, *, thread_id: uuid.UUID, workspace_id: uuid.UUID) -> None:
        thread = await self.get_thread(thread_id=thread_id, workspace_id=workspace_id)
        await self.session.execute(delete(AssistantMessage).where(AssistantMessage.thread_id == thread.id))
        await self.session.delete(thread)
        await self.session.flush()

    async def list_messages(
        self,
        *,
        thread_id: uuid.UUID,
        workspace_id: uuid.UUID,
        limit: int = 100,
    ) -> list[AssistantMessage]:
        await self.get_thread(thread_id=thread_id, workspace_id=workspace_id)
        rows = (
            await self.session.execute(
                select(AssistantMessage)
                .where(AssistantMessage.thread_id == thread_id)
                .order_by(AssistantMessage.sequence.desc())
                .limit(max(1, min(limit, 300)))
            )
        ).scalars().all()
        return list(reversed(rows))

    async def list_memories(
        self,
        *,
        workspace_id: uuid.UUID,
        status: str = "accepted",
        limit: int = 100,
    ) -> list[MemoryEntry]:
        stmt = (
            select(MemoryEntry)
            .where(MemoryEntry.workspace_id == workspace_id)
            .order_by(MemoryEntry.updated_at.desc())
            .limit(max(1, min(limit, 200)))
        )
        if status != "all":
            stmt = stmt.where(MemoryEntry.status == status)
            if status == "accepted":
                stmt = stmt.where(MemoryEntry.is_active.is_(True))
        else:
            # Runtime-safe default for the management projection: rejected and
            # inactive accepted rows remain inspectable only when explicitly
            # requested by status, never injected into prompts.
            stmt = stmt.where(
                (MemoryEntry.status != "accepted") | MemoryEntry.is_active.is_(True)
            )
        return list((await self.session.execute(stmt)).scalars().all())

    async def accept_memory(
        self,
        *,
        memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID | None,
        content: str | None = None,
        override_memory_id: uuid.UUID | None = None,
    ) -> MemoryEntry:
        # Keep the service seam usable by lightweight contract tests that
        # provide an in-memory session double; production delegates to the
        # canonical memory service below.
        if not hasattr(self.session, "get"):
            entry = await self._get_memory(memory_id, workspace_id)
            if content is not None:
                entry.content = content
            entry.status = "accepted"
            entry.is_active = True
            entry.accepted_by_user_id = user_id
            entry.accepted_at = datetime.now(timezone.utc)
            entry.rejected_by_user_id = None
            entry.rejected_at = None
            await self.session.flush()
            await self.session.refresh(entry)
            return entry
        return await accept_memory_entry(
            self.session,
            memory_id=memory_id,
            workspace_id=workspace_id,
            user_id=user_id,
            content=content,
            override_memory_id=override_memory_id,
        )

    async def reject_memory(
        self,
        *,
        memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID | None,
    ) -> MemoryEntry:
        if not hasattr(self.session, "get"):
            entry = await self._get_memory(memory_id, workspace_id)
            entry.status = "rejected"
            entry.is_active = False
            entry.rejected_by_user_id = user_id
            entry.rejected_at = datetime.now(timezone.utc)
            await self.session.flush()
            await self.session.refresh(entry)
            return entry
        return await reject_memory_entry(
            self.session,
            memory_id=memory_id,
            workspace_id=workspace_id,
            user_id=user_id,
        )

    async def update_memory(
        self,
        *,
        memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        content: str | None = None,
        status: str | None = None,
        user_id: uuid.UUID | None = None,
        surface: str | None = None,
        is_active: bool | None = None,
        override_memory_id: uuid.UUID | None = None,
    ) -> MemoryEntry:
        if status == "accepted":
            return await accept_memory_entry(self.session, memory_id=memory_id, workspace_id=workspace_id, user_id=user_id, content=content)
        if status == "rejected":
            return await reject_memory_entry(self.session, memory_id=memory_id, workspace_id=workspace_id, user_id=user_id)
        return await update_memory_entry(
            self.session,
            memory_id,
            content=content,
            surface=surface,
            is_active=is_active if is_active is not None else (False if status == "candidate" else None),
            override_memory_id=override_memory_id,
        )

    async def stream_reply(
        self,
        *,
        thread_id: uuid.UUID,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID | None,
        message: str,
        focus_offer_id: uuid.UUID | None = None,
        role_id: str | None = None,
        config_id: str | None = None,
        model_override: str | None = None,
        traceparent: str | None = None,
    ) -> AsyncIterator[str]:
        request_started = time.monotonic()
        await export_trace_event(
            traceparent,
            {"span": "assistant.request", "component": "python-api", "status": "started"},
            endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT or None,
        )
        if user_id is None:
            # Check before touching the thread or message rows. API routes also
            # enforce this, but the service boundary must remain side-effect free
            # when called directly by a worker or integration test.
            raise PermissionError("Assistant requires an authenticated Content administrator")
        thread = await self.get_thread(thread_id=thread_id, workspace_id=workspace_id)
        if thread.status == "archived":
            raise ValueError("Archived threads cannot receive new messages")
        if focus_offer_id is not None:
            await self._ensure_offer_in_workspace(focus_offer_id, workspace_id)
            thread.focus_offer_id = focus_offer_id
        if role_id is not None:
            thread.role_id = get_assistant_role(role_id).id

        user_msg = await self._add_message(
            workspace_id=workspace_id,
            thread_id=thread.id,
            role="user",
            content=message.strip(),
        )
        if thread.title == "新对话":
            thread.title = _title_from_message(message)
        thread.last_message_at = datetime.now(timezone.utc)
        thread.last_message_preview = message.strip()[:240]
        await self.session.flush()

        adapter = await get_ai_adapter(self.session, scene_key="assistant", config_id=config_id, model_override=model_override)
        await self._maybe_compress_thread(thread, adapter)
        history = await self._recent_dialogue(thread.id)
        if thread.focus_offer_id is not None:
            applicable_memories = await list_memories_for_offer(
                self.session,
                offer_id=thread.focus_offer_id,
                surface="assistant",
                active_only=True,
            )
        else:
            applicable_memories = await list_memories_by_scope(
                self.session,
                workspace_id=workspace_id,
                scope_type="workspace",
                scope_id=workspace_id,
                surface="assistant",
                active_only=True,
                status="accepted",
            )
        system_prompt = (
            get_assistant_role(thread.role_id).body
            + render_memories_block(applicable_memories)
            + "\n\n输出规范：使用规范 Markdown；强调标记只包文字，标点置于标记外，标记与相邻正文之间留空白；代码示例保留原样。"
        )
        if thread.focus_offer_id is not None:
            system_prompt += (
                "\n\n当前对话聚焦商品 "
                + str(thread.focus_offer_id)
                + "。检索知识、读取商品上下文时必须把 offer_id 设为该商品；"
                "不要引用其他商品的知识或素材，除非用户明确要求扩大范围。"
            )
        messages = [{"role": "system", "content": system_prompt}, *[
            {"role": item.role if item.role in {"user", "assistant", "tool"} else "user", "content": item.content}
            for item in history
        ]]
        if not history or history[-1].content != message.strip():
            messages.append({"role": "user", "content": message.strip()})
        stream_state = _new_assistant_stream_state()
        pending_actions: list[dict[str, Any]] = []
        trace_token = current_traceparent.set(normalize_traceparent(traceparent))
        try:
            async for event in stream_pi_turn(
                messages=messages,
                actor_id=user_id,
                workspace_id=workspace_id,
                thread_id=thread.id,
                traceparent=traceparent,
                config_id=getattr(adapter, "config_id", None) or config_id,
                model_override=getattr(adapter, "model", None) or model_override,
            ):
                event_type = event.get("type")
                if event_type == "text":
                    for kind, payload in _consume_assistant_stream_token(stream_state, str(event.get("text") or "")):
                        yield _sse(kind, payload)
                elif event_type == "thinking":
                    yield _sse("thinking", str(event.get("text") or ""))
                elif event_type == "tool_start":
                    yield _sse("tool_start", {"name": event.get("name"), "id": event.get("id")})
                elif event_type == "tool_end":
                    tool_name = str(event.get("name") or "tool")
                    payload = event.get("result")
                    await self._add_message(
                        workspace_id=workspace_id,
                        thread_id=thread.id,
                        role="tool",
                        content=json.dumps(payload, ensure_ascii=False, default=str)[:12000],
                        metadata_json={"tool_name": tool_name, "payload": payload},
                    )
                    # The browser only needs lifecycle state. Full MCP output
                    # remains server-side and must not be copied into the DOM.
                    yield _sse("tool_end", {"name": event.get("name"), "status": "completed"})
                elif event_type == "action_required":
                    action = dict(event.get("action") or {})
                    action.setdefault("status", "pending")
                    if traceparent:
                        action["traceparent"] = traceparent
                    pending_actions.append(action)
                    # Confirmation arguments and trace context stay in message
                    # metadata. The live browser event uses the same safe
                    # projection as the persisted response schema.
                    yield _sse("action_required", {
                        "id": action.get("id"),
                        "tool_name": action.get("tool_name"),
                        "summary": action.get("summary"),
                        "status": action.get("status"),
                    })
                elif event_type == "error":
                    raise RuntimeError(str(event.get("message") or "PI runtime failed"))
            for event_type, payload in _finish_assistant_stream(stream_state):
                yield _sse(event_type, payload)
        except Exception as exc:
            logger.exception("assistant stream failed")
            await export_trace_event(
                traceparent,
                {"span": "assistant.request", "component": "python-api", "status": "error", "duration_ms": round((time.monotonic() - request_started) * 1000, 3), "error_code": exc.__class__.__name__},
                endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT or None,
            )
            yield _sse("error", {"message": _safe_action_error(exc)})
            current_traceparent.reset(trace_token)
            return

        answer = stream_state["answer"].strip()
        answer = answer.strip() or "我没有生成有效回复，请稍后重试。"
        assistant_msg = await self._add_message(
            workspace_id=workspace_id,
            thread_id=thread.id,
            role="assistant",
            content=answer,
            metadata_json={"pending_actions": pending_actions} if pending_actions else None,
        )
        thread.last_message_at = datetime.now(timezone.utc)
        thread.last_message_preview = answer[:240]
        await self.session.flush()
        await self.session.commit()
        yield _sse("answer_done", {"message_id": str(assistant_msg.id)})

        yield _sse("done", {"message_id": str(assistant_msg.id)})
        await export_trace_event(
            traceparent,
            {"span": "assistant.request", "component": "python-api", "status": "ok", "duration_ms": round((time.monotonic() - request_started) * 1000, 3)},
            endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT or None,
        )
        current_traceparent.reset(trace_token)

    async def confirm_action(
        self,
        *,
        message_id: uuid.UUID,
        action_id: str,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> AssistantMessage:
        """Execute one pending action through the shared handler spine.

        The message metadata is the only action state. We commit the
        ``executing`` transition before calling a domain service so a second
        request cannot pass the pending check and duplicate the write.
        """
        message = await self._get_message_for_update(message_id, workspace_id)
        metadata = dict(message.metadata_json or {})
        # Copy every JSON object before mutation. Mutating a nested dict that
        # is still shared with the ORM-loaded JSON value is invisible to
        # SQLAlchemy's change detection and can leave an action pending.
        actions = [dict(item) for item in (metadata.get("pending_actions") or [])]
        action = next((item for item in actions if str(item.get("id")) == action_id), None)
        if action is None:
            raise NotFoundError("AssistantAction", action_id)
        if action.get("status") != "pending":
            raise ValueError("Action is no longer pending")
        action["status"] = "executing"
        metadata["pending_actions"] = actions
        message.metadata_json = metadata
        await self.session.commit()

        terminal_actions = [dict(item) for item in actions]
        terminal_action = next(item for item in terminal_actions if str(item.get("id")) == action_id)

        from app.application.app_runtime import run_shared_tool
        trace_token = current_traceparent.set(normalize_traceparent(action.get("traceparent")))
        try:
            result = await run_shared_tool(
                str(action.get("tool_name") or ""),
                args=dict(action.get("args") or {}),
                workspace_id=workspace_id,
                session_factory=_session_factory_for_action,
                user_id=user_id,
                source_thread_id=message.thread_id,
                source_message_id=message.id,
            )
            terminal_action["status"] = "executed"
            terminal_action["result"] = result.payload
            terminal_action["summary"] = result.label
        except Exception as exc:
            terminal_action["status"] = "failed"
            terminal_action["error"] = _safe_action_error(exc)
        finally:
            current_traceparent.reset(trace_token)
        # The executing transition was committed before the handler call.
        # Assign a wholly new JSON tree so the terminal transition is dirty
        # against the refreshed ORM value and cannot remain stuck executing.
        message.metadata_json = {
            **metadata,
            "pending_actions": terminal_actions,
        }
        await self.session.commit()
        await self.session.refresh(message)
        return message

    async def cancel_action(self, *, message_id: uuid.UUID, action_id: str, workspace_id: uuid.UUID) -> AssistantMessage:
        message = await self._get_message_for_update(message_id, workspace_id)
        metadata = dict(message.metadata_json or {})
        actions = [dict(item) for item in (metadata.get("pending_actions") or [])]
        action = next((item for item in actions if str(item.get("id")) == action_id), None)
        if action is None:
            raise NotFoundError("AssistantAction", action_id)
        if action.get("status") != "pending":
            raise ValueError("Action is no longer pending")
        action["status"] = "cancelled"
        metadata["pending_actions"] = actions
        message.metadata_json = metadata
        await self.session.commit()
        await self.session.refresh(message)
        return message

    async def _get_message(self, message_id: uuid.UUID, workspace_id: uuid.UUID) -> AssistantMessage:
        message = await self.session.get(AssistantMessage, message_id)
        if message is None or message.workspace_id != workspace_id:
            raise NotFoundError("AssistantMessage", str(message_id))
        return message

    async def _get_message_for_update(self, message_id: uuid.UUID, workspace_id: uuid.UUID) -> AssistantMessage:
        message = (
            await self.session.execute(
                select(AssistantMessage)
                .where(
                    AssistantMessage.id == message_id,
                    AssistantMessage.workspace_id == workspace_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if message is None:
            raise NotFoundError("AssistantMessage", str(message_id))
        return message

    async def _get_memory(self, memory_id: uuid.UUID, workspace_id: uuid.UUID) -> MemoryEntry:
        memory = await self.session.get(MemoryEntry, memory_id)
        if memory is None or memory.workspace_id != workspace_id:
            raise NotFoundError("MemoryEntry", str(memory_id))
        return memory

    async def _recent_dialogue(self, thread_id: uuid.UUID) -> list[AssistantMessage]:
        rows = (
            await self.session.execute(
                select(AssistantMessage)
                .where(
                    AssistantMessage.thread_id == thread_id,
                    AssistantMessage.role.in_(["user", "assistant"]),
                )
                .order_by(AssistantMessage.sequence.desc())
                .limit(RECENT_MESSAGE_LIMIT)
            )
        ).scalars().all()
        return list(reversed(rows))

    async def _maybe_compress_thread(self, thread: AssistantThread, adapter: Any) -> None:
        rows = (
            await self.session.execute(
                select(AssistantMessage)
                .where(AssistantMessage.thread_id == thread.id)
                .order_by(AssistantMessage.sequence.asc())
            )
        ).scalars().all()
        total = sum(_estimate_tokens(msg.content) for msg in rows)
        if total <= (thread.context_window_tokens or DEFAULT_CONTEXT_WINDOW_TOKENS):
            return
        older = rows[:-COMPRESSION_KEEP_MESSAGES]
        if not older:
            return
        transcript = "\n".join(f"{m.role}: {m.content[:3000]}" for m in older)
        prompt = (
            "请把以下对话压缩成可继续对话使用的长期线程摘要，保留明确事实、偏好、已完成决策、未解决问题。"
            "不要添加原文没有的信息。\n\n"
            f"已有摘要:\n{thread.context_summary or '无'}\n\n"
            f"待压缩对话:\n{transcript}"
        )
        try:
            if hasattr(adapter, "_chat"):
                summary = await adapter._chat(  # type: ignore[attr-defined]
                    "你是严谨的对话上下文压缩器。",
                    prompt,
                    temperature=0.2,
                    max_tokens=4096,
                )
            else:
                summary = (thread.context_summary or "") + "\n" + transcript[-12000:]
            thread.context_summary = summary.strip()[:24000]
            await self.session.flush()
        except Exception:
            logger.warning("assistant context compression failed", exc_info=True)

    async def _add_message(
        self,
        *,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        role: str,
        content: str,
        metadata_json: dict[str, Any] | None = None,
    ) -> AssistantMessage:
        seq = (
            await self.session.execute(
                select(func.max(AssistantMessage.sequence)).where(AssistantMessage.thread_id == thread_id)
            )
        ).scalar_one_or_none()
        msg = AssistantMessage(
            workspace_id=workspace_id,
            thread_id=thread_id,
            sequence=int(seq or 0) + 1,
            role=role,
            content=content,
            metadata_json=metadata_json,
        )
        self.session.add(msg)
        await self.session.flush()
        return msg

    async def _ensure_offer_in_workspace(self, offer_id: uuid.UUID, workspace_id: uuid.UUID) -> Offer:
        offer = await self.session.get(Offer, offer_id)
        if offer is None:
            raise NotFoundError("Offer", str(offer_id))
        if offer.workspace_id != workspace_id:
            raise ValueError("Offer is not accessible for this workspace")
        return offer


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _session_factory_for_action():
    from app.database import async_session_factory

    return async_session_factory()


def _safe_action_error(exc: Exception) -> str:
    # Keep provider credentials, cookies and raw tool arguments out of the
    # durable message metadata and browser response.
    code = getattr(exc, "code", None)
    return str(code or exc.__class__.__name__)[:120]


def _new_assistant_stream_state() -> dict[str, Any]:
    return {
        "mode": "answer",
        "tag_buffer": "",
        "answer": "",
        "thinking": "",
        "thinking_done_sent": False,
    }


def _consume_assistant_stream_token(state: dict[str, Any], token: str) -> list[tuple[str, Any]]:
    events: list[tuple[str, Any]] = []
    for ch in token or "":
        if state["tag_buffer"] or ch == "<":
            state["tag_buffer"] += ch
            target = THINK_OPEN_TAG if state["mode"] == "answer" else THINK_CLOSE_TAG
            if target.startswith(state["tag_buffer"]):
                if state["tag_buffer"] == target:
                    state["tag_buffer"] = ""
                    if state["mode"] == "answer":
                        state["mode"] = "thinking"
                    else:
                        state["mode"] = "answer"
                        if not state["thinking_done_sent"]:
                            events.append(("thinking_done", {}))
                            state["thinking_done_sent"] = True
                continue

            _append_assistant_stream_text(state, events, state["tag_buffer"])
            state["tag_buffer"] = ""
            continue

        _append_assistant_stream_text(state, events, ch)
    return events


def _finish_assistant_stream(state: dict[str, Any]) -> list[tuple[str, Any]]:
    events: list[tuple[str, Any]] = []
    if state["tag_buffer"]:
        _append_assistant_stream_text(state, events, state["tag_buffer"])
        state["tag_buffer"] = ""
    if state["mode"] == "thinking" and not state["thinking_done_sent"]:
        events.append(("thinking_done", {}))
        state["thinking_done_sent"] = True
        state["mode"] = "answer"
    return events


def _append_assistant_stream_text(
    state: dict[str, Any],
    events: list[tuple[str, Any]],
    text: str,
) -> None:
    if not text:
        return
    event_type = "thinking" if state["mode"] == "thinking" else "token"
    if state["mode"] == "thinking":
        state["thinking"] += text
    else:
        state["answer"] += text
    if events and events[-1][0] == event_type:
        events[-1] = (event_type, str(events[-1][1]) + text)
    else:
        events.append((event_type, text))


def _estimate_tokens(text: str) -> int:
    return max(1, len(text or "") // 4)


def _title_from_message(message: str) -> str:
    title = re.sub(r"\s+", " ", message.strip())[:32]
    return title or "新对话"
