from __future__ import annotations

import json
import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError
from app.observability import current_traceparent, trace_span

SessionFactory = Callable[[], Any]
AppHandler = Callable[["AppRunRequest", SessionFactory], Awaitable[str]]
_APP_ACTIONS: dict[tuple[str, str], AppHandler] = {}


@dataclass(frozen=True)
class AppRunRequest:
    app_id: str
    action: str
    offer_id: str
    strategy_unit_id: str | None = None
    language: str = "zh-CN"
    config_id: str | None = None
    question: str = ""
    style_id: str = "professional"
    topic: str = ""
    goal: str = "reach_growth"
    tone: str = ""
    word_count: int | None = None
    cta: str = ""
    industry: str = ""
    reference: str = ""
    extra_req: str = ""
    platform_id: str | None = None
    persona_id: str | None = None
    structure_id: str | None = None
    goal_id: str | None = None
    topic_plan_id: str | None = None
    external_context_text: str | None = None
    external_context_url: str | None = None
    workspace_id: str | None = None
    user_id: str | None = None
    source_thread_id: str | None = None
    source_message_id: str | None = None
    memory_type: str | None = None
    surface: str | None = None
    content: str | None = None
    args: dict[str, Any] | None = None


def register_app_action(app_id: str, action: str) -> Callable[[AppHandler], AppHandler]:
    def _decorator(handler: AppHandler) -> AppHandler:
        _APP_ACTIONS[(app_id, action)] = handler
        return handler

    return _decorator


async def run_openlucid_app(req: AppRunRequest, session_factory: SessionFactory) -> str:
    handler = _APP_ACTIONS.get((req.app_id, req.action))
    if handler is None:
        actions = sorted(action for app_id, action in _APP_ACTIONS if app_id == req.app_id)
        if actions:
            raise AppError(
                "UNKNOWN_ACTION",
                f"Unknown action '{req.action}' for {req.app_id}. Available: {', '.join(actions)}",
                400,
            )
        available = sorted({app_id for app_id, _ in _APP_ACTIONS})
        raise AppError("UNKNOWN_APP", f"Unknown app_id '{req.app_id}'. Available: {available}", 400)
    return await handler(req, session_factory)


@dataclass(frozen=True)
class SharedToolResult:
    """Transport-neutral result shared by MCP and Assistant confirmation."""

    name: str
    label: str
    content: str
    payload: dict[str, Any]


def list_shared_assistant_tools() -> list[dict[str, Any]]:
    """Return the stable, policy-visible Assistant tool catalogue."""
    return [
        {
            "name": "get_offer_context_summary",
            "description": "Load workspace and offer context without exposing secrets.",
            "inputSchema": {"type": "object", "properties": {"offer_id": {"type": "string", "format": "uuid"}}, "required": ["offer_id"]},
        },
        {
            "name": "search_knowledge",
            "description": "Search Workspace/Offer knowledge items.",
            "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "offer_id": {"type": "string"}, "limit": {"type": "integer", "maximum": 20}}},
        },
        {
            "name": "list_memories",
            "description": "List accepted active memories for the authorized Workspace.",
            "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "maximum": 50}}},
        },
        {
            "name": "list_oransim_results",
            "description": "Read existing Oransim prediction results; never creates a simulation.",
            "inputSchema": {"type": "object", "properties": {"offer_id": {"type": "string"}, "limit": {"type": "integer", "maximum": 20}}},
        },
        {
            "name": "propose_memory_candidate",
            "description": "Propose a rule, preference, or prohibition; it remains inactive until accepted.",
            "inputSchema": {"type": "object", "properties": {"content": {"type": "string"}, "memory_type": {"type": "string", "enum": ["rule", "preference", "prohibition"]}, "scope_type": {"type": "string", "enum": ["workspace", "offer"]}, "scope_id": {"type": "string"}, "surface": {"type": "string", "enum": ["all", "assistant", "topic", "article", "script", "image"]}}, "required": ["content", "memory_type", "scope_type", "scope_id"]},
        },
        {
            "name": "run_app",
            "description": "Generate a topic, script, or content draft through the existing app handler.",
            "inputSchema": {"type": "object", "properties": {"app_id": {"type": "string"}, "action": {"type": "string"}, "offer_id": {"type": "string"}}, "required": ["app_id", "action", "offer_id"]},
        },
        {
            "name": "generate_image",
            "description": "Create an image job through the existing Image service.",
            "inputSchema": {"type": "object", "properties": {"offer_id": {"type": "string"}, "creation_id": {"type": "string", "format": "uuid"}, "prompt": {"type": "string"}}, "required": ["offer_id", "prompt"]},
        },
    ]


async def run_shared_tool(
    name: str,
    *,
    args: dict[str, Any] | None,
    workspace_id: uuid.UUID,
    session_factory: SessionFactory,
    user_id: uuid.UUID | None = None,
    source_thread_id: uuid.UUID | None = None,
    source_message_id: uuid.UUID | None = None,
) -> SharedToolResult:
    """Execute one Assistant/MCP shared handler without an internal HTTP hop."""
    async with trace_span(
        current_traceparent.get(),
        "handler",
        component="python-domain",
        tool_name=name,
    ):
        return await _run_shared_tool(
            name,
            args=args,
            workspace_id=workspace_id,
            session_factory=session_factory,
            user_id=user_id,
            source_thread_id=source_thread_id,
            source_message_id=source_message_id,
        )


async def _run_shared_tool(
    name: str,
    *,
    args: dict[str, Any] | None,
    workspace_id: uuid.UUID,
    session_factory: SessionFactory,
    user_id: uuid.UUID | None = None,
    source_thread_id: uuid.UUID | None = None,
    source_message_id: uuid.UUID | None = None,
) -> SharedToolResult:
    values = dict(args or {})
    if name == "get_offer_context_summary":
        return await _shared_offer_context(session_factory, workspace_id, values)
    if name == "search_knowledge":
        return await _shared_search_knowledge(session_factory, workspace_id, values)
    if name == "list_memories":
        return await _shared_list_memories(session_factory, workspace_id, values)
    if name == "list_oransim_results":
        return await _shared_list_oransim_results(session_factory, workspace_id, values)
    if name == "propose_memory_candidate":
        return await _shared_propose_memory(session_factory, workspace_id, values, user_id, source_thread_id, source_message_id)
    if name == "run_app":
        for reserved in ("workspace_id", "user_id", "source_thread_id", "source_message_id"):
            values.pop(reserved, None)
        # topic_studio's published app config calls this input ``count`` while
        # the existing shared run_app contract historically carries it through
        # ``word_count``. Normalize at the one shared boundary so MCP and
        # Assistant confirmation both continue to use TopicPlanService.
        if "count" in values and "word_count" not in values:
            values["word_count"] = values.pop("count")
        # Resolve and validate the offer before entering any domain service.
        # The model is never allowed to widen the principal's workspace by
        # passing a different workspace_id in tool arguments.
        if values.get("offer_id"):
            async with session_factory() as scope_session:
                from app.models.offer import Offer

                offer = await scope_session.get(Offer, _parse_uuid(values["offer_id"], "offer_id"))
                if offer is None or offer.workspace_id != workspace_id:
                    raise AppError("FORBIDDEN", "Offer is not accessible for this workspace", 403)
        if values.get("workspace_id") and uuid.UUID(str(values["workspace_id"])) != workspace_id:
            raise AppError("FORBIDDEN", "Workspace scope is not authorized", 403)
        req = AppRunRequest(workspace_id=str(workspace_id), user_id=str(user_id) if user_id else None, source_thread_id=str(source_thread_id) if source_thread_id else None, source_message_id=str(source_message_id) if source_message_id else None, **values)
        result = await run_openlucid_app(req, session_factory)
        return SharedToolResult(name, "执行内容应用", result, {"result": json.loads(result) if result else None})
    if name == "generate_image":
        return await _shared_generate_image(session_factory, workspace_id, values, user_id)
    raise AppError("UNKNOWN_TOOL", f"Unknown shared tool '{name}'", 400)


async def _shared_offer_context(session_factory: SessionFactory, workspace_id: uuid.UUID, args: dict[str, Any]) -> SharedToolResult:
    from app.application.context_service import ContextService
    from app.models.offer import Offer

    offer_id = _parse_uuid(args.get("offer_id"), "offer_id")
    async with session_factory() as session:
        offer = await session.get(Offer, offer_id)
        if offer is None or offer.workspace_id != workspace_id:
            raise AppError("FORBIDDEN", "Offer is not accessible for this workspace", 403)
        ctx = await ContextService(session).get_offer_context(offer_id)
    knowledge_by_type = dict(ctx.offer_knowledge.by_type)
    payload = {
        "workspace": {"id": str(ctx.workspace.id), "name": ctx.workspace.name, "default_locale": ctx.workspace.default_locale},
        "offer": {"id": str(offer.id), "name": offer.name, "description": offer.description, "positioning": offer.positioning, "offer_type": offer.offer_type, "locale": offer.locale},
        "knowledge_count": ctx.offer_knowledge.total,
        "knowledge_by_type": knowledge_by_type,
        "asset_count": ctx.offer_assets.total,
        "available_proof_assets": ctx.available_proof_assets,
    }
    content = (f"Workspace: {ctx.workspace.name}\nOffer: {offer.name}\n"
               f"Description: {offer.description or '-'}\n"
               f"Knowledge items: {ctx.offer_knowledge.total} {knowledge_by_type}\n"
               f"Assets: {ctx.offer_assets.total}, proof assets: {ctx.available_proof_assets}")
    return SharedToolResult("get_offer_context_summary", f"读取商品上下文: {offer.name}", content, payload)


async def _shared_search_knowledge(session_factory: SessionFactory, workspace_id: uuid.UUID, args: dict[str, Any]) -> SharedToolResult:
    from app.models.knowledge_item import KnowledgeItem
    from app.models.offer import Offer

    query = str(args.get("query") or "").strip().lower()
    limit = max(1, min(int(args.get("limit") or 8), 20))
    offer_id = _parse_uuid(args["offer_id"], "offer_id") if args.get("offer_id") else None
    async with session_factory() as session:
        if offer_id is not None:
            offer = await session.get(Offer, offer_id)
            if offer is None or offer.workspace_id != workspace_id:
                raise AppError("FORBIDDEN", "Offer is not accessible for this workspace", 403)
        clauses = [(KnowledgeItem.scope_type == "workspace") & (KnowledgeItem.scope_id == workspace_id)]
        if offer_id is not None:
            clauses.append((KnowledgeItem.scope_type == "offer") & (KnowledgeItem.scope_id == offer_id))
        from sqlalchemy import or_, select
        rows = list((await session.execute(select(KnowledgeItem).where(or_(*clauses)).order_by(KnowledgeItem.updated_at.desc()).limit(500))).scalars().all())
    def score(item: Any) -> int:
        haystack = f"{item.title or ''} {item.content_raw or ''}".lower()
        return sum(1 for token in re.findall(r"[\w\u4e00-\u9fff]+", query) if token in haystack)
    ranked = sorted(rows, key=score, reverse=True)[:limit]
    items = [{"id": str(item.id), "scope_type": item.scope_type, "scope_id": str(item.scope_id), "knowledge_type": item.knowledge_type, "title": item.title, "content_raw": item.content_raw or ""} for item in ranked]
    return SharedToolResult("search_knowledge", f"检索知识库: {query[:32] or '最近知识'}", "\n".join(f"- [{i['knowledge_type']}] {i['title']}: {i['content_raw'][:500]}" for i in items) or "No relevant knowledge items found.", {"items": items, "total": len(items)})


async def _shared_list_memories(session_factory: SessionFactory, workspace_id: uuid.UUID, args: dict[str, Any]) -> SharedToolResult:
    from app.application.memory_service import list_memories_by_scope
    async with session_factory() as session:
        rows = await list_memories_by_scope(session, workspace_id=workspace_id, active_only=True, status="accepted")
    limit = max(1, min(int(args.get("limit") or 20), 50))
    items = [{"id": str(item.id), "scope_type": item.scope_type, "scope_id": str(item.scope_id), "surface": item.surface, "content": item.content, "confidence": item.confidence, "updated_at": item.updated_at.isoformat()} for item in rows[:limit]]
    return SharedToolResult("list_memories", "读取长期记忆", "\n".join(f"- {item['content']}" for item in items) or "No confirmed active memories.", {"items": items, "total": len(items)})


async def _shared_list_oransim_results(session_factory: SessionFactory, workspace_id: uuid.UUID, args: dict[str, Any]) -> SharedToolResult:
    from app.models.strategy_simulation import StrategySimulationReview

    offer_id = _parse_uuid(args["offer_id"], "offer_id") if args.get("offer_id") else None
    limit = max(1, min(int(args.get("limit") or 10), 20))
    async with session_factory() as session:
        stmt = select(StrategySimulationReview).where(StrategySimulationReview.workspace_id == workspace_id)
        if offer_id is not None:
            stmt = stmt.where(StrategySimulationReview.offer_id == offer_id)
        rows = list((await session.execute(stmt.order_by(StrategySimulationReview.created_at.desc()).limit(limit))).scalars().all())
    items = [{"id": str(row.id), "offer_id": str(row.offer_id) if row.offer_id else None, "creation_id": str(row.creation_id), "status": row.status, "verdict": row.verdict, "risk_level": row.risk_level, "adjusted_score": row.adjusted_score, "review_summary": row.review_summary} for row in rows]
    return SharedToolResult("list_oransim_results", "读取既有仿真结果", json.dumps(items, ensure_ascii=False, default=str), {"items": items, "total": len(items)})


async def _shared_propose_memory(session_factory: SessionFactory, workspace_id: uuid.UUID, args: dict[str, Any], user_id: uuid.UUID | None, thread_id: uuid.UUID | None, message_id: uuid.UUID | None) -> SharedToolResult:
    from app.application.memory_service import propose_memory_candidate
    scope_type = str(args.get("scope_type") or "workspace")
    scope_id = uuid.UUID(str(args.get("scope_id") or workspace_id))
    if scope_type == "workspace" and scope_id != workspace_id:
        raise AppError("FORBIDDEN", "Memory scope is not authorized for this workspace", 403)
    if scope_type == "offer":
        from app.models.offer import Offer
        async with session_factory() as scope_session:
            offer = await scope_session.get(Offer, scope_id)
        if offer is None or offer.workspace_id != workspace_id:
            raise AppError("FORBIDDEN", "Memory scope is not authorized for this workspace", 403)
    async with session_factory() as session:
        entry, classification = await propose_memory_candidate(session, scope_type=scope_type, scope_id=scope_id, content=str(args.get("content") or ""), memory_type=str(args.get("memory_type") or "preference"), surface=str(args.get("surface") or "assistant"), created_by_user_id=user_id, source_thread_id=thread_id, source_message_id=message_id)
        if entry.workspace_id != workspace_id:
            raise AppError("FORBIDDEN", "Memory scope is not authorized for this workspace", 403)
        await session.commit()
        payload = {"id": str(entry.id), "status": entry.status, "classification": classification, "scope_type": entry.scope_type, "scope_id": str(entry.scope_id)}
    return SharedToolResult("propose_memory_candidate", "提出记忆候选", "候选已记录，接受后才会生效。", payload)


async def _shared_generate_image(session_factory: SessionFactory, workspace_id: uuid.UUID, args: dict[str, Any], user_id: uuid.UUID | None) -> SharedToolResult:
    # The image surface has several established request schemas. Keep this
    # tool deliberately narrow and delegate to the existing brief-job path;
    # provider, Asset and TaskRun persistence stay inside Image service.
    from app.application.image_service import create_brief_job, enqueue_article_cover_job
    from app.schemas.image_generation import ArticleCoverJobCreate, BriefJobCreate
    payload = dict(args)
    offer_id = _parse_uuid(payload.get("offer_id"), "offer_id")
    payload["offer_id"] = str(offer_id)
    payload["brief"] = str(payload.get("brief") or payload.get("prompt") or payload.get("description") or "")
    payload.pop("prompt", None)
    payload.pop("description", None)
    creation_id = payload.pop("creation_id", None)
    async with session_factory() as session:
        from app.models.creation import Creation
        from app.models.offer import Offer
        offer = await session.get(Offer, offer_id)
        if offer is None or offer.workspace_id != workspace_id:
            raise AppError("FORBIDDEN", "Offer is not accessible for this workspace", 403)
        if creation_id:
            creation_uuid = _parse_uuid(creation_id, "creation_id")
            creation = await session.get(Creation, creation_uuid)
            if creation is None or creation.offer_id != offer_id:
                raise AppError("FORBIDDEN", "Creation is not accessible for this workspace", 403)
            job = await enqueue_article_cover_job(
                session,
                creation_uuid,
                ArticleCoverJobCreate(brief=payload["brief"]),
            )
        else:
            job = await create_brief_job(
                session,
                BriefJobCreate.model_validate(payload),
                workspace_id=workspace_id,
            )
        await session.commit()
        result = job.model_dump(mode="json") if hasattr(job, "model_dump") else {"id": str(getattr(job, "id", ""))}
    return SharedToolResult("generate_image", "创建图片任务", "图片任务已创建，等待执行。", result)


def _serialize(obj: Any) -> str:
    if hasattr(obj, "model_dump"):
        data = obj.model_dump(mode="json")
    elif isinstance(obj, list):
        data = [item.model_dump(mode="json") if hasattr(item, "model_dump") else item for item in obj]
    else:
        data = obj
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


def _parse_uuid(value: Any, field_name: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise AppError("INVALID_ARGUMENT", f"{field_name} must be a UUID", 400) from exc


def _resolve_word_count(word_count: int | None, platform_id: str | None) -> int:
    if word_count is not None:
        return word_count
    if platform_id:
        from app.application.script_platforms import get_platform

        platform = get_platform(platform_id)
        if platform and platform.max_script_chars:
            raw = round(platform.max_script_chars * 0.6 / 50) * 50
            return max(50, min(5000, raw))
    return 150


def _offer_id(req: AppRunRequest) -> uuid.UUID:
    return uuid.UUID(req.offer_id)


def _strategy_unit_id(req: AppRunRequest) -> uuid.UUID | None:
    return uuid.UUID(req.strategy_unit_id) if req.strategy_unit_id else None


async def _run_script_generate(req: AppRunRequest, session: AsyncSession) -> str:
    from app.application.script_writer_service import (
        DEFAULT_SYSTEM_PROMPT_EN,
        DEFAULT_SYSTEM_PROMPT_ZH,
        ScriptWriterService,
    )
    from app.schemas.app import ScriptWriterRequest

    sys_prompt = DEFAULT_SYSTEM_PROMPT_EN if req.language.startswith("en") else DEFAULT_SYSTEM_PROMPT_ZH
    svc = ScriptWriterService(session)
    data = ScriptWriterRequest(
        offer_id=_offer_id(req),
        strategy_unit_id=_strategy_unit_id(req),
        system_prompt=sys_prompt,
        topic=req.topic,
        goal=req.goal,
        tone=req.tone or None,
        word_count=_resolve_word_count(req.word_count, req.platform_id),
        cta=req.cta or None,
        industry=req.industry or None,
        reference=req.reference or None,
        extra_req=req.extra_req or None,
        language=req.language,
        config_id=req.config_id,
        platform_id=req.platform_id,
        persona_id=req.persona_id,
        structure_id=req.structure_id,
        goal_id=req.goal_id,
        topic_plan_id=uuid.UUID(req.topic_plan_id) if req.topic_plan_id else None,
        external_context_text=req.external_context_text or None,
        external_context_url=req.external_context_url or None,
        source_app="mcp:external",
    )
    result = await svc.generate(data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@register_app_action("kb_qa", "ask")
async def _run_kb_qa_ask(req: AppRunRequest, session_factory: SessionFactory) -> str:
    from app.application.kb_qa_service import KBQAService
    from app.schemas.app import KBQAAskRequest

    async with session_factory() as session:
        svc = KBQAService(session)
        result = await svc.ask(
            KBQAAskRequest(
                offer_id=_offer_id(req),
                question=req.question,
                style_id=req.style_id,
                language=req.language,
                config_id=req.config_id,
            )
        )
        return _serialize(result)


@register_app_action("script_writer", "suggest_topic")
async def _run_script_writer_suggest_topic(req: AppRunRequest, session_factory: SessionFactory) -> str:
    from app.application.script_writer_service import ScriptWriterService

    async with session_factory() as session:
        svc = ScriptWriterService(session)
        topic_text = await svc.suggest_topic(
            offer_id=req.offer_id,
            strategy_unit_id=req.strategy_unit_id,
            goal=req.goal,
            language=req.language,
            config_id=req.config_id,
        )
        return json.dumps({"topic": topic_text}, ensure_ascii=False)


@register_app_action("script_writer", "generate")
async def _run_script_writer_generate(req: AppRunRequest, session_factory: SessionFactory) -> str:
    async with session_factory() as session:
        return await _run_script_generate(req, session)


@register_app_action("content_studio", "generate")
async def _run_content_studio_generate(req: AppRunRequest, session_factory: SessionFactory) -> str:
    async with session_factory() as session:
        return await _run_script_generate(req, session)


@register_app_action("topic_studio", "generate")
async def _run_topic_studio_generate(req: AppRunRequest, session_factory: SessionFactory) -> str:
    from app.application.topic_plan_service import TopicPlanService
    from app.schemas.topic_plan import TopicPlanGenerateRequest, TopicPlanResponse

    async with session_factory() as session:
        svc = TopicPlanService(session)
        data = TopicPlanGenerateRequest(
            offer_id=_offer_id(req),
            strategy_unit_id=_strategy_unit_id(req),
            count=req.word_count if (req.word_count is not None and req.word_count <= 20) else 5,
            language=req.language,
            config_id=req.config_id,
        )
        plans, thinking, hotspot = await svc.generate(data)
        await session.commit()
        serialized = [
            TopicPlanResponse.model_validate(plan, from_attributes=True).model_dump(mode="json")
            for plan in plans
        ]
        result: dict[str, Any] = {"plans": serialized, "thinking": thinking}
        if hotspot is not None:
            result["hotspot"] = hotspot.model_dump(mode="json", exclude_none=True)
        return json.dumps(result, ensure_ascii=False, indent=2, default=str)
