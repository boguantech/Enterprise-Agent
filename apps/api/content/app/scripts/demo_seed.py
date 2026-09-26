"""Idempotent demo dataset for the unified platform.

Why this exists
---------------
The acceptance/QA databases carry real business data, but a demo walkthrough
still hits a lot of empty surfaces (no enterprise-scoped knowledge, no KOLs, no
prediction snapshots, no DAM media).  Those gaps were previously filled by an
off-repo script, which made the dataset impossible to reproduce or restore.

This module is the in-repo replacement.  It follows the same conventions as
``app/scripts/golden_seed.py`` (direct model writes, explicit CLI, a ``verify``
command) and adds two properties golden_seed does not need:

* **Deterministic identity** — every row's primary key is ``uuid5`` derived from
  a fixed namespace plus its natural key, so re-running is an upsert rather than
  a duplicate insert.  Nothing in the UI reveals that a row was seeded, because
  the caller decided the dataset *is* the demo's real data.
* **Author correction** — ``golden_seed build`` runs ``DELETE FROM users`` and
  recreates the seven golden users with new UUIDs, which dangles every
  ``created_by_user_id`` that pointed at the old ones.  Seeding resolves those
  columns to the *current* golden user on every run instead of skipping the row.

Scope of this slice
-------------------
Knowledge only.  It is first because the current dataset has 32 items that are
**all** ``scope_type='offer'`` and not one ``selling_point``, while
``OFFER_COVERAGE_MISSING_LABELS`` lists 核心卖点 — so the offer completeness
surface is permanently short one category no matter how much offer-scoped
knowledge exists.

Run with::

    python -m app.scripts.demo_seed build
    python -m app.scripts.demo_seed verify
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
from sqlalchemy import case, or_, select, text

from app.adapters.dam_contract import DamContractError, get_dam_contract_client
from app.adapters.storage import LocalStorageAdapter
from app.application.asset_service import AssetService
from app.application.dam_identity_service import DamBindingError, dam_binding_resolver
from app.config import settings
from app.database import async_session_factory
from app.models.asset import Asset
from app.models.asset_slice import AssetSlice
from app.models.assistant_message import AssistantMessage
from app.models.assistant_thread import AssistantThread
from app.models.image_generation_job import ImageGenerationJob
from app.models.knowledge_item import KnowledgeItem
from app.models.kol_profile import KOLProfile
from app.models.memory_entry import MemoryEntry
from app.models.offer import Offer
from app.models.strategy_simulation import StrategyLearningWeight
from app.models.topic_plan import TopicPlan
from app.models.usage_event import UsageEvent
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_kol_relation import WorkspaceKOLRelation
from app.schemas.dam_integration import DamActorBinding, DamUploadTaskCreate

# Fixed namespace — never change it, or every seeded row gets a new identity and
# the next run duplicates the whole dataset.
DEMO_NAMESPACE = uuid.UUID("6f2c1a44-9d1e-4c3b-8a77-0a5e2b7c9d10")

# The nine values the API accepts for ``knowledge_type`` and the UI renders
# labels for (``frontend/src/lib/content-labels.ts``).  Every dataset must cover
# all nine, otherwise the offer-coverage surface reports a permanent gap.
KNOWLEDGE_TYPES = (
    "brand",
    "audience",
    "scenario",
    "pain_point",
    "selling_point",
    "objection",
    "proof",
    "faq",
    "general",
)

# Hand-written, static text.  Deliberately not LLM-generated: the seeder has to
# be deterministic and reviewable, and generating at seed time would make every
# rebuild produce a different dataset.
WORKSPACE_KNOWLEDGE: tuple[tuple[str, str, str], ...] = (
    (
        "brand",
        "品牌语气与用词基线",
        "对外表达统一使用「我们」而非「本公司」；不写绝对化用语（最、第一、唯一）；"
        "产品名首次出现写全称，之后可用简称；涉及价格一律写「到店咨询」，不写具体数字。",
    ),
    (
        "audience",
        "核心客群画像",
        "25-38 岁一二线城市白领与年轻家庭，工作日午间与晚间通勤时段活跃；"
        "决策链短、复购靠口味记忆而非折扣，对「现做现拌」这类可感知工艺敏感。",
    ),
    (
        "scenario",
        "高频使用场景",
        "工作日下午四点的办公室加餐；周末家庭简餐；门店附近三公里内的下班顺路自取。"
        "三个场景的内容侧重不同：办公室看轻负担，家庭看份量与分享，自取看到店便利。",
    ),
    (
        "pain_point",
        "用户抱怨清单",
        "外卖到手后菜叶出水；轻食吃两小时就饿；看图下单但到手份量与预期不符；"
        "高峰期等餐时间不可控。内容里不要回避这四点。",
    ),
    (
        "selling_point",
        "核心卖点：现拌工艺",
        "沙拉在出餐前 30 秒才拌汁，酱汁不与菜叶长时间接触，这是「到手不发水」的直接原因，"
        "也是复购率的解释。所有产品内容都可以回到这一点。",
    ),
    (
        "objection",
        "异议：为什么比便利店贵",
        "差价的解释不是「更健康」这种空话，而是当日鲜配蔬菜的损耗率与废弃成本 —— "
        "便利店货架的沙拉是预包装长保鲜期，我们的蔬菜当天到货当天用完。",
    ),
    (
        "proof",
        "信任证据：门店与产能",
        "现有直营门店黄龙店已稳定营业超过两个季度；中央厨房每日凌晨配送，"
        "门店当日未售完蔬菜直接报废并记录，这项记录可以现场查看。",
    ),
    (
        "faq",
        "常见问题",
        "可以提前一天预订团餐吗 —— 可以，30 份起订；"
        "能不能不要酱 —— 可以，但会影响口感，建议单独装；"
        "有没有无麸质选项 —— 目前主食以荞麦面为主，具体以当日菜单为准。",
    ),
    (
        "general",
        "品牌背景资料",
        "品牌起步于社区店，靠门店回头客积累口碑，没有做过大规模投放。"
        "对外沟通避免使用「连锁」「集团」等词，规模表述以实际门店数为准。",
    ),
)

# Offer-scoped extras.  The existing 32 offer-scoped rows already cover six of
# the nine types; ``selling_point`` is the one the coverage check looks for and
# the one that is missing everywhere.
OFFER_KNOWLEDGE: tuple[tuple[str, str, str], ...] = (
    (
        "selling_point",
        "单品卖点：与门店工艺一致",
        "该单品的配方与门店同源，酱汁分装、出餐前现拌，外送与堂食口感差异控制在最小范围。",
    ),
)


def stable_id(*parts: Any) -> uuid.UUID:
    """Deterministic primary key for a seeded row.

    ``uuid5`` over a fixed namespace plus the natural key.  Stable across runs
    and machines, which is what makes the seeder an upsert instead of an
    append-only script.
    """
    return uuid.uuid5(DEMO_NAMESPACE, "|".join(str(part) for part in parts))


# Read-only media cache produced by scripts/demo-assets-fetch.ps1. Mounted into
# the container at /demo-assets.
ASSETS_CACHE_DIR = Path(os.environ.get("DEMO_ASSETS_CACHE", "/demo-assets"))

# Ordered keyword rules mapping a stored file name onto a cached image. Order
# matters: `coldbrew-desk` must resolve as a coffee shot, not as a desk.
ASSET_IMAGE_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("coldbrew", "coffee", "latte", "drink"), "cold-brew.png"),
    (("logo", "brand"), "storefront.png"),
    (("store", "shop", "front"), "restaurant-interior.png"),
    (("desk", "office"), "office-desk.png"),
    (("salad", "bowl", "meal", "food"), "salad-bowl.png"),
)
ASSET_IMAGE_DEFAULT = "salad-bowl.png"


def asset_image_name(stored_name: str) -> str:
    """Pick a cached image for a stored asset file name."""
    lowered = stored_name.lower()
    for keywords, image in ASSET_IMAGE_RULES:
        if any(keyword in lowered for keyword in keywords):
            return image
    return ASSET_IMAGE_DEFAULT


async def repair_asset_binaries() -> dict[str, Any]:
    """Re-materialise missing asset files at the paths the database already uses.

    Background: the containers were recreated onto a fresh ``/app/uploads``
    volume while the previous binaries lived in the old container's writable
    layer, so most asset rows now reference files that 404.  Rewriting the *same*
    paths — rather than creating new rows — keeps every title, tag and offer
    association intact, which is why the repair targets ``storage_uri`` and
    ``preview_uri`` verbatim instead of inventing new names.
    """
    base = Path(settings.STORAGE_BASE_PATH)
    summary: dict[str, Any] = {"checked": 0, "restored": 0, "present": 0, "unsourceable": []}
    async with async_session_factory() as db:
        rows = (await db.execute(select(Asset))).scalars().all()
        for asset in rows:
            summary["checked"] += 1
            for uri in (asset.storage_uri, asset.preview_uri):
                if not uri:
                    continue
                target = base / uri
                if target.exists():
                    summary["present"] += 1
                    continue
                source = ASSETS_CACHE_DIR / asset_image_name(Path(uri).name)
                if not source.exists():
                    summary["unsourceable"].append(str(uri))
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                summary["restored"] += 1
    return summary


async def _active_workspaces(db) -> list[Workspace]:
    rows = await db.execute(select(Workspace).where(Workspace.is_active.is_(True)).order_by(Workspace.name))
    return list(rows.scalars().all())


async def _upsert_knowledge(
    db,
    *,
    scope_type: str,
    scope_id: uuid.UUID,
    knowledge_type: str,
    title: str,
    content: str,
) -> str:
    """Create or refresh one knowledge row.

    Identity comes from (scope, type, title) so a re-run updates the text in
    place rather than inserting a second copy.  Returns ``created`` or
    ``updated`` for the run summary.
    """
    row_id = stable_id("knowledge", scope_type, scope_id, knowledge_type, title)
    row = await db.get(KnowledgeItem, row_id)
    if row is None:
        db.add(
            KnowledgeItem(
                id=row_id,
                scope_type=scope_type,
                scope_id=scope_id,
                knowledge_type=knowledge_type,
                title=title,
                content_raw=content,
                source_type="manual",
                language="zh-CN",
                confidence=0.9,
                tags_json={"seeded": True},
            )
        )
        return "created"
    row.content_raw = content
    row.knowledge_type = knowledge_type
    row.source_type = "manual"
    row.language = "zh-CN"
    row.confidence = 0.9
    return "updated"


# ---------------------------------------------------------------------------
# Surfaces beyond knowledge
# ---------------------------------------------------------------------------

# Creator-side KOL roster.  Platform values match what the frontend alias table
# understands (``contentPlatformLabel``), so the list renders with real names.
KOL_ROSTER: tuple[dict[str, Any], ...] = (
    {"platform": "xiaohongshu", "handle": "qingye_kitchen", "display_name": "青野厨房", "niche": "轻食探店", "follower_count": 128000, "avg_views": 41000, "engagement_rate": 0.061, "region": "杭州", "price_tier": "mid", "tags": ["探店", "轻食", "实拍"]},
    {"platform": "xiaohongshu", "handle": "zaoba_life", "display_name": "早八生活指南", "niche": "通勤饮食", "follower_count": 76000, "avg_views": 23000, "engagement_rate": 0.074, "region": "上海", "price_tier": "low", "tags": ["通勤", "效率", "早餐"]},
    {"platform": "douyin", "handle": "shiguang_food", "display_name": "食光记录", "niche": "美食制作", "follower_count": 245000, "avg_views": 88000, "engagement_rate": 0.052, "region": "南京", "price_tier": "high", "tags": ["制作过程", "特写", "ASMR"]},
    {"platform": "douyin", "handle": "coldbrew_lab", "display_name": "冷萃实验室", "niche": "咖啡饮品", "follower_count": 91000, "avg_views": 31000, "engagement_rate": 0.068, "region": "成都", "price_tier": "mid", "tags": ["咖啡", "测评", "口播"]},
    {"platform": "wechat_official_account", "handle": "brand_story", "display_name": "品牌观察笔记", "niche": "品牌叙事", "follower_count": 34000, "avg_views": 9800, "engagement_rate": 0.089, "region": "北京", "price_tier": "high", "tags": ["长文", "品牌", "访谈"]},
    {"platform": "xiaohongshu", "handle": "store_owner_diary", "display_name": "店主日记", "niche": "门店经营", "follower_count": 58000, "avg_views": 17000, "engagement_rate": 0.081, "region": "杭州", "price_tier": "low", "tags": ["创业", "门店", "日常"]},
)

KOL_RELATION_STATUS = ("active", "active", "active", "paused", "prospect", "active")

TOPIC_PLAN_TITLES: tuple[tuple[str, str, str], ...] = (
    ("kb", "为什么我们的沙拉到手不发水", "现拌工艺", "从酱汁与菜叶的接触时间讲起，用一张对比图收尾。"),
    ("kb", "早八出门前的 30 秒解决方案", "通勤效率", "把备餐流程压缩到 30 秒，重点写时间线而不是配方。"),
    ("trend_bridge", "入夏第一杯冷萃怎么选", "季节性热点", "借入夏话题讲冷萃与冰美式的差异，避免踩价格战。"),
    ("kb", "三张图看懂我们的蔬菜周转", "供应链透明度", "用当日到货、当日用完、未售报废三个数字建立信任。"),
    ("kb", "为什么比便利店贵三块钱", "异议处理", "直面无解质疑，讲损耗率，不讲「更健康」。"),
    ("trend_bridge", "办公室抽屉里的小确幸", "午后加餐场景", "以真实工位照片切入，落到轻负担与分享。"),
)

IMAGE_JOB_MODES = ("brief", "poster", "cover")
IMAGE_JOB_PROVIDERS = ("async_image", "gpt_image")

MEMORY_SEEDS: tuple[tuple[str, str, str, str], ...] = (
    ("all", "preference", "accepted", "所有对外文案不要使用「极致」「匠心」这类空形容词。"),
    ("all", "prohibition", "accepted", "不要在任何内容里承诺配送时效，只写「当日」级别。"),
    ("topic", "preference", "accepted", "选题优先写具体场景，不写行业趋势。"),
    ("script", "rule", "accepted", "脚本前 3 秒必须出现具体物件或动作，不要开场白。"),
    ("image", "preference", "accepted", "图片偏好自然光实拍，不要棚拍白底。"),
    ("all", "preference", "candidate", "可以尝试用第一人称讲门店日常，待验证效果。"),
    ("all", "preference", "rejected", "曾尝试用夸张标题，效果不好，不再使用。"),
    ("topic", "rule", "accepted", "涉及价格一律写「到店咨询」。"),
)

ASSISTANT_SCRIPT: tuple[tuple[str, str], ...] = (
    ("user", "帮我看下这个商品现在的知识覆盖还缺什么？"),
    ("assistant", "读了当前商品的知识与素材：核心卖点、使用场景和目标受众都已有条目；"
                  "缺口在「信任证据」下的第三方检测类内容，以及三张以上的实拍素材。"),
    ("user", "信任证据先不加了，把内容方向整理一下。"),
    ("assistant", "当前有 3 个内容方向，覆盖轻食正餐、通勤早餐和门店日常三条线；"
                  "其中门店日常的素材准备度最低，建议先补素材再出选题。"),
    ("user", "记一下，以后别写极致匠心这类词。"),
    ("assistant", "已记下这条偏好，后续生成会遵守。它会先进入候选，你确认后长期生效。"),
)

USAGE_CAPABILITIES = ("text_llm", "vision_llm", "image_gen", "tts")

ASSET_SLICE_SCRIPTS: tuple[tuple[str, int, int, str], ...] = (
    ("hook", 0, 3000, "开场直接给成品特写，不做铺垫。"),
    ("proof", 3000, 9000, "中段给蔬菜周转与拌制动作，落到可验证的细节。"),
)

# ---------------------------------------------------------------------------
# DAM domain constants (decisions D30/D31 in
# docs/playbook/browser-click-acceptance-human.md)
# ---------------------------------------------------------------------------

# D31 budget for the media-ish tables.  Split across the DAM-bound Workspaces
# so the *total* stays inside the 30-50 band whatever the Workspace count is.
DAM_MEDIA_TOTAL = 42
DAM_OBJECT_TIMEOUT_SECONDS = 60

# DAM presigns uploads against the *browser* endpoint (``STORAGE_PUBLIC_ENDPOINT``,
# ``http://localhost:9000`` here), which is the host loopback and not reachable
# from inside this container.  SigV4's POST-policy signature covers the policy
# document, not the Host, so replaying the same signed form against the
# container-internal endpoint stores the object under the key DAM minted.
DAM_STORAGE_INTERNAL_NETLOC = os.environ.get("DEMO_DAM_STORAGE_NETLOC", "minio:9000")

# 5 dimensions x 4 options.  ``地域维度`` is the one name DAM treats specially:
# ``update_media_tags`` resolves city tags through it, so its options are the
# values a city tag may take.
DAM_TAG_DIMENSIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "地域维度",
        "order": 1,
        "ai_prompt": "判断画面拍摄或指向的城市。只输出城市名，不输出省份或描述。",
        "options": ("杭州", "上海", "成都", "南京"),
    },
    {
        "name": "内容风格",
        "order": 2,
        "ai_prompt": "判断画面的表达方式：实拍、对比图、文字卡片或过程特写。",
        "options": ("实拍", "对比图", "文字卡片", "过程特写"),
    },
    {
        "name": "使用场景",
        "order": 3,
        "ai_prompt": "判断画面适用的消费场景：门店堂食、办公室加餐、通勤路上或家庭餐桌。",
        "options": ("门店堂食", "办公室加餐", "通勤路上", "家庭餐桌"),
    },
    {
        "name": "季节",
        "order": 4,
        "ai_prompt": "判断画面呈现的季节。判断不了时不要猜，留空。",
        "options": ("春季", "夏季", "秋季", "冬季"),
    },
    {
        "name": "素材类型",
        "order": 5,
        "ai_prompt": "判断素材在内容生产中的角色：主视觉、细节图、环境图或人物出镜。",
        "options": ("主视觉", "细节图", "环境图", "人物出镜"),
    },
)

# Dimensions whose options are attached as structured ``manual`` tags.  地域 is
# excluded on purpose: DAM routes city values through ``MediaTagUpdateRequest.city``
# and skips region options in ``tag_option_ids``.
DAM_TAGGED_DIMENSIONS: tuple[str, ...] = ("内容风格", "使用场景", "季节", "素材类型")
DAM_CITY_OPTIONS: tuple[str, ...] = ("杭州", "上海", "成都", "南京")

# (title, slug, extension, content_type, folder_name, demo asset, note)
# ``folder_name`` carries the hierarchy DAM's folder list splits on
# (``normalize_folder_name``), so the tree has depth instead of one flat bucket.
DAM_MEDIA_SPECS: tuple[tuple[str, str, str, str, str, str, str], ...] = (
    ("门店主视觉晨间光", "storefront-morning", "png", "image/png", "门店实拍/主视觉", "storefront.png",
     "黄龙店早班时段，自然光下的门头与橱窗。"),
    ("门店环境下午时段", "storefront-afternoon", "png", "image/png", "门店实拍/环境", "restaurant-interior.png",
     "座位区在下午三点前后的实际客流状态。"),
    ("现拌出餐过程记录", "prep-process", "mp4", "video/mp4", "产品图/过程", "clip-store.mp4",
     "出餐前 30 秒拌汁的过程记录，用于「到手不发水」的解释。"),
    ("沙拉白底主图", "salad-hero", "png", "image/png", "产品图/细节", "salad-bowl.png",
     "主图专用白底构图，保留菜叶与酱汁分层。"),
    ("冷萃风味说明单页", "coldbrew-sheet", "pdf", "application/pdf", "活动素材/夏季", "demo-01.pdf",
     "冷萃与冰美式的差异说明，用于到店咨询场景。"),
    ("办公室工位加餐", "desk-snack", "png", "image/png", "素材库/占位", "office-desk.png",
     "工位加餐场景，午后内容线的固定机位。"),
    ("冷萃杯身细节", "coldbrew-detail", "png", "image/png", "产品图/细节", "cold-brew.png",
     "杯壁冷凝水与冰块细节，用于夏季素材。"),
    ("通勤饮用片段", "commute-clip", "mp4", "video/mp4", "素材库/占位", "clip-store.mp4",
     "通勤路上的饮用片段，节奏快于门店素材。"),
    ("蔬菜当日到货记录", "produce-intake", "png", "image/png", "门店实拍/环境", "salad-bowl.png",
     "凌晨配送到店的蔬菜箱体与验收记录。"),
    ("冰拿铁产品图", "iced-latte-hero", "png", "image/png", "产品图/细节", "iced-latte.png",
     "冰拿铁主视觉，杯身倾斜构图。"),
    ("夏季活动物料清单", "summer-materials", "pdf", "application/pdf", "活动素材/夏季", "demo-02.pdf",
     "夏季活动物料与排期清单，供门店执行对照。"),
    ("门店招牌夜景", "storefront-night", "png", "image/png", "门店实拍/主视觉", "storefront.png",
     "打烊前的招牌灯光，用于营业时间说明。"),
    ("家庭餐桌分享场景", "family-table", "png", "image/png", "素材库/占位", "salad-bowl.png",
     "家庭餐桌分享场景，用于周末线内容。"),
    ("门店日常经营片段", "store-diary", "mp4", "video/mp4", "门店实拍/环境", "clip-store.mp4",
     "门店日常经营片段，人物不入镜。"),
)

# Finished videos (D32). Each entry is uploaded as ``resource_type=
# "finished_video"`` against an approved script, so DAM mints a ReviewTask and
# the seeder can drive it to ``approved``. Kept small and video-only: these are
# the rows CONSIST-01/02 and DAMREAL-01 read back.
DAM_FINISHED_VIDEO_SPECS: tuple[tuple[str, str, str], ...] = (
    ("门店出餐流程成片", "finished-prep", "clip-store.mp4"),
    ("夏季冷萃推广成片", "finished-coldbrew", "clip-store.mp4"),
)

# The one finished video the dataset deliberately leaves in ``pending_review``
# (CONSIST-01).  Its review task is the fixture the review chain reads back from
# ``/dam/audits``, ``/dam/scripts`` and ``/dam/videos``, so the *absence* of a
# decision is the data, not an oversight: approving it here would read as
# "the seeder drives every video to terminal" and silently un-close the gap.
# Only the Workspace that has no ``pending_review`` script of its own receives
# it — see ``_dam_workspaces_missing_pending_script`` for why.
DAM_PENDING_VIDEO_SPEC: tuple[str, str, str] = (
    "秋季新品预热成片",
    "finished-autumn",
    "clip-store.mp4",
)

# (title, content, review action, reject reason).  ``review action`` is the DAM
# decision the dataset ships with: approve / reject / "" (leave pending).
DAM_SCRIPTS: tuple[tuple[str, str, str, str], ...] = (
    (
        "为什么我们的沙拉到手不发水",
        "开场 0-3 秒：特写酱汁与菜叶分离的拌制动作，不做铺垫。\n"
        "中段：给出蔬菜当日到货与出餐前 30 秒拌汁的时间线。\n"
        "收尾：一张对比图说明出水差异，不写绝对化用语。",
        "approve",
        "",
    ),
    (
        "早八出门前的 30 秒解决方案",
        "开场：厨房台面全景，不出现人物正脸。\n"
        "中段：备菜、拌汁、装盒三步时间线，每步一个动作特写。\n"
        "收尾：成品与手提袋，字幕写「到店咨询」。",
        "approve",
        "",
    ),
    (
        "入夏第一杯冷萃怎么选",
        "开场：冷萃与冰美式并排摆放，先给风味差异。\n"
        "中段：萃取时长与冰量的差别，避免提到任何竞品。\n"
        "收尾：到店咨询价格。",
        "reject",
        "脚本出现与竞品的直接比较，且使用了「第一」「最好」等绝对化用语，需改写后再提交。",
    ),
    (
        "三张图看懂我们的蔬菜周转",
        "开场：凌晨到货的箱体与验收单。\n"
        "中段：当日用完与未售报废两项记录并排。\n"
        "收尾：门店台账特写，可现场查看。",
        "",
        "",
    ),
    (
        "办公室抽屉里的小确幸",
        "开场：工位抽屉打开，露出餐具与纸巾。\n"
        "中段：午后加餐与同事分食。\n"
        "收尾：轻负担配文字幕。",
        "",
        "",
    ),
)

# (title, summary, status, reject reason).  ``dam_proposals`` has no HTTP route
# (``main.py`` deliberately does not register ``routers.proposals``), so these
# rows are the only direct SQL writes in this seeder; they carry no external
# claim and no object, so D30's checksum/etag rationale does not apply.
DAM_PROPOSALS: tuple[tuple[str, str, str, str], ...] = (
    (
        "夏季门店视觉升级方案",
        "把门店主视觉从单张门头升级为晨间自然光系列，覆盖门头、座位区、出餐台三个机位。",
        "approved",
        "",
    ),
    (
        "冷萃产品图拍摄方案",
        "用白底主图加冰晶细节两组素材，替换现有冷萃产品图，统一杯型与光线。",
        "pending_review",
        "",
    ),
    (
        "年末会员活动素材方案",
        "会员活动素材与常规产品图混排，缺少独立的权益说明图。",
        "rejected",
        "权益说明缺失，且直接复用了门店主视觉，无法与日常素材区分。",
    ),
)


# Content-side DAM soft reference (SELFTAG-01).  ``media_title`` is the natural
# key: DAM mints the media row id, so the seeder resolves the *title* the media
# plan writes (``_dam_media_specs``) and lets ``reference_dam_media`` do the
# scoping and identity work.  The referenced row must be an image — SELFTAG-01
# reads ``GET /assets/{id}/file`` back through the DAM proxy and a document
# would parse into zero slices.
CONTENT_DAM_REFERENCE_SPECS: tuple[tuple[str, str], ...] = (
    ("沙拉白底主图 04", "image"),
)


async def _workspace_actor(db, workspace_id: uuid.UUID) -> uuid.UUID | None:
    """Pick the account that should own the seeded editorial artefacts.

    ``golden_seed build`` runs ``DELETE FROM users`` and recreates the seven
    golden accounts, so any id captured previously is stale.  Resolving the
    actor on every run is what keeps ``created_by_user_id`` pointing at a real
    row after a reseed.
    """
    row = await db.scalar(
        select(User.id)
        .where(User.workspace_id == workspace_id, User.is_active.is_(True), User.content_role != "none")
        .order_by(User.content_role)
        .limit(1)
    )
    return row


async def _seed_kols(db, workspace: Workspace) -> dict[str, int]:
    created = updated = 0
    for index, spec in enumerate(KOL_ROSTER):
        profile_id = stable_id("kol", spec["platform"], spec["handle"])
        profile = await db.get(KOLProfile, profile_id)
        if profile is None:
            db.add(
                KOLProfile(
                    id=profile_id,
                    platform=spec["platform"],
                    handle=spec["handle"],
                    display_name=spec["display_name"],
                    niche=spec["niche"],
                    follower_count=spec["follower_count"],
                    avg_views=spec["avg_views"],
                    engagement_rate=spec["engagement_rate"],
                    language="zh-CN",
                    region=spec["region"],
                    price_tier=spec["price_tier"],
                    content_style_tags=spec["tags"],
                    notes="演示档案：数据为平台公开口径的量级示例。",
                )
            )
            created += 1
        else:
            profile.follower_count = spec["follower_count"]
            profile.avg_views = spec["avg_views"]
            profile.engagement_rate = spec["engagement_rate"]
            updated += 1

        relation_id = stable_id("kol_relation", workspace.id, profile_id)
        relation = await db.get(WorkspaceKOLRelation, relation_id)
        status = KOL_RELATION_STATUS[index % len(KOL_RELATION_STATUS)]
        if relation is None:
            db.add(
                WorkspaceKOLRelation(
                    id=relation_id,
                    workspace_id=workspace.id,
                    kol_profile_id=profile_id,
                    status=status,
                    is_preferred=status == "active" and index < 2,
                    fit_score=round(0.72 + 0.04 * (index % 5), 2),
                    notes=None if status == "active" else "暂停合作：排期冲突。",
                )
            )
            created += 1
        else:
            relation.status = status
            updated += 1
    return {"created": created, "updated": updated}


async def _seed_topic_plans(db, workspace: Workspace, offers: list[Offer]) -> dict[str, int]:
    created = updated = 0
    for index, (source_mode, title, angle, hook) in enumerate(TOPIC_PLAN_TITLES):
        offer = offers[index % len(offers)] if offers else None
        if offer is None:
            break
        plan_id = stable_id("topic_plan", workspace.id, title)
        plan = await db.get(TopicPlan, plan_id)
        payload = dict(
            workspace_id=workspace.id,
            offer_id=offer.id,
            source_mode=source_mode,
            title=title,
            angle=angle,
            hook=hook,
            key_points_json={"points": [angle, "真实门店数据", "具体场景"]},
            channel="xiaohongshu" if index % 2 == 0 else "wechat_official_account",
            language="zh-CN",
            score_relevance=round(0.70 + 0.03 * (index % 6), 2),
            score_conversion=round(0.55 + 0.05 * (index % 5), 2),
            score_asset_readiness=round(0.40 + 0.09 * (index % 4), 2),
            status="rated" if index < 3 else "draft",
            user_rating=1 if index < 2 else (-1 if index == 3 else None),
        )
        if plan is None:
            db.add(TopicPlan(id=plan_id, **payload))
            created += 1
        else:
            for key, value in payload.items():
                setattr(plan, key, value)
            updated += 1
    return {"created": created, "updated": updated}


async def _seed_image_jobs(db, workspace: Workspace, offers: list[Offer]) -> dict[str, int]:
    """Seed image jobs.

    ``image_generation_jobs`` has no ``workspace_id`` column — a job is scoped
    through its offer/creation — so the deterministic key has to carry the
    workspace identity itself.
    """
    created = updated = 0
    for index in range(6):
        offer = offers[index % len(offers)] if offers else None
        job_id = stable_id("image_job", workspace.id, index)
        job = await db.get(ImageGenerationJob, job_id)
        failed = index == 5
        payload = dict(
            mode=IMAGE_JOB_MODES[index % len(IMAGE_JOB_MODES)],
            offer_id=offer.id if offer else None,
            provider=IMAGE_JOB_PROVIDERS[index % len(IMAGE_JOB_PROVIDERS)],
            status="failed" if failed else "completed",
            params={"prompt": "演示任务：门店实拍风格主视觉", "aspect_ratio": "1:1"},
            progress=100 if not failed else 60,
            error_message="上游 provider 超时，可重试。" if failed else None,
        )
        if job is None:
            db.add(ImageGenerationJob(id=job_id, **payload))
            created += 1
        else:
            for key, value in payload.items():
                setattr(job, key, value)
            updated += 1
    return {"created": created, "updated": updated}


async def _seed_memories(db, workspace: Workspace, offers: list[Offer]) -> dict[str, int]:
    created = updated = 0
    for index, (surface, memory_type, status, content) in enumerate(MEMORY_SEEDS):
        scope_id = offers[index % len(offers)].id if (offers and index % 2 == 1) else workspace.id
        scope_type = "offer" if (offers and index % 2 == 1) else "workspace"
        memory_id = stable_id("memory", workspace.id, content)
        row = await db.get(MemoryEntry, memory_id)
        payload = dict(
            workspace_id=workspace.id,
            scope_type=scope_type,
            scope_id=scope_id,
            surface=surface,
            status=status,
            memory_type=memory_type,
            confidence=0.8 if status == "accepted" else 0.5,
            content=content,
            source="manual",
            is_active=status != "rejected",
        )
        if row is None:
            db.add(MemoryEntry(id=memory_id, **payload))
            created += 1
        else:
            for key, value in payload.items():
                setattr(row, key, value)
            updated += 1
    return {"created": created, "updated": updated}


async def _seed_assistant(db, workspace: Workspace, offers: list[Offer]) -> dict[str, int]:
    created = updated = 0
    actor = await _workspace_actor(db, workspace.id)
    for thread_index in range(2):
        thread_id = stable_id("assistant_thread", workspace.id, thread_index)
        thread = await db.get(AssistantThread, thread_id)
        payload = dict(
            workspace_id=workspace.id,
            focus_offer_id=offers[thread_index % len(offers)].id if offers else None,
            title="知识覆盖检查" if thread_index == 0 else "内容方向梳理",
            status="active",
            channel="web",
            last_message_preview=ASSISTANT_SCRIPT[-1][1][:60],
            created_by_user_id=actor,
        )
        if thread is None:
            db.add(AssistantThread(id=thread_id, **payload))
            created += 1
        else:
            for key, value in payload.items():
                setattr(thread, key, value)
            updated += 1

        for sequence, (role, content) in enumerate(ASSISTANT_SCRIPT[: 6 if thread_index == 0 else 4]):
            message_id = stable_id("assistant_message", thread_id, sequence)
            message = await db.get(AssistantMessage, message_id)
            message_payload = dict(
                workspace_id=workspace.id,
                thread_id=thread_id,
                sequence=sequence + 1,
                role=role,
                content=content,
            )
            if message is None:
                db.add(AssistantMessage(id=message_id, **message_payload))
                created += 1
            else:
                for key, value in message_payload.items():
                    setattr(message, key, value)
                updated += 1
    return {"created": created, "updated": updated}


async def _seed_usage_events(db, workspace: Workspace) -> dict[str, int]:
    created = updated = 0
    actor = await _workspace_actor(db, workspace.id)
    for index in range(16):
        capability = USAGE_CAPABILITIES[index % len(USAGE_CAPABILITIES)]
        event_id = stable_id("usage", workspace.id, index)
        row = await db.get(UsageEvent, event_id)
        failed = index % 8 == 7
        payload = dict(
            account_id=actor,
            workspace_id=workspace.id,
            capability=capability,
            provider_code="openai-compatible",
            model_code=None,
            request_units=1,
            output_units=0 if failed else 1,
            status="failed" if failed else "completed",
            error_code="PROVIDER_TIMEOUT" if failed else None,
            object_type="creation",
            error_message="上游超时，已按可重试记录。" if failed else None,
        )
        if row is None:
            db.add(UsageEvent(id=event_id, **payload))
            created += 1
        else:
            for key, value in payload.items():
                setattr(row, key, value)
            updated += 1
    return {"created": created, "updated": updated}


async def _seed_asset_slices(db) -> dict[str, int]:
    created = updated = 0
    assets = (await db.execute(select(Asset).order_by(Asset.created_at))).scalars().all()
    for asset in assets:
        for slice_type, start_ms, end_ms, summary in ASSET_SLICE_SCRIPTS:
            slice_id = stable_id("asset_slice", asset.id, slice_type)
            row = await db.get(AssetSlice, slice_id)
            payload = dict(
                asset_id=asset.id,
                slice_type=slice_type,
                start_ms=start_ms,
                end_ms=end_ms,
                summary=summary,
                usage_tags_json={"usage": [slice_type]},
                hook_score=0.7 if slice_type == "hook" else None,
                proof_score=0.75 if slice_type == "proof" else None,
                reuse_score=0.6,
                confidence=0.7,
            )
            if row is None:
                db.add(AssetSlice(id=slice_id, **payload))
                created += 1
            else:
                for key, value in payload.items():
                    setattr(row, key, value)
                updated += 1
    return {"created": created, "updated": updated}


async def _seed_content_dam_reference(db, workspace: Workspace) -> dict[str, int]:
    """Give a Workspace an Offer-surfaceable DAM soft-referenced asset (SELFTAG-01).

    The card needs an Offer whose 素材 surface holds an Asset with
    ``source_domain='dam'`` and a ``source_resource_id`` pointing at a real
    ``dam.media_files`` row.  The reference is created through
    ``AssetService.reference_dam_media`` — the same application path the
    ``POST /assets/dam-references`` route and the publish centre's 引用 button
    use — so the scope, the ``metadata_json["source"]`` provenance block and the
    ``(scope_type, scope_id, source_domain, source_resource_id)`` partial unique
    are all the service's work, not the seeder's.

    Two things are deliberately *not* done here:

    * ``metadata_json`` tags are never written.  SELFTAG-01 exists to prove the
      tags come from Content's own pipeline, so a hand-written tag snapshot
      would pass the readback while falsifying exactly what it checks (D3).
      ``reference_dam_media`` leaves ``tags_json=None`` and
      ``parse_status='pending'``.
    * ``run_parse`` is not called.  It is the card's own action under test and
      it needs a live vision provider; driving it here would fabricate the state
      the card is supposed to produce *and* fail the whole seeder on a host with
      no provider.  A reference whose parse is still pending is the honest
      precondition, and it is the state ``POST /assets/dam-references`` itself
      leaves behind before its worker picks the task up.

    Idempotency is the service's own: it looks the reference up by
    ``source_resource_id`` and refreshes the existing row, so a second run
    returns the same Asset instead of a duplicate.  The media row is resolved by
    *title*, because DAM mints the media id and the seeder cannot predict it.
    """
    binding = await _dam_binding(db, workspace)
    if binding is None:
        return {"created": 0, "updated": 0, "skipped": 1}
    offer = await db.scalar(
        select(Offer)
        .where(Offer.workspace_id == workspace.id)
        .order_by(Offer.created_at)
        .limit(1)
    )
    if offer is None:
        return {"created": 0, "updated": 0, "skipped": 1}
    service = AssetService(db, LocalStorageAdapter())
    counted = {"created": 0, "updated": 0, "skipped": 0}
    for media_title, expected_type in CONTENT_DAM_REFERENCE_SPECS:
        # Match the plan's title against the rows DAM actually holds.  The list
        # is read whole rather than through ``q`` so a Chinese title is not at
        # the mercy of the remote search's tokenisation.
        listed = await get_dam_contract_client().list_media(
            binding=binding, query={"page": 1, "page_size": 100}
        )
        match = next(
            (
                item
                for item in listed.data
                if item.title == media_title
                and item.file_type == expected_type
                and item.availability == "available"
            ),
            None,
        )
        if match is None:
            counted["skipped"] += 1
            continue
        existing = await db.scalar(
            select(Asset.id).where(
                Asset.scope_type == "workspace",
                Asset.scope_id == workspace.id,
                Asset.source_domain == "dam",
                Asset.source_resource_id == str(match.id),
            )
        )
        await service.reference_dam_media(
            local_user_id=binding.local_user_id,
            local_workspace_id=workspace.id,
            media_id=match.id,
        )
        counted["updated" if existing else "created"] += 1
    return counted


async def _seed_content_dam_references() -> dict[str, Any]:
    """Run the DAM soft-reference seeder over every DAM-bound Workspace.

    Kept out of ``build``'s Content transaction on purpose: this calls the DAM
    contract, and D19's ordering note is that contract traffic runs *after* the
    Content transaction has committed.
    """
    summary: dict[str, Any] = {"created": 0, "updated": 0, "skipped": 0, "workspaces": 0}
    async with async_session_factory() as db:
        for workspace in await _active_workspaces(db):
            counted = await _seed_content_dam_reference(db, workspace)
            await db.commit()
            summary["workspaces"] += 1
            for key in ("created", "updated", "skipped"):
                summary[key] += counted[key]
    return summary


async def _seed_learning_weights(db, workspace: Workspace, offers: list[Offer]) -> dict[str, int]:
    """Record the learning surface *without* claiming a learned conclusion.

    The learning gate needs 20+ matured real samples per platform × content type.
    Seeding ``learning_active=True`` would fabricate "we learned this from real
    data", so the row is written in its honest pre-threshold state instead.
    """
    created = updated = 0
    for offer in offers:
        row_id = stable_id("learning_weight", workspace.id, offer.id)
        row = await db.get(StrategyLearningWeight, row_id)
        payload = dict(
            workspace_id=workspace.id,
            offer_id=offer.id,
            sample_count=2,
            platform_multipliers={},
            platform_roi_deltas={},
            platform_sample_counts={"xiaohongshu": 2},
            learning_active=False,
            metadata_json={"seeded": True, "reason": "样本未达门槛（每平台×内容类型需 20+ 条满 14 天样本）"},
        )
        if row is None:
            db.add(StrategyLearningWeight(id=row_id, **payload))
            created += 1
        else:
            for key, value in payload.items():
                setattr(row, key, value)
            updated += 1
    return {"created": created, "updated": updated}


# ---------------------------------------------------------------------------
# DAM domain seeding (D30: through the DAM service layer + its real S3 client)
# ---------------------------------------------------------------------------


def _accumulate(surface: dict[str, Any], key: str, counts: dict[str, int]) -> None:
    """Merge one workspace's tally into the run summary instead of replacing it.

    The earlier ``summary["kols"] = await _seed_kols(...)`` form kept only the
    last workspace's numbers, so every printed multi-workspace surface
    under-reported while the rows themselves were correct.
    """
    bucket = surface.setdefault(key, {"created": 0, "updated": 0})
    bucket["created"] += int(counts.get("created", 0))
    bucket["updated"] += int(counts.get("updated", 0))


def _dam_key(purpose: str, subject: Any) -> str:
    """One-shot contract idempotency key.

    DAM stores a replayable response only for some routes; ``upload-tasks/{id}/confirm``
    and ``media/{id}/tags`` persist just a receipt, so a re-run that reused their
    key would be answered with ``409 IDEMPOTENCY_IN_PROGRESS`` instead of
    re-executing the write.  A fresh suffix keeps those writes genuinely repeated
    while the *rows* stay deterministic.
    """
    return f"demo-seed:{purpose}:{subject}:{uuid.uuid4().hex[:12]}"


def _dam_stable_key(purpose: str, *parts: Any) -> str:
    """Replay-safe, ASCII-only key for routes that *do* store their response.

    Header values must be ASCII and the natural keys here are Chinese titles and
    dimension names, so the key carries a digest of the natural key instead of
    the text.  Reusing it makes a retried create resolve to the task/row it
    already made rather than minting a second one.
    """
    natural = "|".join(str(part) for part in parts)
    digest = hashlib.sha256(f"{purpose}|{natural}".encode("utf-8")).hexdigest()[:32]
    return f"demo-seed:{purpose}:{digest}"


def _dam_internal_upload_url(upload_url: str) -> str:
    parsed = urlsplit(upload_url)
    if not parsed.netloc or parsed.netloc == DAM_STORAGE_INTERNAL_NETLOC:
        return upload_url
    return urlunsplit(
        (parsed.scheme, DAM_STORAGE_INTERNAL_NETLOC, parsed.path, parsed.query, parsed.fragment)
    )


async def _dam_binding(db, workspace: Workspace) -> DamActorBinding | None:
    """Resolve the actor that owns the seeded DAM rows of one Workspace.

    DAM re-checks the *signed* actor's current role on every call, so the
    binding must be enabled and verified on both sides.  The golden global admin
    is preferred: it is the identity verified in every DAM Workspace and holds
    ``dam_admin`` there, which satisfies every contract endpoint's minimum role
    (including ``dam_admin`` on tag-dimension patching and ``dam_operator`` on
    review decisions).
    """
    if (
        workspace.dam_workspace_id is None
        or not workspace.dam_binding_enabled
        or workspace.dam_binding_verified_at is None
    ):
        return None
    user = await db.scalar(
        select(User)
        .where(
            User.is_active.is_(True),
            User.dam_actor_id.is_not(None),
            User.dam_binding_enabled.is_(True),
            User.dam_binding_verified_at.is_not(None),
            or_(User.workspace_id == workspace.id, User.content_role == "super_admin"),
        )
        .order_by(case((User.content_role == "super_admin", 0), else_=1), User.email)
        .limit(1)
    )
    if user is None:
        return None
    try:
        return await dam_binding_resolver.resolve(
            db, local_user_id=user.id, local_workspace_id=workspace.id
        )
    except DamBindingError:
        return None


async def _dam_targets(
    db,
) -> tuple[list[tuple[uuid.UUID, str, uuid.UUID, DamActorBinding]], list[str]]:
    """Resolve the seedable Workspaces to plain values.

    ORM instances are deliberately not returned: the caller commits between
    workspaces, which expires them, and a later attribute read outside a
    greenlet context would raise ``MissingGreenlet`` instead of a useful error.
    """
    targets: list[tuple[uuid.UUID, str, uuid.UUID, DamActorBinding]] = []
    skipped: list[str] = []
    for workspace in await _active_workspaces(db):
        binding = await _dam_binding(db, workspace)
        if binding is None:
            skipped.append(workspace.name)
        else:
            targets.append((workspace.id, workspace.name, workspace.dam_workspace_id, binding))
    return targets, skipped


async def _dam_store_object(
    upload_url: str,
    fields: dict[str, str],
    *,
    filename: str,
    content_type: str,
    payload: bytes,
) -> None:
    """Send the bytes to the presigned target DAM's real S3 client issued."""
    parts: list[tuple[str, Any]] = [(name, (None, value)) for name, value in fields.items()]
    parts.append(("file", (filename, payload, content_type)))
    async with httpx.AsyncClient(timeout=DAM_OBJECT_TIMEOUT_SECONDS) as http:
        response = await http.post(_dam_internal_upload_url(upload_url), files=parts)
    if response.status_code >= 400:
        raise RuntimeError(
            f"object upload rejected: HTTP {response.status_code} {response.text[:200]}"
        )


async def _seed_dam_tag_dimensions(
    client, binding: DamActorBinding, surface: dict[str, Any], *, workspace_id: uuid.UUID
) -> dict[str, list[uuid.UUID]]:
    """Create or refresh the tag dimensions, then report their option ids.

    ``create_tag_dimension`` always inserts a new row, so identity has to come
    from the name lookup: that is what makes a second run an update instead of a
    duplicate dimension.
    """
    listed = await client.list_tag_dimensions(binding=binding, query={"page": 1, "page_size": 100})
    by_name = {dimension.name: dimension for dimension in listed.data}
    option_ids: dict[str, list[uuid.UUID]] = {}
    for spec in DAM_TAG_DIMENSIONS:
        body = {"name": spec["name"], "ai_prompt": spec["ai_prompt"], "order": spec["order"]}
        dimension = by_name.get(spec["name"])
        if dimension is None:
            projection = await client.create_tag_dimension(
                binding=binding,
                body={
                    **body,
                    "options": [
                        {"value": value, "order": index, "ai_style_prompt": ""}
                        for index, value in enumerate(spec["options"])
                    ],
                },
                idempotency_key=_dam_stable_key("dimension", workspace_id, spec["name"]),
            )
            surface["tag_dimensions"]["created"] += 1
            surface["tag_options"]["created"] += len(projection.options)
        else:
            projection = await client.patch_tag_dimension(
                binding=binding,
                dimension_id=dimension.id,
                body=body,
                idempotency_key=_dam_key("dimension-patch", dimension.id),
            )
            surface["tag_dimensions"]["updated"] += 1
            present = {option.value for option in projection.options}
            for index, value in enumerate(spec["options"]):
                if value in present:
                    surface["tag_options"]["updated"] += 1
                    continue
                await client.create_tag_option(
                    binding=binding,
                    dimension_id=projection.id,
                    body={"value": value, "order": index, "ai_style_prompt": ""},
                    idempotency_key=_dam_stable_key("option", projection.id, value),
                )
                surface["tag_options"]["created"] += 1
        option_ids[spec["name"]] = [option.id for option in projection.options]
    return option_ids


def _dam_media_specs(total: int, slots: int) -> list[dict[str, Any]]:
    """Deterministic media plan for the whole run.

    The title is the natural key the seeder reconciles on — DAM's upload flow
    mints the row id and the storage key, so neither can be chosen here.
    ``folder_name`` must be a single segment (DAM's ``normalize_folder_name``
    rejects path separators), so the hierarchy the spec spells out is carried in
    ``relative_path``, which is the column DAM validates as a relative path.
    """
    rows: list[dict[str, Any]] = []
    for index in range(total):
        title, slug, extension, content_type, folder, asset, note = DAM_MEDIA_SPECS[
            index % len(DAM_MEDIA_SPECS)
        ]
        ordinal = index + 1
        filename = f"{slug}-{ordinal:02d}.{extension}"
        rows.append(
            {
                "slot": index % slots,
                "index": index,
                "title": f"{title} {ordinal:02d}",
                "filename": filename,
                "content_type": content_type,
                "folder_name": folder.split("/")[0],
                "relative_path": f"{folder}/{filename}",
                "asset": asset,
                "note": note,
            }
        )
    return rows


def _dam_finished_video_specs(slots: int, slot: int) -> list[dict[str, Any]]:
    """Deterministic finished-video plan for one workspace slot (D32).

    Titles are the natural key the seeder reconciles on, mirroring
    ``_dam_media_specs``: DAM mints the row id and storage key, so neither can
    be chosen here. Videos land in a dedicated folder rather than at the root,
    matching how the rest of the demo tree is organised.
    """
    rows: list[dict[str, Any]] = []
    for index in range(slot, len(DAM_FINISHED_VIDEO_SPECS), max(slots, 1)):
        title, slug, asset = DAM_FINISHED_VIDEO_SPECS[index]
        filename = f"{slug}.mp4"
        rows.append(
            {
                "video_title": f"{title} {index + 1:02d}",
                "filename": filename,
                "content_type": "video/mp4",
                "folder_name": "成片库",
                "relative_path": f"成片库/{filename}",
                "asset": asset,
            }
        )
    return rows


def _dam_assign_tags(rows: list[dict[str, Any]], option_ids: dict[str, list[uuid.UUID]]) -> None:
    """Attach 2-3 structured options plus, sometimes, a city tag."""
    dimensions = [name for name in DAM_TAGGED_DIMENSIONS if option_ids.get(name)]
    for row in rows:
        index = row["index"]
        chosen = [
            option_ids[name][(index + offset) % len(option_ids[name])]
            for offset, name in enumerate(dimensions)
        ]
        row["tag_option_ids"] = chosen[: 2 + (index % 2)]
        row["city"] = (
            DAM_CITY_OPTIONS[index % len(DAM_CITY_OPTIONS)] if index % 3 == 0 else ""
        )


async def _seed_dam_media(
    client,
    binding: DamActorBinding,
    surface: dict[str, Any],
    *,
    workspace_id: uuid.UUID,
    rows: list[dict[str, Any]],
) -> None:
    """Materialise media files through DAM's real upload flow.

    ``create_upload_task`` (DAM presigns with its S3 client) → store the object
    at the minted key → ``confirm_upload_task`` (DAM HEADs the object and
    persists the observed ``etag``/``checksum``).  A row written straight into
    ``dam.media_files`` would have neither and every read would answer
    ``409 STORAGE_METADATA_UNVERIFIED``.
    """
    listed = await client.list_media(binding=binding, query={"page": 1, "page_size": 100})
    by_title = {item.title: item for item in listed.data}
    for row in rows:
        existing = by_title.get(row["title"])
        if existing is None:
            source = ASSETS_CACHE_DIR / row["asset"]
            payload = source.read_bytes()
            request = DamUploadTaskCreate(
                filename=row["filename"],
                file_size=len(payload),
                content_type=row["content_type"],
                resource_type="media",
                title=row["title"],
                note=row["note"],
                folder_name=row["folder_name"],
                relative_path=row["relative_path"],
            )
            try:
                created = await client.create_upload_task(
                    binding=binding,
                    request=request,
                    idempotency_key=_dam_stable_key("upload", workspace_id, row["title"]),
                )
            except DamContractError as exc:
                # A receipt left by an earlier attempt that stored no response
                # (rejected body, interrupted command) can never be replayed, so
                # it must not block this row forever: mint a one-shot key instead.
                if getattr(exc, "code", "") not in {
                    "IDEMPOTENCY_PAYLOAD_CONFLICT",
                    "IDEMPOTENCY_IN_PROGRESS",
                }:
                    raise
                created = await client.create_upload_task(
                    binding=binding,
                    request=request,
                    idempotency_key=_dam_key("upload", row["title"]),
                )
            await _dam_store_object(
                created.upload_url,
                created.fields,
                filename=row["filename"],
                content_type=row["content_type"],
                payload=payload,
            )
            confirmed = await client.confirm_upload_task(
                binding=binding,
                task_id=created.task_id,
                idempotency_key=_dam_key("confirm", created.task_id),
            )
            if confirmed.resource_id is None:
                raise RuntimeError(f"upload confirmation returned no media id for {row['title']}")
            media_id = confirmed.resource_id
            surface["media_files"]["created"] += 1
            surface["objects_uploaded"] += 1
        else:
            media_id = existing.id
            surface["media_files"]["updated"] += 1
        await client.patch_media_tags(
            binding=binding,
            media_id=media_id,
            tag_option_ids=row["tag_option_ids"],
            city=row["city"],
            idempotency_key=_dam_key("tags", media_id),
        )
        written = len(row["tag_option_ids"]) + (1 if row["city"] else 0)
        surface["media_tags"]["created" if existing is None else "updated"] += written


async def _seed_dam_scripts(
    client, binding: DamActorBinding, surface: dict[str, Any], *, workspace_id: uuid.UUID
) -> None:
    """Seed DAM-local scripts; each create also opens its ``pending_review`` task."""
    listed = await client.list_local_scripts(binding=binding, query={"page": 1, "page_size": 100})
    by_title = {item.get("title"): item for item in (listed.data or [])}
    for title, content, _action, _reject_reason in DAM_SCRIPTS:
        if title in by_title:
            # Rewriting the text through the contract resets the script *and* its
            # review task to pending_review, and the review endpoint's signature
            # is keyed on (task, action) — replaying it would return the stored
            # conclusion without applying it.  Existing rows are therefore left
            # as they are; their review state is reconciled below.
            surface["scripts"]["updated"] += 1
            continue
        await client.create_local_script(
            binding=binding,
            body={"title": title, "content": content},
            idempotency_key=_dam_stable_key("script", workspace_id, title),
        )
        surface["scripts"]["created"] += 1
        surface["review_tasks"]["created"] += 1


async def _seed_dam_script_reviews(
    db, client, binding: DamActorBinding, surface: dict[str, Any], *, dam_workspace_id: uuid.UUID
) -> None:
    """Apply the shipped decision to each seeded script's review task.

    The decision itself is written through DAM's review route.  Its *response*
    cannot be read back through the typed client for a DAM-local script:
    ``create_local_script`` leaves ``snapshot_hash`` empty and DAM's projection
    emits it verbatim, while ``DamReviewTaskProjection`` demands 64 hex chars —
    the same mismatch a browser review surfaces as a 502 even though DAM commits
    the decision.  The outcome is therefore confirmed against the persisted row
    rather than assumed from the response.
    """
    rows = (
        await db.execute(
            text(
                "SELECT id, target_id, status FROM dam.review_tasks"
                " WHERE workspace_id = :workspace_id AND target_type = 'script'"
                " AND source_domain = 'dam'"
            ),
            {"workspace_id": dam_workspace_id},
        )
    ).all()
    tasks = {row.target_id: row for row in rows}
    scripts = await client.list_local_scripts(binding=binding, query={"page": 1, "page_size": 100})
    for item in scripts.data or []:
        spec = next((entry for entry in DAM_SCRIPTS if entry[0] == item.get("title")), None)
        if spec is None or spec[2] not in {"approve", "reject"}:
            continue
        task = tasks.get(uuid.UUID(str(item.get("id"))))
        if task is None:
            surface["errors"].append(f"no review task found for script {spec[0]}")
            continue
        desired = "approved" if spec[2] == "approve" else "rejected"
        if task.status == desired:
            continue
        try:
            await client.review_task(
                binding=binding,
                task_id=task.id,
                action=spec[2],
                reject_reason=spec[3] if spec[2] == "reject" else "",
                review_comment="演示数据集：按既定结论审核。" if spec[2] == "approve" else "",
                actor_id=binding.dam_actor_id,
            )
        except DamContractError as exc:
            if getattr(exc, "code", "") != "CONTRACT_RESPONSE_INVALID":
                raise
        observed = await db.scalar(
            text("SELECT status FROM dam.review_tasks WHERE id = :id"), {"id": task.id}
        )
        if observed != desired:
            surface["errors"].append(
                f"review decision was not persisted for {spec[0]} (status={observed})"
            )
            continue
        surface["review_tasks"]["updated"] += 1


async def _dam_materialize_finished_video(
    client,
    binding: DamActorBinding,
    surface: dict[str, Any],
    *,
    workspace_id: uuid.UUID,
    title: str,
    filename: str,
    asset: str,
    folder_name: str,
    relative_path: str,
    script_id: Any,
    script_title: str,
    note: str | None = None,
) -> uuid.UUID | None:
    """Upload one finished video through the real chain and return its DAM id.

    Shared by both terminal outcomes so neither can drift from the other:
    ``create_upload_task(resource_type="finished_video")`` → write the real
    bytes to the presigned target → ``confirm``.  DAM mints the row id, storage
    key, checksum and etag, and mints the ``ReviewTask``.  The caller decides
    what happens to that task — approving it (D32) or leaving it alone
    (CONSIST-01) — which is the only difference between the two paths.
    """
    source = ASSETS_CACHE_DIR / asset
    payload = source.read_bytes()
    request = DamUploadTaskCreate(
        filename=filename,
        file_size=len(payload),
        content_type="video/mp4",
        resource_type="finished_video",
        title=title,
        note=note or f"演示数据集：脚本「{script_title}」的成片（D32 真实审批链）。",
        folder_name=folder_name,
        relative_path=relative_path,
        script_ids=[uuid.UUID(str(script_id))],
    )
    try:
        created = await client.create_upload_task(
            binding=binding,
            request=request,
            idempotency_key=_dam_stable_key("video-upload", workspace_id, title),
        )
    except DamContractError as exc:
        # A receipt left by an earlier attempt that stored no response can never
        # be replayed, so it must not block this row forever: mint a one-shot
        # key instead (same recovery ``_seed_dam_media`` uses).
        if getattr(exc, "code", "") not in {
            "IDEMPOTENCY_PAYLOAD_CONFLICT",
            "IDEMPOTENCY_IN_PROGRESS",
        }:
            raise
        created = await client.create_upload_task(
            binding=binding,
            request=request,
            idempotency_key=_dam_key("video-upload", title),
        )
    await _dam_store_object(
        created.upload_url,
        created.fields,
        filename=filename,
        content_type="video/mp4",
        payload=payload,
    )
    confirmed = await client.confirm_upload_task(
        binding=binding,
        task_id=created.task_id,
        idempotency_key=_dam_key("video-confirm", created.task_id),
    )
    if confirmed.resource_id is None:
        raise RuntimeError(f"video confirmation returned no id for {title}")
    surface["finished_videos"]["created"] += 1
    surface["objects_uploaded"] += 1
    return confirmed.resource_id


async def _seed_dam_pending_video(
    db,
    client,
    binding: DamActorBinding,
    surface: dict[str, Any],
    *,
    workspace_id: uuid.UUID,
    dam_workspace_id: uuid.UUID,
    approved: list[Any],
    required: bool,
) -> None:
    """Mint one finished video and deliberately leave it ``pending_review``.

    ``CONSIST-01`` needs a ``pending_review`` script **and** a ``pending_review``
    finished video alive at the same time, and the only honest way to get the
    second is to drive the same upload chain ``_seed_dam_finished_videos`` uses
    and then *not* touch the review task.  No row is inserted directly and no
    status is written by hand: the ``pending_review`` value is what DAM itself
    sets in ``_finalize_upload_task``.

    Idempotency: the video's title is the natural key (DAM mints the id and the
    storage key, so neither can be reconciled on).  A title that already exists
    is left exactly as it is — including a video a human already reviewed — so a
    second run creates nothing and never re-opens a decided review.

    ``required`` marks the Workspace that has no pending script of its own, i.e.
    the one where the card cannot be satisfied by the video alone.
    """
    title, slug, asset = DAM_PENDING_VIDEO_SPEC
    known = await db.scalar(
        text(
            "SELECT 1 FROM dam.finished_videos"
            " WHERE workspace_id = :workspace_id AND title = :title"
        ),
        {"workspace_id": dam_workspace_id, "title": title},
    )
    if known:
        surface["pending_videos"]["updated"] += 1
        return
    if not required:
        # This Workspace already carries a pending_review script, so the card is
        # satisfied without another undecided row.  Skip rather than invent one.
        surface["pending_videos"]["skipped"] += 1
        return
    script_id, script_title = approved[0]
    video_id = await _dam_materialize_finished_video(
        client,
        binding,
        surface,
        workspace_id=workspace_id,
        title=title,
        filename=f"{slug}.mp4",
        asset=asset,
        folder_name="成片库",
        relative_path=f"成片库/{slug}.mp4",
        script_id=script_id,
        script_title=script_title,
        note="演示数据集：CONSIST-01 需要的 pending_review 成片，等待人工审核（未经审批链定论）。",
    )
    if video_id is None:
        return
    task_status = await db.scalar(
        text(
            "SELECT status FROM dam.review_tasks"
            " WHERE workspace_id = :workspace_id AND target_type = 'finished_video'"
            " AND target_id = :target_id"
        ),
        {"workspace_id": dam_workspace_id, "target_id": video_id},
    )
    if task_status is None:
        surface["errors"].append(f"no review task minted for pending video {title}")
        return
    if task_status != "pending_review":
        # Never write the status back: report it and let the caller see the drift.
        surface["errors"].append(
            f"pending video {title} landed in {task_status} instead of pending_review"
        )
        return
    surface["review_tasks"]["created"] += 1
    surface["pending_videos"]["created"] += 1


async def _seed_dam_finished_videos(
    db,
    client,
    binding: DamActorBinding,
    surface: dict[str, Any],
    *,
    workspace_id: uuid.UUID,
    dam_workspace_id: uuid.UUID,
    approved: list[Any],
    rows: list[dict[str, Any]],
) -> None:
    """Seed ``dam.finished_videos`` through the real C-01 approval chain (D32).

    A finished video is not a standalone row: DAM refuses to materialise one
    unless the submitted script is already ``approved``
    (``upload_task_service.py:323`` raises ``source_script_invalid`` otherwise),
    and ``_finalize_upload_task`` mints the ``pending_review`` ReviewTask that
    the reviewer acts on. So the order here is forced:

        approved DAM-local script  ->  create_upload_task(resource_type=
        "finished_video", script_ids=[that script])  ->  store the real object
        ->  confirm  ->  DAM writes FinishedVideo + its ReviewTask  ->  approve
        the ReviewTask so the row reaches the terminal state.

    Nothing here writes ``dam.finished_videos`` directly: the row id, storage
    key, checksum and etag are all minted by DAM, which is what keeps the
    acceptance readbacks (``CONSIST-02``, ``DAMREAL-01``) honest.  The upload
    itself lives in ``_dam_materialize_finished_video`` so the
    deliberately-pending video (``_seed_dam_pending_video``, CONSIST-01) is the
    same chain with the approval step left out rather than a second one.
    """
    approved = list(approved)
    if not approved:
        # Cannot be faked around: DAM validates the script status itself.
        surface["errors"].append(
            "no approved DAM-local script; finished_video upload would be rejected"
        )
        return

    # Reconcile on the natural key (title), exactly as ``_seed_dam_media`` does.
    # DAM mints the storage key and the row id, so neither is available here to
    # match on; comparing a title against stored storage keys would silently
    # never match and mint a duplicate row on every run.
    existing_titles = {
        str(row[0])
        for row in (
            await db.execute(
                text(
                    "SELECT title FROM dam.finished_videos"
                    " WHERE workspace_id = :workspace_id"
                ),
                {"workspace_id": dam_workspace_id},
            )
        ).all()
    }

    for index, row in enumerate(rows):
        script_id, script_title = approved[index % len(approved)]
        title = row["video_title"]
        if title in existing_titles:
            surface["finished_videos"]["updated"] += 1
            continue
        video_id = await _dam_materialize_finished_video(
            client,
            binding,
            surface,
            workspace_id=workspace_id,
            title=title,
            filename=row["filename"],
            asset=row["asset"],
            folder_name=row["folder_name"],
            relative_path=row["relative_path"],
            script_id=script_id,
            script_title=script_title,
        )
        if video_id is None:
            continue

        # DAM minted the ReviewTask during confirm; approve it so the row is
        # terminal rather than stranded in pending_review.
        task_row = (
            await db.execute(
                text(
                    "SELECT id, status FROM dam.review_tasks"
                    " WHERE workspace_id = :workspace_id AND target_type = 'finished_video'"
                    " AND target_id = :target_id"
                ),
                {"workspace_id": dam_workspace_id, "target_id": video_id},
            )
        ).first()
        if task_row is None:
            surface["errors"].append(f"no review task minted for finished video {title}")
            continue
        if task_row.status == "approved":
            continue
        try:
            await client.review_task(
                binding=binding,
                task_id=task_row.id,
                action="approve",
                reject_reason="",
                review_comment="演示数据集：按既定结论审核。",
                actor_id=binding.dam_actor_id,
            )
        except DamContractError as exc:
            if getattr(exc, "code", "") != "CONTRACT_RESPONSE_INVALID":
                raise
        observed = await db.scalar(
            text("SELECT status FROM dam.review_tasks WHERE id = :id"), {"id": task_row.id}
        )
        if observed != "approved":
            surface["errors"].append(
                f"video review decision was not persisted for {title} (status={observed})"
            )
            continue
        surface["review_tasks"]["updated"] += 1


async def _seed_dam_proposals(
    db, surface: dict[str, Any], *, dam_workspace_id: uuid.UUID, actor_id: uuid.UUID
) -> None:
    """Insert the DAM-local proposals.

    ``routers.proposals`` is deliberately unregistered in DAM's ``main.py``, so
    there is no HTTP surface to drive: these rows are the one place the seeder
    writes ``dam.*`` directly.  They hold no object and make no external claim,
    so D30's object-integrity rule does not apply to them.
    """
    statement = text(
        """
        INSERT INTO dam.dam_proposals
            (id, workspace_id, title, summary, status, created_by)
        VALUES (:id, :workspace_id, :title, :summary, :status, :created_by)
        ON CONFLICT (id) DO UPDATE
            SET title = EXCLUDED.title,
                summary = EXCLUDED.summary,
                status = EXCLUDED.status,
                updated_at = now()
        """
    )
    for title, summary, status, _reject_reason in DAM_PROPOSALS:
        proposal_id = stable_id("dam_proposal", dam_workspace_id, title)
        known = (
            await db.execute(
                text("SELECT 1 FROM dam.dam_proposals WHERE id = :id"), {"id": proposal_id}
            )
        ).first()
        await db.execute(
            statement,
            {
                "id": proposal_id,
                "workspace_id": dam_workspace_id,
                "title": title,
                "summary": summary,
                "status": status,
                "created_by": actor_id,
            },
        )
        surface["proposals"]["created" if known is None else "updated"] += 1


async def _seed_dam_proposal_reviews(
    db, surface: dict[str, Any], *, dam_workspace_id: uuid.UUID, actor_id: uuid.UUID
) -> None:
    """Seed the audit rows for the proposals above.

    ``create_review_task`` on the contract is the *Content submission* path
    (``source_domain`` is pinned to ``content`` and it demands a Content
    snapshot), so using it here would fabricate a Content submission.  The audit
    row is therefore written directly, in the same DAM-local plane as the
    proposal it points at.
    """
    statement = text(
        """
        INSERT INTO dam.review_tasks
            (id, workspace_id, target_type, target_id, source_submission_id, snapshot_hash,
             source_domain, display_title, display_summary, status, review_comment,
             reject_reason, created_by, reviewer_id, reviewed_at, task_version, resource_version)
        VALUES (:id, :workspace_id, 'proposal', :target_id, :target_id, :snapshot_hash,
                'dam', :display_title, :display_summary, :status, :review_comment,
                :reject_reason, :created_by, :reviewer_id, :reviewed_at, :task_version, :resource_version)
        ON CONFLICT (id) DO UPDATE
            SET status = EXCLUDED.status,
                display_title = EXCLUDED.display_title,
                display_summary = EXCLUDED.display_summary,
                review_comment = EXCLUDED.review_comment,
                reject_reason = EXCLUDED.reject_reason,
                reviewer_id = EXCLUDED.reviewer_id,
                reviewed_at = EXCLUDED.reviewed_at,
                task_version = EXCLUDED.task_version,
                resource_version = EXCLUDED.resource_version,
                updated_at = now()
        """
    )
    for title, summary, status, reject_reason in DAM_PROPOSALS:
        proposal_id = stable_id("dam_proposal", dam_workspace_id, title)
        task_id = stable_id("dam_review_task", dam_workspace_id, "proposal", title)
        reviewed = status != "pending_review"
        known = (
            await db.execute(text("SELECT 1 FROM dam.review_tasks WHERE id = :id"), {"id": task_id})
        ).first()
        await db.execute(
            statement,
            {
                "id": task_id,
                "workspace_id": dam_workspace_id,
                "target_id": proposal_id,
                "snapshot_hash": hashlib.sha256(
                    f"{title}\n{summary}".encode("utf-8")
                ).hexdigest(),
                "display_title": title,
                "display_summary": summary,
                "status": status,
                "review_comment": "演示数据集：按既定结论审核。" if reviewed else "",
                "reject_reason": reject_reason if status == "rejected" else "",
                "created_by": actor_id,
                "reviewer_id": actor_id if reviewed else None,
                "reviewed_at": None if not reviewed else _dam_now(),
                "task_version": 2 if reviewed else 1,
                "resource_version": 2 if reviewed else 1,
            },
        )
        surface["review_tasks"]["created" if known is None else "updated"] += 1


def _dam_now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


DAM_SURFACES: tuple[str, ...] = (
    "tag_dimensions",
    "tag_options",
    "media_files",
    "media_tags",
    "scripts",
    "review_tasks",
    "proposals",
    "finished_videos",
    "pending_videos",
    "pending_scripts",
)


async def _dam_approved_scripts(db, dam_workspace_id: uuid.UUID) -> list[Any]:
    """The approved DAM-local scripts a finished_video upload may reference.

    DAM enforces this itself (``upload_task_service`` raises
    ``source_script_invalid`` for anything else), so the list is read from the
    persisted rows rather than assumed from ``DAM_SCRIPTS``.
    """
    return (
        await db.execute(
            text(
                "SELECT id, title FROM dam.scripts"
                " WHERE workspace_id = :workspace_id AND status = 'approved'"
                " ORDER BY title"
            ),
            {"workspace_id": dam_workspace_id},
        )
    ).all()


async def _dam_workspaces_missing_pending(
    db, dam_workspace_ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    """The DAM Workspaces that still need the CONSIST-01 pair minted.

    A Workspace is left alone once it holds *both* a ``pending_review`` script
    and a ``pending_review`` finished video.  That is the one state that must
    survive a re-run untouched — it is what a reviewer looks at — so the seeder
    neither recreates a fixture a human has since decided nor re-opens a decided
    review to make itself green.

    Ordering matters for determinism: the pair is minted as a unit, so a
    Workspace missing only the video (a human approved the script during a
    walkthrough) is repaired by minting *both*, and the old undecided script is
    deliberately left where it is rather than deleted.
    """
    missing: set[uuid.UUID] = set()
    for dam_workspace_id in dam_workspace_ids:
        has_pending_script = (
            await db.scalar(
                text(
                    "SELECT 1 FROM dam.review_tasks"
                    " WHERE workspace_id = :workspace_id AND target_type = 'script'"
                    " AND status = 'pending_review' LIMIT 1"
                ),
                {"workspace_id": dam_workspace_id},
            )
        ) is not None
        has_pending_video = (
            await db.scalar(
                text(
                    "SELECT 1 FROM dam.review_tasks"
                    " WHERE workspace_id = :workspace_id AND target_type = 'finished_video'"
                    " AND status = 'pending_review' LIMIT 1"
                ),
                {"workspace_id": dam_workspace_id},
            )
        ) is not None
        if not (has_pending_script and has_pending_video):
            missing.add(dam_workspace_id)
    return missing


async def _seed_dam_pending_script(
    db,
    client,
    binding: DamActorBinding,
    surface: dict[str, Any],
    *,
    workspace_id: uuid.UUID,
    required: bool,
) -> None:
    """Create the undecided script CONSIST-01 pairs with the pending video.

    The card needs a script that is *currently* ``pending_review``, so existence
    alone is not enough to reconcile on: the seeded title may already be present
    as an **approved** row (the review seeder decides most of ``DAM_SCRIPTS``),
    and matching on title alone then reports "updated" while never producing the
    undecided row the card requires.  The status, not the title, is what this
    function has to guarantee, so it looks up the existing row's review state
    and only counts a genuine pending row as satisfied.

    No review action follows, which is exactly what leaves the row pending --
    nothing here writes a status by hand.
    """
    pending_specs = [spec for spec in DAM_SCRIPTS if spec[2] not in {"approve", "reject"}]
    if not pending_specs:
        return
    title, content, _action, _reject_reason = pending_specs[0]
    # ``page_size`` is validated by DAM and capped at 100 -- 200 and 500 are
    # rejected with REQUEST_INVALID, which surfaces as a list failure and (at the
    # call site) as a bare "REQUEST_INVALID" that looks like a create problem.
    listed = await client.list_local_scripts(binding=binding, query={"page": 1, "page_size": 100})
    existing = [item for item in (listed.data or []) if item.get("title") == title]
    if any(str(item.get("status") or item.get("review_status") or "") == "pending_review" for item in existing):
        surface["pending_scripts"]["updated"] += 1
        return
    if existing:
        # The title is taken by a *decided* script. Mint the undecided fixture
        # under a distinct title rather than reusing it: reusing would either
        # duplicate a title or require re-opening a decided review, and neither
        # is acceptable (the latter would destroy a human's decision).
        title = f"{title}（待审示例）"
    if not required:
        surface["pending_scripts"]["skipped"] += 1
        return
    await client.create_local_script(
        binding=binding,
        body={"title": title, "content": content},
        idempotency_key=_dam_stable_key("script", workspace_id, title),
    )
    surface["scripts"]["created"] += 1
    surface["review_tasks"]["created"] += 1
    surface["pending_scripts"]["created"] += 1


async def _seed_dam() -> dict[str, Any]:
    """Populate the DAM domain (D30/D31) including the finished-video chain (D32).

    ``dam.finished_videos`` is no longer left untouched.  D32 requires it to be
    filled through the real approval chain rather than by writing rows directly,
    so ``_seed_dam_finished_videos`` drives the same upload-and-review path the
    product uses (see that function for why the shortcut is forbidden).
    ``_seed_dam_pending_video`` then adds the one row CONSIST-01 needs kept
    *outside* that terminal state, through the same upload chain.
    """
    dam: dict[str, Any] = {
        "workspaces": 0,
        "media_planned": DAM_MEDIA_TOTAL,
        "objects_uploaded": 0,
        "created": 0,
        "updated": 0,
        "skipped_workspaces": [],
        "errors": [],
    }
    for surface in DAM_SURFACES:
        # ``skipped`` is part of the shape up front: the pending-fixture seeders
        # deliberately no-op on a Workspace that already has its pair, and a
        # reader has to be able to tell "left alone" from "never attempted".
        # (Incrementing a key that was never initialised raises KeyError and
        # aborts the whole run -- found by running, not by reading.)
        dam[surface] = {"created": 0, "updated": 0, "skipped": 0}

    client = get_dam_contract_client()
    async with async_session_factory() as db:
        targets, skipped = await _dam_targets(db)
        dam["skipped_workspaces"] = skipped
        if not targets:
            dam["errors"].append("no active workspace has an enabled, verified DAM binding")
            return dam
        dam["workspaces"] = len(targets)
        plan = _dam_media_specs(DAM_MEDIA_TOTAL, len(targets))
        missing_pending = await _dam_workspaces_missing_pending(
            db, [dam_workspace_id for _ws, _name, dam_workspace_id, _binding in targets]
        )
        dam["pending_fixture_workspaces"] = [
            name
            for _ws, name, dam_workspace_id, _binding in targets
            if dam_workspace_id in missing_pending
        ]
        for slot, (workspace_id, workspace_name, dam_workspace_id, binding) in enumerate(targets):
            rows = [row for row in plan if row["slot"] == slot]
            try:
                option_ids = await _seed_dam_tag_dimensions(
                    client, binding, dam, workspace_id=workspace_id
                )
                _dam_assign_tags(rows, option_ids)
                await _seed_dam_media(
                    client, binding, dam, workspace_id=workspace_id, rows=rows
                )
                await _seed_dam_scripts(client, binding, dam, workspace_id=workspace_id)
                await _seed_dam_script_reviews(
                    db, client, binding, dam, dam_workspace_id=dam_workspace_id
                )
                # CONSIST-01 needs a pending_review script and a pending_review
                # finished video alive at the same time. Both are only minted on
                # a Workspace that is missing one, and a Workspace that already
                # has *both* keeps whatever a human did to them — see
                # ``_dam_workspaces_missing_pending``.
                await _seed_dam_pending_script(
                    db,
                    client,
                    binding,
                    dam,
                    workspace_id=workspace_id,
                    # ``missing_pending`` holds DAM workspace ids, so it must be
                    # tested against ``dam_workspace_id``. Testing the Content
                    # id here is always false (the two id spaces differ), which
                    # silently disables the fixture -- the pair was never minted
                    # and every run reported "skipped".
                    required=dam_workspace_id in missing_pending,
                )
                approved = await _dam_approved_scripts(db, dam_workspace_id)
                if not approved:
                    dam["errors"].append(
                        f"{workspace_name}: no approved DAM-local script;"
                        " finished_video upload would be rejected"
                    )
                    continue
                # After the script reviews: a finished video needs an *approved*
                # script, so this must not run before the decisions are applied.
                await _seed_dam_finished_videos(
                    db,
                    client,
                    binding,
                    dam,
                    workspace_id=workspace_id,
                    dam_workspace_id=dam_workspace_id,
                    approved=approved,
                    rows=_dam_finished_video_specs(len(targets), slot),
                )
                # Same upload chain, approval step deliberately omitted.
                await _seed_dam_pending_video(
                    db,
                    client,
                    binding,
                    dam,
                    workspace_id=workspace_id,
                    dam_workspace_id=dam_workspace_id,
                    approved=approved,
                    # DAM id space, not Content -- see the note on the
                    # ``_seed_dam_pending_script`` call above.
                    required=dam_workspace_id in missing_pending,
                )
                await _seed_dam_proposals(
                    db, dam, dam_workspace_id=dam_workspace_id, actor_id=binding.dam_actor_id
                )
                await _seed_dam_proposal_reviews(
                    db, dam, dam_workspace_id=dam_workspace_id, actor_id=binding.dam_actor_id
                )
                await db.commit()
            except Exception as exc:  # a demo seeder must report, never truncate silently
                await db.rollback()
                dam["errors"].append(f"{workspace_name}: {type(exc).__name__}: {exc}")
    dam["created"] = sum(dam[surface]["created"] for surface in DAM_SURFACES)
    dam["updated"] = sum(dam[surface]["updated"] for surface in DAM_SURFACES)
    return dam


async def build() -> dict[str, Any]:
    """Idempotently materialise the demo knowledge dataset."""
    summary: dict[str, Any] = {"workspaces": 0, "workspace_knowledge": 0, "offer_knowledge": 0, "created": 0, "updated": 0}
    async with async_session_factory() as db:
        async with db.begin():
            workspaces = await _active_workspaces(db)
            summary["workspaces"] = len(workspaces)
            for workspace in workspaces:
                for knowledge_type, title, content in WORKSPACE_KNOWLEDGE:
                    outcome = await _upsert_knowledge(
                        db,
                        scope_type="workspace",
                        scope_id=workspace.id,
                        knowledge_type=knowledge_type,
                        title=title,
                        content=content,
                    )
                    summary[outcome] += 1
                    summary["workspace_knowledge"] += 1

                offers = (
                    await db.execute(select(Offer).where(Offer.workspace_id == workspace.id).order_by(Offer.created_at))
                ).scalars().all()
                for offer in offers:
                    for knowledge_type, title, content in OFFER_KNOWLEDGE:
                        outcome = await _upsert_knowledge(
                            db,
                            scope_type="offer",
                            scope_id=offer.id,
                            knowledge_type=knowledge_type,
                            title=title,
                            content=content,
                        )
                        summary[outcome] += 1
                        summary["offer_knowledge"] += 1

                # Accumulate, never assign: the loop covers every active
                # workspace, so assigning would report only the last one's
                # numbers while the rows themselves were correct.
                _accumulate(summary, "kols", await _seed_kols(db, workspace))
                _accumulate(summary, "topic_plans", await _seed_topic_plans(db, workspace, list(offers)))
                _accumulate(summary, "image_jobs", await _seed_image_jobs(db, workspace, list(offers)))
                _accumulate(summary, "memories", await _seed_memories(db, workspace, list(offers)))
                _accumulate(summary, "assistant", await _seed_assistant(db, workspace, list(offers)))
                _accumulate(summary, "usage_events", await _seed_usage_events(db, workspace))
                _accumulate(
                    summary,
                    "learning_weights",
                    await _seed_learning_weights(db, workspace, list(offers)),
                )
            # Asset slices hang off the shared asset table, not off a workspace.
            summary["asset_slices"] = await _seed_asset_slices(db)
    # DAM writes go over the Content->DAM contract, not through this session, so
    # they run after the Content transaction has committed.
    summary["dam"] = await _seed_dam()
    # Also contract traffic: it resolves a real dam.media_files row before the
    # Asset row may be written, so it cannot run inside the Content transaction.
    summary["dam_references"] = await _seed_content_dam_references()
    # Not scoped to a workspace: the binaries live in the shared uploads volume.
    summary["assets"] = await repair_asset_binaries()
    return summary


async def verify() -> dict[str, Any]:
    """Re-read what ``build`` claims to have written.

    Every assertion is a fact a demo walkthrough would notice: each workspace
    has enterprise-scoped knowledge, all nine types exist, and no offer is
    missing the selling point the coverage check looks for.
    """
    report: dict[str, Any] = {"ok": True, "problems": []}
    async with async_session_factory() as db:
        workspaces = await _active_workspaces(db)
        per_workspace: dict[str, dict[str, int]] = {}
        for workspace in workspaces:
            rows = (
                await db.execute(
                    select(KnowledgeItem).where(
                        KnowledgeItem.scope_type == "workspace",
                        KnowledgeItem.scope_id == workspace.id,
                    )
                )
            ).scalars().all()
            types = {row.knowledge_type for row in rows}
            per_workspace[workspace.name] = {"total": len(rows), "distinct_types": len(types)}
            if not rows:
                report["ok"] = False
                report["problems"].append(f"{workspace.name}: no enterprise-scoped knowledge")
            missing = sorted(set(KNOWLEDGE_TYPES) - types)
            if missing:
                report["ok"] = False
                report["problems"].append(f"{workspace.name}: missing knowledge types {missing}")

            offers = (
                await db.execute(select(Offer).where(Offer.workspace_id == workspace.id))
            ).scalars().all()
            offers_without_selling_point = []
            for offer in offers:
                found = await db.scalar(
                    select(KnowledgeItem.id).where(
                        KnowledgeItem.scope_type == "offer",
                        KnowledgeItem.scope_id == offer.id,
                        KnowledgeItem.knowledge_type == "selling_point",
                    ).limit(1)
                )
                if found is None:
                    offers_without_selling_point.append(str(offer.id))
            if offers_without_selling_point:
                report["ok"] = False
                report["problems"].append(
                    f"{workspace.name}: offers without a selling_point: {offers_without_selling_point}"
                )
        # Asset binaries are workspace-agnostic; every referenced file must exist
        # or the UI shows a broken thumbnail and the file/thumbnail endpoints 404.
        base = Path(settings.STORAGE_BASE_PATH)
        missing_files: list[str] = []
        for asset in (await db.execute(select(Asset))).scalars().all():
            for uri in (asset.storage_uri, asset.preview_uri):
                if uri and not (base / uri).exists():
                    missing_files.append(str(uri))
        if missing_files:
            report["ok"] = False
            report["problems"].append(
                f"{len(missing_files)} asset files missing, e.g. {missing_files[:3]}"
            )
        report["asset_files_missing"] = len(missing_files)
        # DAM: a media row is only servable when DAM observed a real object with
        # its own S3 client, so reading the rows back through the contract *is*
        # the assertion — ``_contract_media_response`` answers
        # ``409 STORAGE_METADATA_UNVERIFIED`` instead of returning a row whose
        # ``checksum``/``etag`` are missing.
        dam_report: dict[str, Any] = {"workspaces": {}, "problems": []}
        targets, skipped = await _dam_targets(db)
        if skipped:
            dam_report["skipped_workspaces"] = skipped
        if not targets:
            report["ok"] = False
            report["problems"].append("DAM: no active workspace has an enabled, verified binding")
        client = get_dam_contract_client()
        for workspace_id, workspace_name, _dam_workspace_id, binding in targets:
            try:
                page = await client.list_media(
                    binding=binding, query={"page": 1, "page_size": 100}
                )
                unverified = [item.title for item in page.data if not item.checksum or not item.etag]
                dam_report["workspaces"][workspace_name] = {
                    "media": page.total,
                    "read_back": len(page.data),
                    "missing_storage_metadata": unverified,
                }
                if unverified:
                    report["ok"] = False
                    report["problems"].append(
                        f"DAM {workspace_name}: media without observed checksum/etag: {unverified[:3]}"
                    )
                if page.data:
                    detail = await client.get_media(binding=binding, media_id=page.data[0].id)
                    dam_report["workspaces"][workspace_name]["detail_id"] = str(detail.id)
                    if not detail.checksum or not detail.etag:
                        report["ok"] = False
                        report["problems"].append(
                            f"DAM {workspace_name}: media detail lacks observed metadata"
                        )
                # D32: a finished video is only honest if it came off the real
                # approval chain, so read back that it exists, that it carries
                # the snapshot hash the chain is keyed on, and that the only
                # video still pending is the named CONSIST-01 fixture.
                videos = await client.list_videos(
                    binding=binding, query={"page": 1, "page_size": 100}
                )
                stranded = [
                    item.title for item in videos.data if item.review_status == "pending_review"
                ]
                pending_titles = {
                    str(row[0])
                    for row in (
                        await db.execute(
                            text(
                                "SELECT title FROM dam.finished_videos"
                                " WHERE workspace_id = :workspace_id"
                                " AND review_status = 'pending_review'"
                            ),
                            {"workspace_id": _dam_workspace_id},
                        )
                    ).all()
                }
                dam_report["workspaces"][workspace_name]["finished_videos"] = videos.total
                dam_report["workspaces"][workspace_name]["pending_videos"] = sorted(pending_titles)
                if videos.total == 0:
                    report["ok"] = False
                    report["problems"].append(
                        f"DAM {workspace_name}: no finished video (D32 not satisfied)"
                    )
                unknown_pending = sorted(pending_titles - {DAM_PENDING_VIDEO_SPEC[0]})
                if unknown_pending:
                    report["ok"] = False
                    report["problems"].append(
                        f"DAM {workspace_name}: finished videos left pending_review:"
                        f" {unknown_pending[:3]}"
                    )
            except Exception as exc:
                report["ok"] = False
                dam_report["problems"].append(f"{workspace_name}: {type(exc).__name__}: {exc}")
        if dam_report["problems"]:
            report["problems"].extend(
                f"DAM readback failed: {item}" for item in dam_report["problems"]
            )
        report["dam"] = dam_report

        # CONSIST-01: the card needs a ``pending_review`` script *and* a
        # ``pending_review`` finished video alive at the same moment, so the two
        # are asserted together per Workspace. Checking either alone is the
        # failure mode this gap was originally reported as.
        consist_report: dict[str, Any] = {"workspaces": {}}
        for _ws, workspace_name, dam_workspace_id, _binding in targets:
            pending_scripts = [
                str(row[0])
                for row in (
                    await db.execute(
                        text(
                            "SELECT title FROM dam.scripts"
                            " WHERE workspace_id = :workspace_id AND status = 'pending_review'"
                            " ORDER BY title"
                        ),
                        {"workspace_id": dam_workspace_id},
                    )
                ).all()
            ]
            pending_videos = [
                str(row[0])
                for row in (
                    await db.execute(
                        text(
                            "SELECT title FROM dam.finished_videos"
                            " WHERE workspace_id = :workspace_id"
                            " AND review_status = 'pending_review' ORDER BY title"
                        ),
                        {"workspace_id": dam_workspace_id},
                    )
                ).all()
            ]
            consist_report["workspaces"][workspace_name] = {
                "pending_scripts": pending_scripts,
                "pending_videos": pending_videos,
            }
            if not pending_scripts:
                report["ok"] = False
                report["problems"].append(
                    f"CONSIST-01 {workspace_name}: no pending_review script"
                )
            if not pending_videos:
                report["ok"] = False
                report["problems"].append(
                    f"CONSIST-01 {workspace_name}: no pending_review finished video"
                )
            if DAM_PENDING_VIDEO_SPEC[0] not in pending_videos:
                report["ok"] = False
                report["problems"].append(
                    f"CONSIST-01 {workspace_name}: the pending fixture video"
                    f" 「{DAM_PENDING_VIDEO_SPEC[0]}」 is missing (only {pending_videos})"
                )
        report["consist_01"] = consist_report

        # SELFTAG-01: an Offer needs a DAM soft-referenced Asset whose source
        # row still exists in ``dam.media_files`` and whose provenance block
        # carries no DAM tag snapshot (D3). The tag keys are checked by name
        # rather than by "tags_json is empty", because the whole point of the
        # card is that a *non-empty* tag set is legitimate as long as it did not
        # come from DAM.
        selftag_report: dict[str, Any] = {"references": [], "problems": []}
        references = (
            await db.execute(
                select(Asset).where(Asset.source_domain == "dam").order_by(Asset.created_at)
            )
        ).scalars().all()
        tag_snapshot_keys = ("source_tags_snapshot", "custom_tags_snapshot")
        for asset in references:
            source = (asset.metadata_json or {}).get("source")
            source = source if isinstance(source, dict) else {}
            media_exists = False
            if asset.source_resource_id:
                try:
                    media_exists = (
                        await db.scalar(
                            text("SELECT 1 FROM dam.media_files WHERE id = :id"),
                            {"id": uuid.UUID(asset.source_resource_id)},
                        )
                    ) is not None
                except ValueError:
                    media_exists = False
            leaked = sorted(key for key in tag_snapshot_keys if key in source)
            selftag_report["references"].append(
                {
                    "asset_id": str(asset.id),
                    "scope_type": asset.scope_type,
                    "source_resource_id": asset.source_resource_id,
                    "media_exists": media_exists,
                    "tag_snapshot_keys": leaked,
                }
            )
            if not media_exists:
                report["ok"] = False
                selftag_report["problems"].append(
                    f"asset {asset.id}: source_resource_id points at no dam.media_files row"
                )
            if leaked:
                report["ok"] = False
                selftag_report["problems"].append(
                    f"asset {asset.id}: DAM tag snapshot keys present in metadata_json: {leaked}"
                )
        if not references:
            report["ok"] = False
            selftag_report["problems"].append(
                "no asset carries source_domain='dam' (SELFTAG-01 not satisfied)"
            )
        if selftag_report["problems"]:
            report["ok"] = False
            report["problems"].extend(
                f"SELFTAG-01: {item}" for item in selftag_report["problems"]
            )
        report["selftag_01"] = selftag_report
        report["workspaces"] = per_workspace
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify"))
    args = parser.parse_args()
    result = asyncio.run(build() if args.command == "build" else verify())
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    if args.command == "verify" and not result.get("ok", True):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
