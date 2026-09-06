import json
import logging
import uuid

from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.knowledge_service import KnowledgeService
from app.application.task_service import enqueue_offer_model_inference
from app.exceptions import ConflictError, NotFoundError
from app.infrastructure.offer_repo import OfferRepository
from app.infrastructure.workspace_repo import WorkspaceRepository
from app.models.asset import Asset
from app.models.brandkit import BrandKit
from app.models.creation import Creation
from app.models.knowledge_item import KnowledgeItem
from app.models.memory_entry import MemoryEntry
from app.models.offer import Offer
from app.models.task_run import TaskRun
from app.models.topic_plan import TopicPlan
from app.schemas.knowledge import KnowledgeItemCreate
from app.schemas.offer import OfferCreate, OfferUpdate

logger = logging.getLogger(__name__)


class OfferService:
    def __init__(self, session: AsyncSession):
        self.repo = OfferRepository(session)
        self.workspace_repo = WorkspaceRepository(session)
        self.session = session

    async def create(self, data: OfferCreate, *, offer_id: uuid.UUID | None = None) -> Offer:
        # NOTE: ``offer_model`` (the derived 6-class enum) is **not** inferred
        # synchronously here. Doing so used to add a 0.5–1s LLM round-trip on
        # every create, which the wizard pays end-to-end. We now schedule
        # ``infer_offer_model_in_background`` from the route handler via
        # FastAPI ``BackgroundTasks`` so the response returns as soon as the
        # row is persisted; the model column is back-filled within ~1s.
        workspace = await self.workspace_repo.get_by_id(data.workspace_id)
        if not workspace:
            raise NotFoundError("Workspace", str(data.workspace_id))
        values = data.model_dump()
        if offer_id is not None:
            values["id"] = offer_id
        offer = await self.repo.create(**values)
        return offer

    async def create_with_knowledge(
        self,
        *,
        command_id: uuid.UUID,
        offer_data: OfferCreate,
        knowledge_items: list[KnowledgeItemCreate],
    ) -> tuple[Offer, list[KnowledgeItem], bool]:
        """Persist the Offer wizard's core result as one idempotent transaction.

        ``command_id`` is also the Offer id. This gives response-loss retries a
        stable persisted identity without adding a second receipt table. The
        route owns the transaction boundary; this method never commits.
        """
        bind = self.session.get_bind()
        if bind.dialect.name == "postgresql":
            await self.session.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:command_key))"),
                {"command_key": f"content.offer-with-knowledge:{command_id}"},
            )

        existing = await self.repo.get_by_id(command_id)
        if existing is not None:
            existing_items, total = await KnowledgeService(self.session).list(
                scope_type="offer",
                scope_id=command_id,
                page=1,
                page_size=100,
            )
            if (
                existing.workspace_id != offer_data.workspace_id
                or self._canonical_offer(existing) != self._canonical_offer(offer_data)
                or total != len(knowledge_items)
                or self._canonical_knowledge(existing_items) != self._canonical_knowledge(knowledge_items)
            ):
                raise ConflictError("相同创建请求已用于不同的商品或知识内容")
            return existing, existing_items, True

        offer = await self.create(offer_data, offer_id=command_id)
        persisted_knowledge = await KnowledgeService(self.session).batch_create(knowledge_items)
        await enqueue_offer_model_inference(self.session, offer.id)
        return offer, persisted_knowledge, False

    @staticmethod
    def _canonical_offer(value: Offer | OfferCreate) -> str:
        fields = OfferCreate.model_fields
        if isinstance(value, OfferCreate):
            payload = value.model_dump(mode="json")
        else:
            payload = {
                field: getattr(value, field).value if hasattr(getattr(value, field), "value") else getattr(value, field)
                for field in fields
            }
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)

    @staticmethod
    def _canonical_knowledge(values: list[KnowledgeItem] | list[KnowledgeItemCreate]) -> str:
        comparable_fields = tuple(KnowledgeItemCreate.model_fields)
        payload = []
        for value in values:
            if isinstance(value, KnowledgeItemCreate):
                item = value.model_dump(mode="json")
            else:
                item = {
                    field: getattr(value, field).value if hasattr(getattr(value, field), "value") else getattr(value, field)
                    for field in comparable_fields
                }
            payload.append(item)
        payload.sort(key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True, default=str))
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)


    async def get(self, offer_id: uuid.UUID) -> Offer:
        offer = await self.repo.get_by_id(offer_id)
        if not offer:
            raise NotFoundError("Offer", str(offer_id))
        return offer

    async def list(
        self, workspace_id: uuid.UUID | None = None, page: int = 1, page_size: int = 20
    ) -> tuple[list[Offer], int]:
        offset = (page - 1) * page_size
        return await self.repo.list(workspace_id=workspace_id, offset=offset, limit=page_size)

    async def delete(self, offer_id: uuid.UUID) -> None:
        """Hard-delete an offer and all its dependent rows.

        `knowledge_items`, `brandkits`, `assets`, and `memory_entries` use a polymorphic
        (scope_type, scope_id) pointer rather than a real FK, so SQL-level
        cascades don't fire. `topic_plans` and `creations` have an `offer_id`
        column but no cascade was declared. Before v0.9.9.4 this left 284+
        orphan knowledge_items across 13 deleted offers in production.

        We explicitly clean each dependent table here. We do *not* currently
        delete asset files from disk during cascade — asset rows for
        offer-scope assets are rare (2 in prod history) and the disk bytes
        are cheaper to leak than to engineer a safe file-cleanup path
        through multiple services. Assets with workspace scope are untouched.
        """
        offer = await self.get(offer_id)
        session = self.repo.session

        # Order matters: delete pointing-in rows first, then the offer
        await session.execute(sql_delete(TopicPlan).where(TopicPlan.offer_id == offer_id))
        await session.execute(sql_delete(Creation).where(Creation.offer_id == offer_id))
        await session.execute(sql_delete(TaskRun).where(
            TaskRun.entity_type == "offer",
            TaskRun.entity_id == offer_id,
        ))
        await session.execute(sql_delete(KnowledgeItem).where(
            KnowledgeItem.scope_type == "offer",
            KnowledgeItem.scope_id == offer_id,
        ))
        await session.execute(sql_delete(BrandKit).where(
            BrandKit.scope_type == "offer",
            BrandKit.scope_id == offer_id,
        ))
        await session.execute(sql_delete(Asset).where(
            Asset.scope_type == "offer",
            Asset.scope_id == offer_id,
        ))
        await session.execute(sql_delete(MemoryEntry).where(
            MemoryEntry.scope_type == "offer",
            MemoryEntry.scope_id == offer_id,
        ))
        # strategy_units has a real FK to offers.id and cascades via SQL

        await self.repo.delete(offer)

    async def update(self, offer_id: uuid.UUID, data: OfferUpdate) -> Offer:
        offer = await self.get(offer_id)
        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            return offer
        return await self.repo.update(offer, **update_data)

    async def get_consumption_summary(self, offer_id: uuid.UUID) -> dict:
        """How has this offer's knowledge been consumed?

        Aggregates Creation rows linked to the offer — total count, breakdown
        by source_app, and last-used timestamp. Feeds the Offer page's
        "Consumption" card so users can see whether agents / apps are using
        the world they've built.
        """
        await self.get(offer_id)  # 404 if offer missing

        stmt = (
            select(Creation.source_app, func.count(Creation.id), func.max(Creation.created_at))
            .where(Creation.offer_id == offer_id)
            .group_by(Creation.source_app)
        )
        rows = (await self.session.execute(stmt)).all()

        by_source: dict[str, int] = {}
        total = 0
        last_used_at = None
        for source_app, count, max_created in rows:
            by_source[source_app or "unknown"] = int(count)
            total += int(count)
            if max_created is not None and (last_used_at is None or max_created > last_used_at):
                last_used_at = max_created

        return {
            "creations_total": total,
            "by_source": by_source,
            "last_used_at": last_used_at.isoformat() if last_used_at else None,
        }


async def infer_offer_model_in_background(offer_id: uuid.UUID) -> None:
    """Run the ``offer_model`` LLM classifier with its own DB session.

    Designed for FastAPI ``BackgroundTasks`` — the request session is
    already closed by the time we run, so we open a fresh one. Errors are
    swallowed (logged warn) on purpose: the offer row is already correct
    without ``offer_model``, this is purely a derived column.
    """
    from app.adapters.ai import get_ai_adapter
    from app.database import async_session_factory

    async with async_session_factory() as session:
        try:
            offer = await session.get(Offer, offer_id)
            if offer is None:
                logger.warning("offer_model bg: offer %s vanished before inference", offer_id)
                return
            ai = await get_ai_adapter(session, scene_key="offer_model")
            model = await ai.infer_offer_model(
                name=offer.name,
                description=offer.description or "",
                offer_type=offer.offer_type,
            )
            offer.offer_model = model
            await session.commit()
            logger.info("Inferred offer_model='%s' for offer '%s' (bg)", model, offer.name)
        except Exception:
            logger.warning(
                "Failed to infer offer_model for offer %s (bg)", offer_id, exc_info=True,
            )
