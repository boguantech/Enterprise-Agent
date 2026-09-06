from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.ai import (
    build_oransim_soft_constraint_block,
    build_script_direction_variants,
)
from app.application.context_service import ContextService
from app.application.script_writer_service import ScriptWriterService
from app.application.task_service import enqueue_task
from app.models.creation import Creation
from app.models.kol_profile import KOLProfile
from app.models.workspace import Workspace
from app.models.offer import Offer
from app.schemas.ai import (
    ScriptDirectionResponse,
    ScriptWriterBatchRequest,
    ScriptWriterBatchResponse,
    ScriptWriterVersionResponse,
)
from app.schemas.app import ScriptWriterRequest

logger = logging.getLogger(__name__)


class ScriptService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.context_service = ContextService(session)
        self.script_writer = ScriptWriterService(session)

    async def generate_versions(
        self,
        request: ScriptWriterBatchRequest,
    ) -> ScriptWriterBatchResponse:
        offer = await self.session.get(Offer, request.offer_id)
        if offer is None:
            raise ValueError("Offer not found")
        workspace = await self.session.get(Workspace, offer.workspace_id)
        own_brand = request.own_brand or (workspace.name if workspace else None) or offer.name

        context = await self.context_service.get_offer_context(request.offer_id)
        kol_profile = await self._load_kol_profile(request.kol_profile_id)
        batch_id = uuid.uuid4()
        kol_niche = (request.kol_niche or (kol_profile.niche if kol_profile else None) or "").strip() or None
        target_niches = request.target_niches or ([kol_niche] if kol_niche else None)
        effective_language = request.language or offer.locale or "zh-CN"

        directions = build_script_direction_variants(
            version_count=request.version_count,
            language=effective_language,
            selling_points=context.selling_points,
            scenarios=context.target_scenarios,
            audiences=context.target_audiences,
            topic=request.topic,
        )

        creations: list[ScriptWriterVersionResponse] = []
        for direction in directions:
            soft_constraints = build_oransim_soft_constraint_block(
                language=effective_language,
                platform_id=request.platform_id or "douyin",
                goal_id=request.goal_id or request.goal,
                hook_type=direction["hook_type"],
                selling_point_focus=direction["selling_point_focus"],
                scenario_focus=direction.get("scenario_focus"),
                audience_focus=direction.get("audience_focus"),
                kol_niche=kol_niche,
                target_niches=target_niches,
                category=request.category,
                own_brand=own_brand,
                competitors=request.competitors,
                version_index=direction["version_index"],
            )
            script_request = self._build_script_request(
                request=request,
                soft_constraints=soft_constraints,
                language=effective_language,
                direction=direction,
            )
            result = await self.script_writer.generate(script_request)
            creation_id_raw = result.get("creation_id")
            if not creation_id_raw:
                raise ValueError(
                    "ScriptWriter batch generation requires an active real LLM configuration; no Creation was persisted."
                )

            creation_id = uuid.UUID(str(creation_id_raw))
            await self._annotate_creation(
                creation_id=creation_id,
                batch_id=batch_id,
                script_body=result["script"],
                direction=direction,
            )
            task = await enqueue_task(
                self.session,
                task_type="predict.oransim",
                entity_type="creation",
                entity_id=creation_id,
                params=self._build_prediction_params(
                    request=request,
                    offer=offer,
                    own_brand=own_brand,
                    kol_niche=kol_niche,
                    target_niches=target_niches,
                ),
                unique_key=f"predict.oransim:{creation_id}",
                max_attempts=2,
            )
            await self._attach_prediction_task_id(creation_id=creation_id, task_id=task.id)
            await self.session.commit()

            creation = await self.session.get(Creation, creation_id)
            if creation is None:
                raise RuntimeError(f"Creation {creation_id} disappeared after generation")

            creations.append(
                ScriptWriterVersionResponse(
                    creation_id=creation.id,
                    version_index=direction["version_index"],
                    title=creation.title,
                    script=result["script"],
                    structured_content=creation.structured_content,
                    creative_direction=ScriptDirectionResponse(
                        version_index=direction["version_index"],
                        hook_type=direction["hook_type"],
                        hook_instruction=direction["hook_instruction"],
                        selling_point_focus=direction["selling_point_focus"],
                        scenario_focus=direction.get("scenario_focus"),
                        audience_focus=direction.get("audience_focus"),
                        prompt_soft_constraints=soft_constraints,
                    ),
                    prediction_task_id=task.id,
                )
            )

        return ScriptWriterBatchResponse(
            batch_id=batch_id,
            offer_id=request.offer_id,
            version_count=request.version_count,
            created_count=len(creations),
            creations=creations,
        )

    async def generate_versions_stream(
        self,
        request: ScriptWriterBatchRequest,
    ) -> AsyncIterator[str]:
        offer = await self.session.get(Offer, request.offer_id)
        if offer is None:
            raise ValueError("Offer not found")
        workspace = await self.session.get(Workspace, offer.workspace_id)
        own_brand = request.own_brand or (workspace.name if workspace else None) or offer.name

        context = await self.context_service.get_offer_context(request.offer_id)
        kol_profile = await self._load_kol_profile(request.kol_profile_id)
        batch_id = uuid.uuid4()
        kol_niche = (request.kol_niche or (kol_profile.niche if kol_profile else None) or "").strip() or None
        target_niches = request.target_niches or ([kol_niche] if kol_niche else None)
        effective_language = request.language or offer.locale or "zh-CN"
        directions = build_script_direction_variants(
            version_count=request.version_count,
            language=effective_language,
            selling_points=context.selling_points,
            scenarios=context.target_scenarios,
            audiences=context.target_audiences,
            topic=request.topic,
        )

        yield self._sse(
            "batch",
            {
                "batch_id": str(batch_id),
                "version_count": request.version_count,
                "offer_id": str(request.offer_id),
            },
        )

        creations: list[dict[str, Any]] = []
        for direction in directions:
            soft_constraints = build_oransim_soft_constraint_block(
                language=effective_language,
                platform_id=request.platform_id or "douyin",
                goal_id=request.goal_id or request.goal,
                hook_type=direction["hook_type"],
                selling_point_focus=direction["selling_point_focus"],
                scenario_focus=direction.get("scenario_focus"),
                audience_focus=direction.get("audience_focus"),
                kol_niche=kol_niche,
                target_niches=target_niches,
                category=request.category,
                own_brand=own_brand,
                competitors=request.competitors,
                version_index=direction["version_index"],
            )
            yield self._sse(
                "version_start",
                {
                    "version_index": direction["version_index"],
                    "hook_type": direction["hook_type"],
                    "selling_point_focus": direction["selling_point_focus"],
                },
            )
            script_request = self._build_script_request(
                request=request,
                soft_constraints=soft_constraints,
                language=effective_language,
                direction=direction,
            )
            result = await self.script_writer.generate(script_request)
            creation_id_raw = result.get("creation_id")
            if not creation_id_raw:
                raise ValueError(
                    "ScriptWriter batch generation requires an active real LLM configuration; no Creation was persisted."
                )

            creation_id = uuid.UUID(str(creation_id_raw))
            await self._annotate_creation(
                creation_id=creation_id,
                batch_id=batch_id,
                script_body=result["script"],
                direction=direction,
            )
            task = await enqueue_task(
                self.session,
                task_type="predict.oransim",
                entity_type="creation",
                entity_id=creation_id,
                params=self._build_prediction_params(
                    request=request,
                    offer=offer,
                    own_brand=own_brand,
                    kol_niche=kol_niche,
                    target_niches=target_niches,
                ),
                unique_key=f"predict.oransim:{creation_id}",
                max_attempts=2,
            )
            await self._attach_prediction_task_id(creation_id=creation_id, task_id=task.id)
            await self.session.commit()

            creation = await self.session.get(Creation, creation_id)
            if creation is None:
                raise RuntimeError(f"Creation {creation_id} disappeared after generation")
            event_payload = {
                "creation_id": str(creation.id),
                "version_index": direction["version_index"],
                "title": creation.title,
                "script": result["script"],
                "structured_content": creation.structured_content,
                "creative_direction": {
                    "version_index": direction["version_index"],
                    "hook_type": direction["hook_type"],
                    "hook_instruction": direction["hook_instruction"],
                    "selling_point_focus": direction["selling_point_focus"],
                    "scenario_focus": direction.get("scenario_focus"),
                    "audience_focus": direction.get("audience_focus"),
                    "prompt_soft_constraints": soft_constraints,
                },
                "prediction_task_id": str(task.id),
            }
            creations.append(event_payload)
            yield self._sse("version_done", event_payload)

        yield self._sse(
            "done",
            {
                "batch_id": str(batch_id),
                "offer_id": str(request.offer_id),
                "version_count": request.version_count,
                "created_count": len(creations),
                "creations": creations,
            },
        )

    async def _annotate_creation(
        self,
        *,
        creation_id: uuid.UUID,
        batch_id: uuid.UUID,
        script_body: str,
        direction: dict[str, Any],
    ) -> None:
        creation = await self.session.get(Creation, creation_id)
        if creation is None:
            raise ValueError(f"Creation {creation_id} not found")

        structured = dict(creation.structured_content or {})
        title_from_script = (script_body or "").strip().splitlines()[0].strip() if script_body else ""
        if title_from_script:
            creation.title = title_from_script[:120]
        structured["batch_id"] = str(batch_id)
        structured["script_body"] = script_body
        structured["creative_direction"] = {
            "version_index": direction["version_index"],
            "hook_type": direction["hook_type"],
            "hook_instruction": direction["hook_instruction"],
            "selling_point_focus": direction["selling_point_focus"],
            "scenario_focus": direction.get("scenario_focus"),
            "audience_focus": direction.get("audience_focus"),
        }
        creation.structured_content = structured
        await self.session.flush()

    async def _attach_prediction_task_id(self, *, creation_id: uuid.UUID, task_id: uuid.UUID) -> None:
        creation = await self.session.get(Creation, creation_id)
        if creation is None:
            raise ValueError(f"Creation {creation_id} not found")

        structured = dict(creation.structured_content or {})
        structured["prediction_task_id"] = str(task_id)
        creation.structured_content = structured
        await self.session.flush()

    async def _load_kol_profile(self, kol_profile_id: uuid.UUID | None) -> KOLProfile | None:
        if kol_profile_id is None:
            return None
        profile = await self.session.get(KOLProfile, kol_profile_id)
        if profile is None:
            raise ValueError("KOL profile not found")
        return profile

    def _build_prediction_params(
        self,
        *,
        request: ScriptWriterBatchRequest,
        offer: Offer,
        own_brand: str,
        kol_niche: str | None,
        target_niches: list[str] | None,
    ) -> dict[str, Any]:
        platform = request.platform_id or "douyin"
        platform_alloc = request.platform_alloc or {platform: 1.0}
        # Use Oransim defaults when the user didn't provide a value
        return {
            "platform": platform,
            "platform_alloc": platform_alloc,
            "total_budget": request.total_budget or 50000,
            "duration_sec": request.duration_sec or 15.0,
            "visual_style": request.visual_style or "bright",
            "music_mood": request.music_mood or "upbeat",
            "has_celeb": request.has_celeb or False,
            "kol_niche": kol_niche,
            "target_niches": target_niches,
            "category": request.category,
            "own_brand": own_brand,
            "competitors": request.competitors,
        }

    def _build_script_request(
        self,
        *,
        request: ScriptWriterBatchRequest,
        soft_constraints: str,
        language: str,
        direction: dict[str, Any],
    ) -> ScriptWriterRequest:
        extra_req_parts = [request.extra_req.strip()] if request.extra_req else []
        extra_req_parts.append(
            (
                f"请把这一版明确写成 {direction['hook_type']} 风格开头，并优先放大卖点：{direction['selling_point_focus']}。"
                if not language.startswith("en")
                else f"Write this version with a clear {direction['hook_type']} opening and prioritize the selling point: {direction['selling_point_focus']}."
            )
        )
        if direction.get("scenario_focus"):
            extra_req_parts.append(
                (
                    f"主要场景：{direction['scenario_focus']}。"
                    if not language.startswith("en")
                    else f"Primary scenario: {direction['scenario_focus']}."
                )
            )
        if direction.get("audience_focus"):
            extra_req_parts.append(
                (
                    f"主要人群：{direction['audience_focus']}。"
                    if not language.startswith("en")
                    else f"Primary audience: {direction['audience_focus']}."
                )
            )
        system_prompt_parts = [
            request.system_prompt.strip()
            if request.system_prompt
            else ""
        ]
        system_prompt_parts.append(soft_constraints)
        resolved_platform_id = request.platform_id or "douyin"
        return ScriptWriterRequest(
            offer_id=request.offer_id,
            strategy_unit_id=request.strategy_unit_id,
            system_prompt="\n\n".join(part for part in system_prompt_parts if part),
            topic=f"{request.topic}\n版本角度：{direction['hook_type']} / {direction['selling_point_focus']}".strip()
            if not language.startswith("en")
            else f"{request.topic}\nVersion angle: {direction['hook_type']} / {direction['selling_point_focus']}".strip(),
            goal=request.goal,
            tone=request.tone,
            word_count=request.word_count,
            cta=request.cta,
            industry=request.industry,
            reference=request.reference,
            extra_req="\n\n".join(part for part in extra_req_parts if part),
            language=language,
            config_id=request.config_id,
            model_override=request.model_override,
            external_context_text=request.external_context_text,
            external_context_url=request.external_context_url,
            platform_id=resolved_platform_id,
            persona_id=request.persona_id,
            goal_id=request.goal_id or request.goal,
            structure_id=request.structure_id,
            save_creation=True,
            source_app=request.source_app,
            topic_plan_id=request.topic_plan_id,
        )

    @staticmethod
    def _sse(event: str, payload: dict[str, Any]) -> str:
        return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
