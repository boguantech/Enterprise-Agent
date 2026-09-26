"""Build and verify the private local Golden Seed for Content acceptance.

This script deliberately has no SQL fixture and no credentials in source
control.  It runs inside the existing API container, reuses its ORM, Fernet
helpers and provider authorization schema, and reads operator material only
from the read-only Docker volume at ``/golden-secrets/providers.env``.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import json
import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
from uuid import UUID
from uuid import uuid5, NAMESPACE_URL

from sqlalchemy import delete, func, inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.image.base import GenerateImageRequest
from app.adapters.image.factory import get_image_provider
from app.application.channel_secrets import encrypt_secret, encrypt_secret_map
from app.application.provider_access_service import (
    LLM_PROVIDER_KIND,
    MEDIA_PROVIDER_KIND,
    assert_provider_authorized,
)
from app.application.dam_identity_service import import_dam_bindings
from app.application.dam_projection_service import resolve_dam_role
from app.application.setting_service import validate_llm_connection
from app.database import async_session_factory
from app.libs.password import hash_password, validate_password
from app.models.asset import Asset
from app.models.asset_metric import AssetMetric
from app.models.asset_processing_job import AssetProcessingJob
from app.models.asset_slice import AssetSlice
from app.models.assistant_message import AssistantMessage
from app.models.assistant_thread import AssistantThread
from app.models.brandkit import BrandKit, BrandKitColor, BrandKitFont
from app.models.brandkit_asset_link import BrandKitAssetLink
from app.models.capability_preset import CapabilityPreset
from app.models.content_audit_record import ContentAuditRecord
from app.models.creation import Creation
from app.models.image_generation_job import ImageGenerationJob
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.models.knowledge_item import KnowledgeItem
from app.models.llm_config import LLMConfig
from app.models.mcp_token import McpToken
from app.models.memory_entry import MemoryEntry
from app.models.media_capability_default import MediaCapabilityDefault
from app.models.media_provider_config import MediaProviderConfig
from app.models.model_scene_config import ModelSceneConfig
from app.models.offer import Offer
from app.models.platform_account import PlatformAccount
from app.models.prediction_snapshot import (
    PredictionSnapshot,
    PublishingPredictionSnapshot,
)
from app.models.provider_workspace_authorization import ProviderWorkspaceAuthorization
from app.models.publishing_channel import PublishingChannel
from app.models.publishing_job import PublishingJob
from app.models.strategy_simulation import (
    StrategyLearningWeight,
    StrategySimulationReview,
)
from app.models.strategy_unit import StrategyUnit
from app.models.strategy_unit_asset_link import StrategyUnitAssetLink
from app.models.strategy_unit_knowledge_link import StrategyUnitKnowledgeLink
from app.models.system_setting import SystemSetting
from app.models.task_run import TaskRun
from app.models.topic_plan import TopicPlan
from app.models.usage_event import UsageEvent
from app.models.user import User
from app.models.video_generation_job import VideoGenerationJob
from app.models.workspace import Workspace
from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.models.workspace_feishu_config import WorkspaceFeishuConfig
from app.models.workspace_kol_relation import WorkspaceKOLRelation


PRIVATE_SECRETS_PATH = Path("/golden-secrets/providers.env")
GOLDEN_MARKER_KEY = "content.golden_seed.v1"
TEXT_PROVIDER_LABEL = "Golden Seed · Text/Vision Provider"
IMAGE_PROVIDER_LABEL = "Golden Seed · Image Provider"
IMAGE_PRESET_NAME = "Golden Seed · Image Provider"
GOLDEN_SCENE_BINDINGS = (
    ("knowledge", "text_llm"),
    ("brandkit_extract", "text_llm"),
    ("oransim_prediction", "text_llm"),
    ("assistant", "text_llm"),
    ("asset_tagging", "vision_llm"),
)


class GoldenSeedError(RuntimeError):
    """A safe operational failure; callers must not print nested exceptions."""


def _is_historical_task_run(row: Any) -> bool:
    """Runtime scheduler rows are operational, not Golden business history."""
    return row.entity_type != "system"


# ``TaskRun.entity_type`` -> the model it points at, for the reference-integrity
# check in ``verify``. Types absent from this map are REPORTED but not fatal:
# making them fatal would break the gate for a reason that is not a defect --
# exactly the failure this check was rewritten to stop (see decision 13).
# Adding a type here only *widens* the check; omitting one merely leaves it
# unchecked, which is why an unknown type must be visible in the report.
TASK_RUN_ENTITY_MODELS: dict[str, Any] = {
    "asset": Asset,
    "brandkit": BrandKit,
    "creation": Creation,
    "image_generation_job": ImageGenerationJob,
    "offer": Offer,
    "platform_account": PlatformAccount,
    "publish_job": PublishingJob,
}


async def _orphan_task_runs(db: AsyncSession) -> tuple[list[TaskRun], list[str]]:
    """Return (orphaned TaskRuns, entity_types this check could not resolve).

    The Golden Seed cares about *stranded operational history* -- rows left
    behind when a purge removed their business row (the real defect behind
    ISSUE-20260919-006) -- not about the mere presence of TaskRuns. Asserting
    "zero non-system TaskRuns" cannot survive the state acceptance requires:
    the D14-D32 dataset is explicitly post-hoc (D19), D27 generates prediction
    snapshots by calling Oransim for real, and D32 drives the review chain --
    both enqueue a TaskRun by construction. A gate that only passes before the
    demo dataset exists cannot gate a run that needs it, so this tests that
    every TaskRun still has a referent.

    An unknown ``entity_type`` is returned as unresolved rather than raised: the
    check can only be *widened*, and a missing entry means "not verified", not
    "wrong". Raising would make the gate fail whenever a new task-backed entity
    is introduced, which is a false alarm, not a defect.
    """
    rows = [row for row in await _rows(db, TaskRun) if _is_historical_task_run(row)]
    by_type: dict[str, set[Any]] = {}
    for row in rows:
        by_type.setdefault(row.entity_type or "", set()).add(row.entity_id)
    unresolved = sorted(set(by_type) - set(TASK_RUN_ENTITY_MODELS))
    orphans: list[TaskRun] = []
    for entity_type, model in TASK_RUN_ENTITY_MODELS.items():
        wanted = by_type.get(entity_type)
        if not wanted:
            continue
        live = set(await _ids(db, model, model.id, model.id.in_(wanted)))
        orphans.extend(
            row
            for row in rows
            if row.entity_type == entity_type and row.entity_id not in live
        )
    return orphans, unresolved


@dataclass(frozen=True)
class GoldenSecrets:
    text_provider: str
    text_api_key: str = field(repr=False)
    text_base_url: str
    text_model: str
    image_provider: str
    image_api_key: str = field(repr=False)
    image_base_url: str
    image_model: str
    account_password: str | None = field(default=None, repr=False)


def _read_private_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise GoldenSeedError("Golden Seed 私有密钥卷未挂载或配置文件缺失")
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not key.strip():
            raise GoldenSeedError("Golden Seed 私有密钥文件格式无效")
        values[key.strip()] = value.strip()
    return values


def load_private_secrets(path: Path = PRIVATE_SECRETS_PATH) -> GoldenSecrets:
    values = _read_private_env(path)
    required = (
        "GOLDEN_SEED_TEXT_PROVIDER",
        "GOLDEN_SEED_TEXT_API_KEY",
        "GOLDEN_SEED_TEXT_BASE_URL",
        "GOLDEN_SEED_TEXT_MODEL",
        "GOLDEN_SEED_IMAGE_PROVIDER",
        "GOLDEN_SEED_IMAGE_API_KEY",
        "GOLDEN_SEED_IMAGE_BASE_URL",
        "GOLDEN_SEED_IMAGE_MODEL",
    )
    if any(not values.get(key) for key in required):
        raise GoldenSeedError("Golden Seed Provider 私有配置不完整")
    return GoldenSecrets(
        text_provider=values["GOLDEN_SEED_TEXT_PROVIDER"],
        text_api_key=values["GOLDEN_SEED_TEXT_API_KEY"],
        text_base_url=values["GOLDEN_SEED_TEXT_BASE_URL"],
        text_model=values["GOLDEN_SEED_TEXT_MODEL"],
        image_provider=values["GOLDEN_SEED_IMAGE_PROVIDER"],
        image_api_key=values["GOLDEN_SEED_IMAGE_API_KEY"],
        image_base_url=values["GOLDEN_SEED_IMAGE_BASE_URL"],
        image_model=values["GOLDEN_SEED_IMAGE_MODEL"],
        account_password=values.get("GOLDEN_SEED_ACCOUNT_PASSWORD") or None,
    )


def _payload(row: Any, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    excluded = {"id", "created_at", "updated_at"}
    data = {
        attr.key: copy.deepcopy(getattr(row, attr.key))
        for attr in inspect(row).mapper.column_attrs
        if attr.key not in excluded
    }
    data.update(overrides or {})
    return data


def _remap_json(value: Any, id_map: dict[UUID, UUID]) -> Any:
    """Re-key UUID values embedded in historical JSON without inspecting content."""
    if isinstance(value, UUID):
        return id_map.get(value, value)
    if isinstance(value, str):
        try:
            return str(id_map.get(UUID(value), UUID(value)))
        except ValueError:
            return value
    if isinstance(value, list):
        return [_remap_json(item, id_map) for item in value]
    if isinstance(value, dict):
        return {key: _remap_json(item, id_map) for key, item in value.items()}
    return value


async def _rows(db: AsyncSession, model: type, *conditions: Any) -> list[Any]:
    statement = select(model)
    if conditions:
        statement = statement.where(*conditions)
    return list((await db.execute(statement)).scalars().all())


async def _ids(db: AsyncSession, model: type, column: Any, *conditions: Any) -> list[UUID]:
    statement = select(column)
    if conditions:
        statement = statement.where(*conditions)
    return list((await db.execute(statement)).scalars().all())


async def _clone_rows(
    db: AsyncSession,
    model: type,
    rows: list[Any],
    overrides: Callable[[Any], dict[str, Any]],
) -> dict[UUID, UUID]:
    created: list[tuple[UUID, Any]] = []
    for source in rows:
        target = model(**_payload(source, overrides(source)))
        db.add(target)
        created.append((source.id, target))
    await db.flush()
    return {source_id: target.id for source_id, target in created}


async def _count(db: AsyncSession, model: type, *conditions: Any) -> int:
    statement = select(func.count()).select_from(model)
    if conditions:
        statement = statement.where(*conditions)
    return int((await db.execute(statement)).scalar_one())


async def _table_exists(db: AsyncSession, model: type) -> bool:
    """Allow an ETL to run against the deployed migration head, not models alone."""
    table_name = f"public.{model.__tablename__}"
    return bool((await db.execute(text("SELECT to_regclass(:table_name)"), {"table_name": table_name})).scalar_one())


# The D27/D32 chain driver (``demo_chain``) is the one demo author that writes
# to a single Workspace only: it targets the non-test clone, because
# ``prediction_service`` refuses Persona in test Workspaces. Its rows are
# therefore legitimately absent from the source graph and must not read as a
# clone-fidelity defect (D19 makes the demo seeds post-hoc).
#
# ``demo_seed`` is deliberately NOT excluded: it writes the same graph to both
# Workspaces, so counting it keeps this check non-vacuous. Excluding it would
# leave ``creations`` and ``publishing_jobs`` comparing 0 == 0 and silently stop
# testing anything.
DEMO_ASYMMETRIC_AUTHOR = "demo_chain"


async def _workspace_score(db: AsyncSession, workspace_id: UUID) -> dict[str, int]:
    offers = await _count(db, Offer, Offer.workspace_id == workspace_id)
    creations = await _count(
        db,
        Creation,
        Creation.workspace_id == workspace_id,
        Creation.source_app != DEMO_ASYMMETRIC_AUTHOR,
    )
    brandkits = await _count(db, BrandKit, BrandKit.scope_id == workspace_id)
    knowledge = await _count(db, KnowledgeItem, KnowledgeItem.scope_id == workspace_id)
    strategy = await _count(db, StrategyUnit, StrategyUnit.workspace_id == workspace_id)
    reviews = await _count(
        db, StrategySimulationReview, StrategySimulationReview.workspace_id == workspace_id
    )
    # ``PublishingJob`` carries no author marker, so identify the demo ones
    # through the Creation they belong to (the D32 chain's confirmed script
    # submission is exactly such a job, and it exists in one Workspace only).
    demo_creation_ids = await _ids(
        db,
        Creation,
        Creation.id,
        Creation.workspace_id == workspace_id,
        Creation.source_app == DEMO_ASYMMETRIC_AUTHOR,
    )
    publishing = await _count(
        db,
        PublishingJob,
        PublishingJob.workspace_id == workspace_id,
        PublishingJob.creation_id.notin_(demo_creation_ids) if demo_creation_ids else True,
    )
    accounts = await _count(db, PlatformAccount, PlatformAccount.workspace_id == workspace_id)
    score = offers + creations + brandkits + knowledge + strategy + reviews + publishing + accounts
    return {
        "offers": offers,
        "creations": creations,
        "brandkits": brandkits,
        "knowledge": knowledge,
        "strategy_units": strategy,
        "simulation_reviews": reviews,
        "publishing_jobs": publishing,
        "platform_accounts": accounts,
        "score": score,
    }


async def _golden_marker(db: AsyncSession) -> dict[str, str] | None:
    marker = (
        await db.execute(select(SystemSetting).where(SystemSetting.key == GOLDEN_MARKER_KEY))
    ).scalar_one_or_none()
    value = marker.value if marker else None
    if not isinstance(value, dict):
        return None
    source = value.get("source_workspace_id")
    clone = value.get("clone_workspace_id")
    if not isinstance(source, str) or not isinstance(clone, str):
        return None
    return {"source_workspace_id": source, "clone_workspace_id": clone}


async def _select_source_workspace(db: AsyncSession) -> Workspace:
    marker = await _golden_marker(db)
    if marker:
        try:
            source = await db.get(Workspace, UUID(marker["source_workspace_id"]))
        except ValueError:
            source = None
        if source and source.is_active and (await _workspace_score(db, source.id))["score"] > 0:
            return source

    candidates = await _rows(db, Workspace, Workspace.is_active.is_(True))
    ranked: list[tuple[int, Workspace]] = []
    for workspace in candidates:
        ranked.append(((await _workspace_score(db, workspace.id))["score"], workspace))
    if not ranked:
        raise GoldenSeedError("当前数据库没有可用于 Golden Seed 的 Workspace")
    score, source = max(ranked, key=lambda item: item[0])
    if score <= 0:
        raise GoldenSeedError("当前数据库没有包含完整业务关系的 Golden Seed 候选 Workspace")
    return source


async def _purge_workspace_graphs(db: AsyncSession, workspace_ids: list[UUID]) -> None:
    if not workspace_ids:
        return
    offer_ids = await _ids(db, Offer, Offer.id, Offer.workspace_id.in_(workspace_ids))
    creation_ids = await _ids(db, Creation, Creation.id, Creation.workspace_id.in_(workspace_ids))
    unit_ids = await _ids(db, StrategyUnit, StrategyUnit.id, StrategyUnit.workspace_id.in_(workspace_ids))
    job_ids = await _ids(db, PublishingJob, PublishingJob.id, PublishingJob.workspace_id.in_(workspace_ids))
    scope_ids = workspace_ids + offer_ids + creation_ids
    asset_ids = await _ids(db, Asset, Asset.id, Asset.scope_id.in_(scope_ids))
    brandkit_ids = await _ids(db, BrandKit, BrandKit.id, BrandKit.scope_id.in_(scope_ids))
    snapshot_ids = await _ids(
        db, PredictionSnapshot, PredictionSnapshot.id, PredictionSnapshot.workspace_id.in_(workspace_ids)
    )

    if job_ids:
        await db.execute(delete(PublishingPredictionSnapshot).where(PublishingPredictionSnapshot.publishing_job_id.in_(job_ids)))
    if snapshot_ids:
        await db.execute(delete(PublishingPredictionSnapshot).where(PublishingPredictionSnapshot.prediction_snapshot_id.in_(snapshot_ids)))
    await db.execute(delete(PredictionSnapshot).where(PredictionSnapshot.workspace_id.in_(workspace_ids)))
    await db.execute(delete(ImageGenerationJob).where(ImageGenerationJob.creation_id.in_(creation_ids)))
    await db.execute(delete(VideoGenerationJob).where(VideoGenerationJob.creation_id.in_(creation_ids)))
    await db.execute(delete(PublishingJob).where(PublishingJob.workspace_id.in_(workspace_ids)))
    await db.execute(delete(TopicPlan).where(TopicPlan.workspace_id.in_(workspace_ids)))
    await db.execute(delete(StrategySimulationReview).where(StrategySimulationReview.workspace_id.in_(workspace_ids)))
    await db.execute(delete(StrategyLearningWeight).where(StrategyLearningWeight.workspace_id.in_(workspace_ids)))
    if unit_ids:
        await db.execute(delete(StrategyUnitAssetLink).where(StrategyUnitAssetLink.strategy_unit_id.in_(unit_ids)))
        await db.execute(delete(StrategyUnitKnowledgeLink).where(StrategyUnitKnowledgeLink.strategy_unit_id.in_(unit_ids)))
    await db.execute(delete(StrategyUnit).where(StrategyUnit.workspace_id.in_(workspace_ids)))
    if brandkit_ids:
        await db.execute(delete(BrandKitAssetLink).where(BrandKitAssetLink.brandkit_id.in_(brandkit_ids)))
        await db.execute(delete(BrandKitColor).where(BrandKitColor.brandkit_id.in_(brandkit_ids)))
        await db.execute(delete(BrandKitFont).where(BrandKitFont.brandkit_id.in_(brandkit_ids)))
    await db.execute(delete(BrandKit).where(BrandKit.scope_id.in_(scope_ids)))
    if asset_ids:
        await db.execute(delete(AssetMetric).where(AssetMetric.asset_id.in_(asset_ids)))
        await db.execute(delete(AssetProcessingJob).where(AssetProcessingJob.asset_id.in_(asset_ids)))
        await db.execute(delete(AssetSlice).where(AssetSlice.asset_id.in_(asset_ids)))
    await db.execute(delete(Asset).where(Asset.scope_id.in_(scope_ids)))
    await db.execute(delete(KnowledgeItem).where(KnowledgeItem.scope_id.in_(scope_ids)))
    await db.execute(delete(PlatformAccount).where(PlatformAccount.workspace_id.in_(workspace_ids)))
    await db.execute(delete(PublishingChannel).where(PublishingChannel.workspace_id.in_(workspace_ids)))
    await db.execute(delete(WorkspaceFeishuConfig).where(WorkspaceFeishuConfig.workspace_id.in_(workspace_ids)))
    await db.execute(delete(WorkspaceKOLRelation).where(WorkspaceKOLRelation.workspace_id.in_(workspace_ids)))
    await db.execute(delete(AssistantMessage).where(AssistantMessage.workspace_id.in_(workspace_ids)))
    if await _table_exists(db, MemoryEntry):
        await db.execute(delete(MemoryEntry).where(MemoryEntry.workspace_id.in_(workspace_ids)))
    await db.execute(delete(AssistantThread).where(AssistantThread.workspace_id.in_(workspace_ids)))
    await db.execute(delete(ContentAuditRecord).where(ContentAuditRecord.workspace_id.in_(workspace_ids)))
    await db.execute(delete(UsageEvent).where(UsageEvent.workspace_id.in_(workspace_ids)))
    await db.execute(delete(McpToken).where(McpToken.workspace_id.in_(workspace_ids)))
    await db.execute(delete(Creation).where(Creation.workspace_id.in_(workspace_ids)))
    await db.execute(delete(Offer).where(Offer.workspace_id.in_(workspace_ids)))
    await db.execute(delete(SystemSetting).where(SystemSetting.key.in_([f"prediction.workspace.v1:{item}" for item in workspace_ids])))
    await db.execute(delete(Workspace).where(Workspace.id.in_(workspace_ids)))
    await db.flush()


async def _curate_source_graph(db: AsyncSession, workspace_id: UUID) -> None:
    """Remove records that cannot belong to the curated source graph.

    Historical acceptance fixtures can outlive their Creation or Offer.  They
    are operational residue, not source facts to duplicate or reassign.
    """
    offer_ids = set(await _ids(db, Offer, Offer.id, Offer.workspace_id == workspace_id))
    creation_ids = set(
        await _ids(db, Creation, Creation.id, Creation.workspace_id == workspace_id)
    )
    orphan_weight_ids = [
        row.id
        for row in await _rows(
            db, StrategyLearningWeight, StrategyLearningWeight.workspace_id == workspace_id
        )
        if row.offer_id not in offer_ids
    ]
    orphan_review_ids = [
        row.id
        for row in await _rows(
            db, StrategySimulationReview, StrategySimulationReview.workspace_id == workspace_id
        )
        if row.creation_id not in creation_ids
    ]
    orphan_job_ids = [
        row.id
        for row in await _rows(db, PublishingJob, PublishingJob.workspace_id == workspace_id)
        if row.creation_id not in creation_ids
    ]
    orphan_snapshot_ids = [
        row.id
        for row in await _rows(
            db, PredictionSnapshot, PredictionSnapshot.workspace_id == workspace_id
        )
        if row.creation_id not in creation_ids
    ]
    if orphan_weight_ids:
        await db.execute(delete(StrategyLearningWeight).where(StrategyLearningWeight.id.in_(orphan_weight_ids)))
    if orphan_review_ids:
        await db.execute(delete(StrategySimulationReview).where(StrategySimulationReview.id.in_(orphan_review_ids)))
    if orphan_job_ids:
        await db.execute(
            delete(PublishingPredictionSnapshot).where(
                PublishingPredictionSnapshot.publishing_job_id.in_(orphan_job_ids)
            )
        )
        await db.execute(delete(PublishingJob).where(PublishingJob.id.in_(orphan_job_ids)))
    if orphan_snapshot_ids:
        await db.execute(
            delete(PublishingPredictionSnapshot).where(
                PublishingPredictionSnapshot.prediction_snapshot_id.in_(orphan_snapshot_ids)
            )
        )
        await db.execute(delete(PredictionSnapshot).where(PredictionSnapshot.id.in_(orphan_snapshot_ids)))
    await db.flush()


async def _clone_workspace_graph(db: AsyncSession, source: Workspace) -> Workspace:
    clone = Workspace(
        **_payload(
            source,
            {
                "name": f"{source.name} · 多租户复验",
                "is_active": True,
                "is_test": False,
                "dam_workspace_id": None,
                "dam_binding_enabled": False,
                "dam_binding_verified_at": None,
            },
        )
    )
    db.add(clone)
    await db.flush()

    offers = await _rows(db, Offer, Offer.workspace_id == source.id)
    offer_map = await _clone_rows(db, Offer, offers, lambda _: {"workspace_id": clone.id})
    creations = await _rows(db, Creation, Creation.workspace_id == source.id)
    creation_map = await _clone_rows(
        db,
        Creation,
        creations,
        lambda row: {"workspace_id": clone.id, "offer_id": offer_map.get(row.offer_id)},
    )
    scope_map: dict[UUID, UUID] = {source.id: clone.id, **offer_map, **creation_map}

    def scope_override(row: Any) -> dict[str, Any]:
        target_scope = scope_map.get(row.scope_id)
        if target_scope is None:
            raise GoldenSeedError("Golden Seed 检测到无法重键的业务作用域")
        return {"scope_id": target_scope}

    assets = await _rows(db, Asset, Asset.scope_id.in_(list(scope_map)))
    asset_map = await _clone_rows(db, Asset, assets, scope_override)
    knowledge = await _rows(db, KnowledgeItem, KnowledgeItem.scope_id.in_(list(scope_map)))
    knowledge_map = await _clone_rows(db, KnowledgeItem, knowledge, scope_override)
    brandkits = await _rows(db, BrandKit, BrandKit.scope_id.in_(list(scope_map)))
    brandkit_map = await _clone_rows(db, BrandKit, brandkits, scope_override)

    await _clone_rows(
        db,
        AssetMetric,
        await _rows(db, AssetMetric, AssetMetric.asset_id.in_(list(asset_map))),
        lambda row: {"asset_id": asset_map[row.asset_id]},
    )
    await _clone_rows(
        db,
        AssetProcessingJob,
        await _rows(db, AssetProcessingJob, AssetProcessingJob.asset_id.in_(list(asset_map))),
        lambda row: {"asset_id": asset_map[row.asset_id]},
    )
    await _clone_rows(
        db,
        AssetSlice,
        await _rows(db, AssetSlice, AssetSlice.asset_id.in_(list(asset_map))),
        lambda row: {"asset_id": asset_map[row.asset_id]},
    )
    await _clone_rows(
        db,
        BrandKitColor,
        await _rows(db, BrandKitColor, BrandKitColor.brandkit_id.in_(list(brandkit_map))),
        lambda row: {"brandkit_id": brandkit_map[row.brandkit_id]},
    )
    await _clone_rows(
        db,
        BrandKitFont,
        await _rows(db, BrandKitFont, BrandKitFont.brandkit_id.in_(list(brandkit_map))),
        lambda row: {"brandkit_id": brandkit_map[row.brandkit_id]},
    )
    await _clone_rows(
        db,
        BrandKitAssetLink,
        await _rows(db, BrandKitAssetLink, BrandKitAssetLink.brandkit_id.in_(list(brandkit_map))),
        lambda row: {
            "brandkit_id": brandkit_map[row.brandkit_id],
            "asset_id": asset_map[row.asset_id],
        },
    )

    units = await _rows(db, StrategyUnit, StrategyUnit.workspace_id == source.id)
    unit_map = await _clone_rows(
        db,
        StrategyUnit,
        units,
        lambda row: {"workspace_id": clone.id, "offer_id": offer_map.get(row.offer_id)},
    )
    await _clone_rows(
        db,
        StrategyUnitAssetLink,
        await _rows(db, StrategyUnitAssetLink, StrategyUnitAssetLink.strategy_unit_id.in_(list(unit_map))),
        lambda row: {
            "strategy_unit_id": unit_map[row.strategy_unit_id],
            "asset_id": asset_map[row.asset_id],
        },
    )
    await _clone_rows(
        db,
        StrategyUnitKnowledgeLink,
        await _rows(db, StrategyUnitKnowledgeLink, StrategyUnitKnowledgeLink.strategy_unit_id.in_(list(unit_map))),
        lambda row: {
            "strategy_unit_id": unit_map[row.strategy_unit_id],
            "knowledge_item_id": knowledge_map[row.knowledge_item_id],
        },
    )
    learning_weights = [
        row
        for row in await _rows(
            db, StrategyLearningWeight, StrategyLearningWeight.workspace_id == source.id
        )
        if row.offer_id in offer_map
    ]
    await _clone_rows(
        db,
        StrategyLearningWeight,
        learning_weights,
        lambda row: {"workspace_id": clone.id, "offer_id": offer_map.get(row.offer_id)},
    )
    simulation_reviews = [
        row
        for row in await _rows(
            db, StrategySimulationReview, StrategySimulationReview.workspace_id == source.id
        )
        if row.creation_id in creation_map
    ]
    await _clone_rows(
        db,
        StrategySimulationReview,
        simulation_reviews,
        lambda row: {
            "workspace_id": clone.id,
            "offer_id": offer_map.get(row.offer_id),
            "creation_id": creation_map.get(row.creation_id),
        },
    )
    await _clone_rows(
        db,
        TopicPlan,
        await _rows(db, TopicPlan, TopicPlan.workspace_id == source.id),
        lambda row: {
            "workspace_id": clone.id,
            "offer_id": offer_map.get(row.offer_id),
            "strategy_unit_id": unit_map.get(row.strategy_unit_id),
            "recommended_asset_ids_json": _remap_json(row.recommended_asset_ids_json, asset_map),
        },
    )

    channels = await _rows(db, PublishingChannel, PublishingChannel.workspace_id == source.id)
    channel_map = await _clone_rows(
        db,
        PublishingChannel,
        channels,
        lambda _: {"workspace_id": clone.id, "is_active": False},
    )
    accounts = await _rows(db, PlatformAccount, PlatformAccount.workspace_id == source.id)
    account_map = await _clone_rows(
        db,
        PlatformAccount,
        accounts,
        lambda _: {"workspace_id": clone.id, "is_active": False},
    )
    jobs = [
        row
        for row in await _rows(db, PublishingJob, PublishingJob.workspace_id == source.id)
        if row.creation_id in creation_map
    ]
    job_map = await _clone_rows(
        db,
        PublishingJob,
        jobs,
        lambda row: {
            "workspace_id": clone.id,
            "creation_id": creation_map[row.creation_id],
            "review_channel_id": channel_map.get(row.review_channel_id),
            "dispatch_channel_id": channel_map.get(row.dispatch_channel_id),
            "channel_id": channel_map.get(row.channel_id),
            "payload_snapshot": _remap_json(row.payload_snapshot, {**creation_map, **account_map}),
            "remote_refs": _remap_json(row.remote_refs, account_map),
        },
    )
    snapshots = await _rows(db, PredictionSnapshot, PredictionSnapshot.workspace_id == source.id)
    snapshot_map = await _clone_rows(
        db,
        PredictionSnapshot,
        snapshots,
        lambda row: {"workspace_id": clone.id, "creation_id": creation_map[row.creation_id]},
    )
    await _clone_rows(
        db,
        PublishingPredictionSnapshot,
        await _rows(db, PublishingPredictionSnapshot, PublishingPredictionSnapshot.publishing_job_id.in_(list(job_map))),
        lambda row: {
            "publishing_job_id": job_map[row.publishing_job_id],
            "prediction_snapshot_id": snapshot_map[row.prediction_snapshot_id],
        },
    )
    await _clone_rows(
        db,
        ImageGenerationJob,
        await _rows(db, ImageGenerationJob, ImageGenerationJob.creation_id.in_(list(creation_map))),
        lambda row: {
            "creation_id": creation_map.get(row.creation_id),
            "offer_id": offer_map.get(row.offer_id),
            "brandkit_id": brandkit_map.get(row.brandkit_id),
            "provider_config_id": None,
        },
    )
    await _clone_rows(
        db,
        VideoGenerationJob,
        await _rows(db, VideoGenerationJob, VideoGenerationJob.creation_id.in_(list(creation_map))),
        lambda row: {"creation_id": creation_map[row.creation_id], "provider_config_id": None},
    )
    await _clone_rows(
        db,
        WorkspaceFeishuConfig,
        await _rows(db, WorkspaceFeishuConfig, WorkspaceFeishuConfig.workspace_id == source.id),
        lambda _: {"workspace_id": clone.id, "is_active": False},
    )
    await _clone_rows(
        db,
        WorkspaceKOLRelation,
        await _rows(db, WorkspaceKOLRelation, WorkspaceKOLRelation.workspace_id == source.id),
        lambda _: {"workspace_id": clone.id},
    )
    threads = await _rows(db, AssistantThread, AssistantThread.workspace_id == source.id)
    thread_map = await _clone_rows(
        db,
        AssistantThread,
        threads,
        lambda row: {
            "workspace_id": clone.id,
            "focus_offer_id": offer_map.get(row.focus_offer_id),
            "created_by_user_id": None,
        },
    )
    message_map = await _clone_rows(
        db,
        AssistantMessage,
        await _rows(db, AssistantMessage, AssistantMessage.workspace_id == source.id),
        lambda row: {"workspace_id": clone.id, "thread_id": thread_map[row.thread_id]},
    )
    if await _table_exists(db, MemoryEntry):
        memories = await _rows(db, MemoryEntry, MemoryEntry.workspace_id == source.id)
        memory_map = await _clone_rows(
            db,
            MemoryEntry,
            memories,
            lambda row: {
                "workspace_id": clone.id,
                **scope_override(row),
                "source_thread_id": thread_map.get(row.source_thread_id),
                "source_message_id": message_map.get(row.source_message_id),
                "created_by_user_id": None,
                "accepted_by_user_id": None,
                "rejected_by_user_id": None,
                "override_memory_id": None,
            },
        )
        for source_memory in memories:
            if source_memory.override_memory_id and source_memory.override_memory_id in memory_map:
                target = await db.get(MemoryEntry, memory_map[source_memory.id])
                target.override_memory_id = memory_map[source_memory.override_memory_id]
    await db.flush()
    return clone


async def _reset_provider_plane(db: AsyncSession) -> None:
    await db.execute(delete(ProviderWorkspaceAuthorization))
    await db.execute(delete(CapabilityPreset))
    await db.execute(delete(MediaCapabilityDefault))
    await db.execute(delete(ModelSceneConfig))
    await db.execute(delete(MediaProviderConfig))
    await db.execute(delete(LLMConfig))
    await db.flush()


async def _replace_users(db: AsyncSession, workspaces: list[Workspace], password: str) -> User:
    if not validate_password(password):
        raise GoldenSeedError("Golden Seed 验收账号密码必须同时包含字母和数字且至少 8 位")
    await db.execute(delete(User))
    await db.flush()
    source, clone = workspaces
    users = [
        User(
            email="golden.super-admin@golden.internal",
            hashed_password=hash_password(password),
            is_active=True,
            content_role="super_admin",
            is_admin=True,
            workspace_id=source.id,
        ),
        User(
            email="golden.source-admin@golden.internal",
            hashed_password=hash_password(password),
            is_active=True,
            content_role="workspace_admin",
            is_admin=True,
            workspace_id=source.id,
        ),
        User(
            email="golden.source-user@golden.internal",
            hashed_password=hash_password(password),
            is_active=True,
            content_role="content_user",
            is_admin=False,
            workspace_id=source.id,
        ),
        User(
            email="golden.clone-admin@golden.internal",
            hashed_password=hash_password(password),
            is_active=True,
            content_role="workspace_admin",
            is_admin=True,
            workspace_id=clone.id,
        ),
        User(
            email="golden.clone-user@golden.internal",
            hashed_password=hash_password(password),
            is_active=True,
            content_role="content_user",
            is_admin=False,
            workspace_id=clone.id,
        ),
        User(email="golden.content-only@golden.internal", hashed_password=hash_password(password), is_active=True, content_role="content_user", is_admin=False, workspace_id=source.id),
        User(email="golden.dam-only@golden.internal", hashed_password=hash_password(password), is_active=True, content_role="none", is_admin=False, workspace_id=clone.id),
    ]
    db.add_all(users)
    await db.flush()
    return users[0]


async def _upsert_provider_authorization(
    db: AsyncSession,
    *,
    provider_kind: str,
    provider_config_id: UUID,
    workspace_id: UUID,
    capability_scope: list[str],
    actor_id: UUID,
) -> None:
    row = (
        await db.execute(
            select(ProviderWorkspaceAuthorization).where(
                ProviderWorkspaceAuthorization.provider_kind == provider_kind,
                ProviderWorkspaceAuthorization.provider_config_id == provider_config_id,
                ProviderWorkspaceAuthorization.workspace_id == workspace_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        db.add(
            ProviderWorkspaceAuthorization(
                provider_kind=provider_kind,
                provider_config_id=provider_config_id,
                workspace_id=workspace_id,
                capability_scope=capability_scope,
                is_active=True,
                created_by_user_id=actor_id,
                reason="golden_seed_acceptance",
            )
        )
        return
    row.capability_scope = capability_scope
    row.is_active = True
    row.revoked_at = None
    row.revoked_by_user_id = None
    row.reason = "golden_seed_acceptance"


async def _upsert_golden_providers(
    db: AsyncSession,
    *,
    workspaces: list[Workspace],
    actor: User,
    secrets: GoldenSecrets,
) -> tuple[LLMConfig, MediaProviderConfig]:
    text_provider = (
        await db.execute(select(LLMConfig).where(LLMConfig.label == TEXT_PROVIDER_LABEL))
    ).scalar_one_or_none()
    if text_provider is None:
        text_provider = LLMConfig(
            label=TEXT_PROVIDER_LABEL,
            provider=secrets.text_provider,
        )
        db.add(text_provider)
    text_provider.provider = secrets.text_provider
    text_provider.api_key = encrypt_secret(secrets.text_api_key)
    text_provider.base_url = secrets.text_base_url
    text_provider.model_name = secrets.text_model
    text_provider.is_active = True
    text_provider.is_approved = True
    text_provider.secret_version = "enc:v1"
    text_provider.secret_redacted = True

    image_provider = (
        await db.execute(select(MediaProviderConfig).where(MediaProviderConfig.label == IMAGE_PROVIDER_LABEL))
    ).scalar_one_or_none()
    if image_provider is None:
        image_provider = MediaProviderConfig(provider=secrets.image_provider, label=IMAGE_PROVIDER_LABEL)
        db.add(image_provider)
    image_provider.provider = secrets.image_provider
    image_provider.provider_code = secrets.image_provider
    image_provider.provider_kind = "image"
    image_provider.display_name_internal = "Configured Image Provider"
    image_provider.credentials = encrypt_secret_map(
        {"api_key": secrets.image_api_key, "base_url": secrets.image_base_url}
    )
    image_provider.defaults = {"model": secrets.image_model}
    image_provider.is_active = True
    image_provider.is_internal_only = False
    image_provider.secret_version = "enc:v1"
    image_provider.secret_redacted = True
    await db.flush()

    for scene_key, model_type in GOLDEN_SCENE_BINDINGS:
        scene = (
            await db.execute(
                select(ModelSceneConfig).where(
                    ModelSceneConfig.scene_key == scene_key,
                    ModelSceneConfig.model_type == model_type,
                )
            )
        ).scalar_one_or_none()
        if scene is None:
            db.add(
                ModelSceneConfig(
                    scene_key=scene_key,
                    model_type=model_type,
                    config_id=text_provider.id,
                    model_name=secrets.text_model,
                )
            )
        else:
            scene.config_id = text_provider.id
            scene.model_name = secrets.text_model

    image_default = await db.get(MediaCapabilityDefault, "image_gen")
    if image_default is None:
        db.add(
            MediaCapabilityDefault(
                capability="image_gen",
                provider_config_id=image_provider.id,
                model_code=secrets.image_model,
            )
        )
    else:
        image_default.provider_config_id = image_provider.id
        image_default.model_code = secrets.image_model
        image_default.voice_id = None

    preset = (
        await db.execute(
            select(CapabilityPreset).where(
                CapabilityPreset.capability == "image_gen",
                CapabilityPreset.preset_name == IMAGE_PRESET_NAME,
            )
        )
    ).scalar_one_or_none()
    if preset is None:
        db.add(
            CapabilityPreset(
                capability="image_gen",
                preset_name=IMAGE_PRESET_NAME,
                provider_config_id=image_provider.id,
                model_code=secrets.image_model,
                is_default=True,
                is_active=True,
            )
        )
    else:
        preset.provider_config_id = image_provider.id
        preset.model_code = secrets.image_model
        preset.is_default = True
        preset.is_active = True

    for workspace in workspaces:
        await _upsert_provider_authorization(
            db,
            provider_kind=LLM_PROVIDER_KIND,
            provider_config_id=text_provider.id,
            workspace_id=workspace.id,
            capability_scope=["text_llm", "vision_llm"],
            actor_id=actor.id,
        )
        await _upsert_provider_authorization(
            db,
            provider_kind=MEDIA_PROVIDER_KIND,
            provider_config_id=image_provider.id,
            workspace_id=workspace.id,
            capability_scope=["image_gen"],
            actor_id=actor.id,
        )
    await db.flush()
    return text_provider, image_provider


async def _store_marker(db: AsyncSession, source: Workspace, clone: Workspace) -> None:
    value = {
        "version": 1,
        "source_workspace_id": str(source.id),
        "clone_workspace_id": str(clone.id),
    }
    row = (
        await db.execute(select(SystemSetting).where(SystemSetting.key == GOLDEN_MARKER_KEY))
    ).scalar_one_or_none()
    if row is None:
        db.add(SystemSetting(key=GOLDEN_MARKER_KEY, value=value))
    else:
        row.value = value


async def _seed_dam_projection(
    db: AsyncSession,
    *,
    source: Workspace,
    clone: Workspace,
    users: list[User],
) -> dict[str, Any]:
    """Create deterministic DAM capability projections for Golden Seed.

    The rows live in the DAM schema of the same PostgreSQL instance and are
    intentionally written through the existing Golden Seed transaction. They
    are real IAM projection facts used by the signed proxy flow, not an HTTP
    stub or a browser fixture. OSS objects are not created here.
    """
    workspaces = [source, clone]
    # The curated graph may come from a previous acceptance run with a
    # different remote projection. Clear that old binding before the strict
    # manifest apply; the import service still rejects all partial/conflicting
    # rows after this explicit reset point.
    for workspace in workspaces:
        workspace.dam_workspace_id = None
        workspace.dam_binding_enabled = False
        workspace.dam_binding_verified_at = None
    await db.flush()
    for user in users:
        user.dam_actor_id = None
        user.dam_binding_enabled = False
        user.dam_binding_verified_at = None
    await db.flush()
    dam_workspace_ids = {
        workspace.id: uuid5(NAMESPACE_URL, f"golden-dam-workspace:{workspace.id}")
        for workspace in workspaces
    }
    # Both Golden Workspaces sell both domains.  The DAM mapping for
    # ``workspace_admin`` is overridden per Workspace so the five Content
    # identities end up with five *distinct* DAM roles: the default function
    # collapses ``super_admin`` and ``workspace_admin`` onto ``dam_admin``.
    dam_role_overrides: dict[UUID, dict[str, str]] = {
        source.id: {"workspace_admin": "dam_operator"},
        clone.id: {"workspace_admin": "dam_editor", "content_user": "dam_copywriter"},
    }
    # ``content_role='none'`` cannot be derived from the default function, so the
    # pure-DAM identity names its role explicitly -- exactly the shape a
    # ``access='dam'`` account has in the product.
    explicit_dam_roles = {"golden.dam-only@golden.internal": "dam_admin"}
    # The pure-Content identity is the ``access='content'`` boundary: it must
    # never receive a DAM projection.
    content_only_emails = {"golden.content-only@golden.internal"}

    def _dam_role_for(user: User, workspace_id: UUID) -> str | None:
        if user.email in content_only_emails:
            return None
        return resolve_dam_role(
            user.content_role,
            explicit=explicit_dam_roles.get(user.email),
            role_overrides=dam_role_overrides.get(workspace_id, {}),
        )

    await db.execute(delete(WorkspaceDomainGrant))
    for workspace in workspaces:
        db.add(
            WorkspaceDomainGrant(
                workspace_id=workspace.id, domain="content", enabled=True, role_overrides={}
            )
        )
        db.add(
            WorkspaceDomainGrant(
                workspace_id=workspace.id,
                domain="dam",
                enabled=True,
                role_overrides=dam_role_overrides.get(workspace.id, {}),
            )
        )
    await db.flush()
    actor_ids = {
        user.id: uuid5(NAMESPACE_URL, f"golden-dam-actor:{user.id}") for user in users
    }
    verified_at = dt.datetime(2026, 9, 6, 0, 0, tzinfo=dt.timezone.utc)

    for workspace in workspaces:
        dam_workspace_id = dam_workspace_ids[workspace.id]
        await db.execute(
            text(
                """
                INSERT INTO dam.workspaces (id, name, content_enabled, status)
                VALUES (:id, :name, true, 'active')
                ON CONFLICT (id) DO UPDATE
                SET name = EXCLUDED.name, content_enabled = true, status = 'active'
                """
            ),
            {"id": dam_workspace_id, "name": f"{workspace.name} · DAM"},
        )

    for user in users:
        if _dam_role_for(user, user.workspace_id) is None:
            continue
        actor_id = actor_ids[user.id]
        await db.execute(
            text(
                """
                INSERT INTO dam.users (id, email, display_name, is_super_admin, status)
                VALUES (:id, :email, :display_name, :is_super_admin, 'active')
                ON CONFLICT (id) DO UPDATE
                SET email = EXCLUDED.email, display_name = EXCLUDED.display_name,
                    is_super_admin = EXCLUDED.is_super_admin, status = 'active'
                """
            ),
            {
                "id": actor_id,
                "email": user.email,
                "display_name": user.email.split("@", 1)[0],
                "is_super_admin": user.content_role == "super_admin",
            },
        )

    for user in users:
        target_workspaces = workspaces if user.content_role == "super_admin" else [
            workspace for workspace in workspaces if workspace.id == user.workspace_id
        ]
        for workspace in target_workspaces:
            dam_role = _dam_role_for(user, workspace.id)
            if dam_role is None:
                continue
            await db.execute(
                text(
                    """
                    INSERT INTO dam.workspace_members
                        (id, user_id, workspace_id, dam_role, content_role)
                    VALUES (:id, :user_id, :workspace_id, :dam_role, 'none')
                    ON CONFLICT (user_id, workspace_id) DO UPDATE
                    SET dam_role = EXCLUDED.dam_role, content_role = 'none'
                    """
                ),
                {
                    "id": uuid5(
                        NAMESPACE_URL,
                        f"golden-dam-membership:{actor_ids[user.id]}:{dam_workspace_ids[workspace.id]}",
                    ),
                    "user_id": actor_ids[user.id],
                    "workspace_id": dam_workspace_ids[workspace.id],
                    "dam_role": dam_role,
                },
            )

    manifest_rows: list[dict[str, Any]] = []
    for user in users:
        if user.email == "golden.content-only@golden.internal":
            continue
        if user.content_role == "super_admin":
            # The same global actor can switch explicitly between Workspaces;
            # one source binding is sufficient and avoids duplicate remote
            # Actor identity in the strict manifest.
            target_workspace = source
        else:
            target_workspace = next(
                workspace for workspace in workspaces if workspace.id == user.workspace_id
            )
        manifest_rows.append(
            {
                "local_user_id": str(user.id),
                "local_workspace_id": str(target_workspace.id),
                "dam_actor_id": str(actor_ids[user.id]),
                "dam_workspace_id": str(dam_workspace_ids[target_workspace.id]),
                "enabled": True,
                "verified_at": verified_at.isoformat().replace("+00:00", "Z"),
            }
        )
    raw_manifest = json.dumps(
        {
            "schema_version": "content-dam-bindings.v1",
            "generated_at": verified_at.isoformat().replace("+00:00", "Z"),
            "bindings": manifest_rows,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    actor = next(user for user in users if user.content_role == "super_admin")
    result = await import_dam_bindings(
        db,
        raw_manifest=raw_manifest,
        apply=True,
        actor=actor,
    )
    return {"rows": result.row_count, "result": result.result}


async def _reset_dam_acceptance_graph(db: AsyncSession) -> None:
    """Clear only DAM acceptance projection/business rows before reseeding.

    Golden Seed is an explicit destructive reset of the local acceptance
    database. Deleting child rows first keeps the existing DAM foreign-key
    graph valid and prevents stale runtime actors from widening authorization.
    """
    await db.execute(
        text(
            "TRUNCATE TABLE dam.integration_outbox, dam.request_receipts, "
            "dam.media_script_relations, dam.media_tags, dam.review_tasks, "
            "dam.finished_videos, dam.upload_tasks, dam.media_files, "
            "dam.tag_options, dam.tag_dimensions, dam.dam_proposals, "
            "dam.workspace_members, dam.users, dam.workspaces CASCADE"
        )
    )
    await db.flush()


async def curate(secrets: GoldenSecrets, *, apply: bool) -> dict[str, Any]:
    if not apply:
        raise GoldenSeedError("Golden Seed 变更数据库，必须显式传入 --apply")
    if not secrets.account_password:
        raise GoldenSeedError("Golden Seed 验收账号密码尚未注入私有卷")

    async with async_session_factory() as db:
        async with db.begin():
            source = await _select_source_workspace(db)
            source_id = source.id
            stale_ids = await _ids(db, Workspace, Workspace.id, Workspace.id != source_id)
            await _purge_workspace_graphs(db, stale_ids)
            source = await db.get(Workspace, source_id)
            await _curate_source_graph(db, source.id)
            clone = await _clone_workspace_graph(db, source)
            await db.execute(delete(TaskRun))
            await db.execute(delete(InboundDamReceipt))
            await db.execute(delete(ContentAuditRecord))
            await db.execute(delete(UsageEvent))
            await db.execute(delete(McpToken))
            await _reset_provider_plane(db)
            actor = await _replace_users(db, [source, clone], secrets.account_password)
            users = await _rows(db, User, User.is_active.is_(True))
            await _reset_dam_acceptance_graph(db)
            dam_projection = await _seed_dam_projection(
                db, source=source, clone=clone, users=users
            )
            await _upsert_golden_providers(
                db, workspaces=[source, clone], actor=actor, secrets=secrets
            )
            await _store_marker(db, source, clone)
        result = await verify(db)
        result["dam_projection"] = dam_projection
        return result


async def provision(secrets: GoldenSecrets) -> dict[str, Any]:
    async with async_session_factory() as db:
        async with db.begin():
            workspaces = await _rows(db, Workspace)
            if len(workspaces) != 2 or any(not workspace.is_active for workspace in workspaces):
                raise GoldenSeedError("Provider 配置只允许在包含两个 Golden Workspace 的数据库执行")
            actor = (
                await db.execute(
                    select(User).where(
                        User.content_role == "super_admin",
                        User.is_active.is_(True),
                        User.content_role != "none",
                    )
                )
            ).scalar_one_or_none()
            if actor is None:
                raise GoldenSeedError("Golden Seed 缺少启用的 super_admin 账号")
            await _upsert_golden_providers(
                db, workspaces=workspaces, actor=actor, secrets=secrets
            )
        return await verify(db)


async def verify(db: AsyncSession) -> dict[str, Any]:
    workspaces = await _rows(db, Workspace)
    users = await _rows(db, User)
    if len(workspaces) != 2 or len(users) != 7:
        raise GoldenSeedError(
            f"Golden Seed 租户或用户数量不符合验收模型（workspaces={len(workspaces)}, users={len(users)}）"
        )
    if any(not workspace.is_active for workspace in workspaces):
        raise GoldenSeedError("Golden Seed 不得保留停用的废弃 Workspace")
    if any(not user.is_active for user in users):
        raise GoldenSeedError("Golden Seed 不得保留停用的废弃验收用户")
    roles = [user.content_role for user in users]
    if roles.count("super_admin") != 1 or roles.count("workspace_admin") != 2 or roles.count("content_user") != 3 or roles.count("none") != 1:
        raise GoldenSeedError("Golden Seed 角色矩阵不符合验收模型")
    # The two pure-domain identities are deliberate boundaries, not members of the
    # cross-domain graph, so the per-Workspace "exactly one" rule must ignore them.
    boundary_emails = {"golden.content-only@golden.internal", "golden.dam-only@golden.internal"}
    for workspace in workspaces:
        if sum(user.workspace_id == workspace.id and user.content_role == "workspace_admin" for user in users) != 1:
            raise GoldenSeedError("Golden Seed Workspace 管理员关系不完整")
        if sum(
            user.workspace_id == workspace.id
            and user.content_role == "content_user"
            and user.email not in boundary_emails
            for user in users
        ) != 1:
            raise GoldenSeedError("Golden Seed 内容用户关系不完整")
    dam_users = await db.execute(text("SELECT count(*) FROM dam.users"))
    dam_count = int(dam_users.scalar_one())
    if dam_count != 6:
        raise GoldenSeedError(f"DAM projection 用户数量不符合验收模型（users={dam_count}）")
    pending = await db.execute(text("SELECT count(*) FROM dam.workspace_members WHERE dam_role = 'dam_pending'"))
    if int(pending.scalar_one()) != 0:
        raise GoldenSeedError("Golden Seed 不得保留 dam_pending 业务成员")
    # Pure-domain boundaries: exactly one of each, and mutually exclusive.
    content_only = next((u for u in users if u.email == "golden.content-only@golden.internal"), None)
    dam_only = next((u for u in users if u.email == "golden.dam-only@golden.internal"), None)
    if content_only is None or dam_only is None:
        raise GoldenSeedError("Golden Seed 缺少纯 Content 或纯 DAM 边界身份")
    if content_only.content_role == "none":
        raise GoldenSeedError("Golden Seed 纯 Content 身份必须持有 Content 角色")
    if dam_only.content_role != "none":
        raise GoldenSeedError("Golden Seed 纯 DAM 身份必须未开通 Content 域")
    for boundary, must_exist, label in (
        (content_only, False, "纯 Content 身份"),
        (dam_only, True, "纯 DAM 身份"),
    ):
        exists = int(
            (
                await db.execute(
                    text("SELECT count(*) FROM dam.users WHERE email = :email"),
                    {"email": boundary.email},
                )
            ).scalar_one()
        ) > 0
        if exists is not must_exist:
            expectation = "必须" if must_exist else "不得"
            raise GoldenSeedError(f"Golden Seed {label}在 DAM 侧的投影{expectation}存在")
    historical_task_runs = await _count(db, TaskRun, TaskRun.entity_type != "system")
    system_task_runs = await _count(db, TaskRun, TaskRun.entity_type == "system")
    orphans, unresolved_task_run_types = await _orphan_task_runs(db)
    if orphans:
        sample = ", ".join(f"{row.entity_type}/{row.entity_id}" for row in orphans[:3])
        raise GoldenSeedError(
            f"Golden Seed 不得保留孤儿 TaskRun（{len(orphans)} 条：{sample}）"
        )
    stalled_task_runs = await _count(
        db,
        TaskRun,
        TaskRun.entity_type != "system",
        TaskRun.status.in_(("pending", "running")),
    )
    if stalled_task_runs:
        raise GoldenSeedError(f"Golden Seed 不得保留未终态的 TaskRun（{stalled_task_runs} 条）")
    text_provider = (
        await db.execute(select(LLMConfig).where(LLMConfig.label == TEXT_PROVIDER_LABEL))
    ).scalar_one_or_none()
    image_provider = (
        await db.execute(select(MediaProviderConfig).where(MediaProviderConfig.label == IMAGE_PROVIDER_LABEL))
    ).scalar_one_or_none()
    if not text_provider or not image_provider or not text_provider.api_key or not image_provider.credentials:
        raise GoldenSeedError("Golden Seed Provider 未完整配置")
    for workspace in workspaces:
        await assert_provider_authorized(
            db,
            provider_kind=LLM_PROVIDER_KIND,
            provider_config_id=text_provider.id,
            workspace_id=workspace.id,
            capability="text_llm",
        )
        await assert_provider_authorized(
            db,
            provider_kind=LLM_PROVIDER_KIND,
            provider_config_id=text_provider.id,
            workspace_id=workspace.id,
            capability="vision_llm",
        )
        await assert_provider_authorized(
            db,
            provider_kind=MEDIA_PROVIDER_KIND,
            provider_config_id=image_provider.id,
            workspace_id=workspace.id,
            capability="image_gen",
        )
    marker = await _golden_marker(db)
    if marker is None:
        raise GoldenSeedError("Golden Seed 缺少可追溯的源与副本标识")
    try:
        source_id = UUID(marker["source_workspace_id"])
        clone_id = UUID(marker["clone_workspace_id"])
    except ValueError as exc:
        raise GoldenSeedError("Golden Seed 溯源标识无效") from exc
    if {source_id, clone_id} != {workspace.id for workspace in workspaces}:
        raise GoldenSeedError("Golden Seed 溯源标识与 Workspace 图不一致")
    counts = await _workspace_score(db, source_id)
    clone_counts = await _workspace_score(db, clone_id)
    for key in (
        "offers",
        "creations",
        "brandkits",
        "knowledge",
        "strategy_units",
        "simulation_reviews",
        "publishing_jobs",
        "platform_accounts",
    ):
        if counts[key] != clone_counts[key]:
            raise GoldenSeedError("Golden Seed 副本业务关系不完整")
    return {
        "status": "ready",
        "workspaces": len(workspaces),
        "users": len(users),
        "dam_users": dam_count,
        "task_runs": historical_task_runs,
        "orphan_task_runs": 0,
        "stalled_task_runs": 0,
        # Entity types this check could not resolve. Non-empty is a prompt to add
        # them to TASK_RUN_ENTITY_MODELS, NOT a gate failure -- see the docstring.
        "unresolved_task_run_types": unresolved_task_run_types,
        "system_task_runs": system_task_runs,
        "providers": {"text": True, "vision": True, "image": True},
        "source_business_counts": counts,
        "clone_business_counts": clone_counts,
    }


async def verify_network(secrets: GoldenSecrets) -> dict[str, str]:
    await validate_llm_connection(
        secrets.text_api_key,
        secrets.text_base_url,
        secrets.text_model,
        provider=secrets.text_provider,
    )
    provider = get_image_provider(
        secrets.image_provider,
        {"api_key": secrets.image_api_key, "base_url": secrets.image_base_url},
        model=secrets.image_model,
    )
    await provider.generate_image(
        GenerateImageRequest(
            prompt="Golden Seed provider acceptance: a minimal abstract color field, no text.",
            aspect_ratio="1:1",
            quality="medium",
        )
    )
    return {"text": "passed", "image": "passed"}


async def _run(args: argparse.Namespace) -> dict[str, Any]:
    secrets = load_private_secrets(Path(args.secrets_file))
    if args.command in {"build", "curate"}:
        return await curate(secrets, apply=args.apply)
    if args.command == "provision":
        return await provision(secrets)
    async with async_session_factory() as db:
        result = await verify(db)
    if args.command == "verify-network":
        result["network"] = await verify_network(secrets)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=("build", "curate", "provision", "verify", "verify-network")
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--secrets-file", default=str(PRIVATE_SECRETS_PATH))
    args = parser.parse_args()
    if args.command == "build":
        args.apply = True
    try:
        result = asyncio.run(_run(args))
    except GoldenSeedError as exc:
        raise SystemExit(f"golden-seed: {exc}") from None
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
