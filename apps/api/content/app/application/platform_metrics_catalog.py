"""Canonical platform aliases and safe manual-metrics catalog.

The shipped generation registry remains the source for platform labels and display
names.  This module adds only the stable canonical/metrics metadata needed by the
publishing ledger; it is not a second platform table and does not advertise new
draft executors.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Any, Literal, Mapping

from app.application.script_platforms import get_platform

MetricRequiredness = Literal["required_when_visible", "optional", "provisional"]
MetricValueType = Literal["count", "decimal", "percentage", "currency", "duration"]
RateFamily = Literal[
    "native_rate",
    "exposure_action_rate",
    "content_consumption_action_rate",
    "audience_action_rate",
]


@dataclass(frozen=True)
class MetricDefinition:
    key: str
    label: str
    synonyms: tuple[str, ...]
    value_type: MetricValueType
    unit: str
    requiredness: MetricRequiredness
    mapping_target: str | None
    source_url: str
    source_date: str = "2026-07-17"
    confidence: Literal["verified", "official_page_pending_review", "provisional"] = "verified"

    @property
    def raw_field_aliases(self) -> tuple[str, ...]:
        """Platform spellings accepted at the ingest boundary."""

        return tuple(alias for alias in self.synonyms if alias != self.label)


@dataclass(frozen=True)
class EngagementRateRule:
    rate_key: str
    rate_family: RateFamily
    rule_version: str
    numerator_fields: tuple[str, ...]
    denominator_field: str
    semantic_label_zh: str
    numerator_label_zh: str
    denominator_label_zh: str
    unavailable_reason: str
    source_url: str
    source_date: str = "2026-08-10"
    confidence: Literal["verified", "product_defined"] = "verified"


@dataclass(frozen=True)
class PlatformCatalogDefinition:
    shipped_label: str
    canonical_platform: str
    default_content_type: str
    executor_alias: str | None
    draft_supported: bool
    metrics_by_content_type: dict[str, tuple[MetricDefinition, ...]]
    unsupported_reason: str | None = None


SHIPPED_PLATFORM_LABELS = (
    "blog",
    "discord",
    "douyin",
    "instagram_carousel",
    "linkedin",
    "reddit",
    "substack",
    "tiktok",
    "wechat_gzh",
    "wechat_video",
    "x_twitter",
    "xiaohongshu",
    "youtube_shorts",
)

PLATFORM_ALIASES = {
    "blog": "blog",
    "discord": "discord",
    "douyin": "douyin",
    "instagram": "instagram",
    "instagram_carousel": "instagram",
    "linkedin": "linkedin",
    "reddit": "reddit",
    "substack": "substack",
    "tiktok": "tiktok",
    "wechat_gzh": "wechat_official_account",
    "wechat_official_account": "wechat_official_account",
    "wechat_video": "wechat_channels",
    "wechat_channels": "wechat_channels",
    "x": "x",
    "x_twitter": "x",
    "xiaohongshu": "xiaohongshu",
    "youtube": "youtube",
    "youtube_shorts": "youtube",
}

DEFAULT_CONTENT_TYPES = {
    "blog": "article",
    "discord": "text_post",
    "douyin": "video",
    "instagram": "carousel",
    "linkedin": "post",
    "reddit": "post",
    "substack": "article",
    "tiktok": "video",
    "wechat_official_account": "article",
    "wechat_channels": "video",
    "x": "post",
    "xiaohongshu": "image_note",
    "youtube": "short",
}


def _metric(
    key: str,
    label: str,
    *synonyms: str,
    value_type: MetricValueType = "count",
    unit: str = "count",
    requiredness: MetricRequiredness = "optional",
    mapping_target: str | None = None,
    source_url: str,
    confidence: Literal["verified", "official_page_pending_review", "provisional"] = "verified",
) -> MetricDefinition:
    return MetricDefinition(
        key=key,
        label=label,
        synonyms=tuple(dict.fromkeys((label, *synonyms))),
        value_type=value_type,
        unit=unit,
        requiredness=requiredness,
        mapping_target=mapping_target,
        source_url=source_url,
        confidence=confidence,
    )


def _rate_rule(
    rate_key: str,
    rate_family: RateFamily,
    numerator_fields: tuple[str, ...],
    denominator_field: str,
    semantic_label_zh: str,
    numerator_label_zh: str,
    denominator_label_zh: str,
    *,
    source_url: str,
    unavailable_reason: str = "required_rate_fields_unavailable",
    confidence: Literal["verified", "product_defined"] = "product_defined",
) -> EngagementRateRule:
    return EngagementRateRule(
        rate_key=rate_key,
        rate_family=rate_family,
        rule_version="2026-08-10.v1",
        numerator_fields=numerator_fields,
        denominator_field=denominator_field,
        semantic_label_zh=semantic_label_zh,
        numerator_label_zh=numerator_label_zh,
        denominator_label_zh=denominator_label_zh,
        unavailable_reason=unavailable_reason,
        source_url=source_url,
        confidence=confidence,
    )


GA4 = "https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema"
DISCORD = "https://support.discord.com/hc/en-us/articles/360032807371-Server-Insights-FAQ"
INSTAGRAM = "https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights"
LINKEDIN_ORG = "https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/share-statistics"
REDDIT = "https://support.reddithelp.com/hc/en-us/articles/35363096996500-Post-Comment-Insights"
SUBSTACK = "https://support.substack.com/hc/en-us/articles/5320347155860-A-guide-to-Substack-metrics"
TIKTOK = "https://developers.tiktok.com/doc/research-api-specs-query-videos"
WECHAT = "https://developers.weixin.qq.com/doc/offiaccount/Analytics/Graphic_Analysis_Data_Interface.html"
X_DOCS = "https://docs.x.com/x-api/fundamentals/data-dictionary"
XHS = "https://creator.xiaohongshu.com"
CHANNELS = "https://channels.weixin.qq.com"
YOUTUBE = "https://developers.google.com/youtube/analytics/metrics"


_CATALOG: tuple[PlatformCatalogDefinition, ...] = (
    PlatformCatalogDefinition(
        "blog", "blog", "article", None, False,
        {"article": (
            _metric("sessions", "会话数", "sessions", requiredness="required_when_visible", mapping_target="content_performance.sessions", source_url=GA4),
            _metric("views", "浏览量", "screenPageViews", requiredness="required_when_visible", mapping_target="content_performance.views", source_url=GA4),
            _metric("active_users", "活跃用户", "activeUsers", mapping_target="content_performance.active_users", source_url=GA4),
            _metric("engaged_sessions", "互动会话", "engagedSessions", mapping_target="content_performance.engaged_sessions", source_url=GA4),
            _metric("key_events", "关键事件", "keyEvents", mapping_target="content_performance.key_events", source_url=GA4),
            _metric("attributed_revenue", "归因收入", "totalRevenue", value_type="currency", unit="CNY", mapping_target="content_performance.attributed_revenue", source_url=GA4),
        )},
    ),
    PlatformCatalogDefinition(
        "discord", "discord", "text_post", None, False, {"text_post": ()},
        unsupported_reason="Discord 官方 Server Insights 为服务器级聚合，不能归因到单条内容。",
    ),
    PlatformCatalogDefinition(
        "douyin", "douyin", "video", None, False,
        {"video": tuple(
            _metric(key, label, requiredness="provisional", mapping_target=None, source_url="", confidence="provisional")
            for key, label in (("views", "播放量"), ("likes", "点赞"), ("comments", "评论"), ("shares", "分享"))
        )},
    ),
    PlatformCatalogDefinition(
        "instagram_carousel", "instagram", "carousel", None, False,
        {"carousel": (
            _metric("views", "浏览量", "views", requiredness="required_when_visible", mapping_target="content_performance.views", source_url=INSTAGRAM),
            _metric("reach", "覆盖人数", "reach", requiredness="required_when_visible", mapping_target="content_performance.reach", source_url=INSTAGRAM),
            _metric("likes", "点赞", "likes", requiredness="required_when_visible", mapping_target="content_performance.likes", source_url=INSTAGRAM),
            _metric("comments", "评论", "comments", requiredness="required_when_visible", mapping_target="content_performance.comments", source_url=INSTAGRAM),
            _metric("saves", "收藏", "saved", mapping_target="content_performance.saves", source_url=INSTAGRAM),
            _metric("shares", "分享", "shares", mapping_target="content_performance.shares", source_url=INSTAGRAM),
            _metric("reposts", "转发", "reposts", mapping_target="content_performance.reposts", source_url=INSTAGRAM),
            _metric("instagram_action_total", "Instagram 操作总数", "total_interactions", mapping_target="content_performance.instagram_action_total", source_url=INSTAGRAM),
            _metric("profile_visits", "主页访问", "profile_visits", mapping_target="content_performance.profile_visits", source_url=INSTAGRAM),
        )},
    ),
    PlatformCatalogDefinition(
        "linkedin", "linkedin", "post", None, False,
        {"post": (
            _metric("impressions", "展示次数", "impressionCount", requiredness="required_when_visible", mapping_target="impressions", source_url=LINKEDIN_ORG),
            _metric("reach", "触达成员", "uniqueImpressionsCount", mapping_target="content_performance.reach", source_url=LINKEDIN_ORG),
            _metric("reactions", "回应", "likeCount", requiredness="required_when_visible", mapping_target="content_performance.reactions", source_url=LINKEDIN_ORG),
            _metric("comments", "评论", "commentCount", requiredness="required_when_visible", mapping_target="content_performance.comments", source_url=LINKEDIN_ORG),
            _metric("reshares", "转发", "shareCount", mapping_target="content_performance.reshares", source_url=LINKEDIN_ORG),
            _metric("saves", "收藏", "saveCount", mapping_target="content_performance.saves", source_url=LINKEDIN_ORG),
            _metric("sends", "私信发送", "sendCount", mapping_target="content_performance.sends", source_url=LINKEDIN_ORG),
            _metric("clicks", "点击", "clickCount", mapping_target="content_performance.clicks", source_url=LINKEDIN_ORG),
        ), "article": ()},
    ),
    PlatformCatalogDefinition(
        "reddit", "reddit", "post", None, False,
        {"post": tuple(
            _metric(key, label, value_type=("percentage" if key == "upvote_rate" else "count"), unit=("percent" if key == "upvote_rate" else "count"), source_url=REDDIT, confidence="official_page_pending_review")
            for key, label in (("views", "浏览量"), ("upvotes", "赞成票"), ("upvote_rate", "赞成率"), ("comments", "评论"), ("shares", "分享"), ("reposts", "转帖"), ("awards", "奖励"))
        )},
    ),
    PlatformCatalogDefinition(
        "substack", "substack", "article", None, False,
        {"article": tuple(
            _metric(key, label, value_type=("percentage" if key in {"open_rate", "delivery_rate"} else "currency" if key == "attributed_revenue" else "count"), unit=("percent" if key in {"open_rate", "delivery_rate"} else "CNY" if key == "attributed_revenue" else "count"), mapping_target=f"content_performance.{key}", source_url=SUBSTACK, confidence="official_page_pending_review")
            for key, label in (("recipients", "收件人"), ("opens", "打开数"), ("open_rate", "打开率"), ("delivery_rate", "送达率"), ("views", "浏览量"), ("link_clicks", "链接点击"), ("likes", "点赞"), ("comments", "评论"), ("shares", "分享"), ("free_subscriptions", "免费订阅"), ("paid_subscriptions", "付费订阅"), ("attributed_revenue", "归因收入"))
        )},
    ),
    PlatformCatalogDefinition(
        "tiktok", "tiktok", "video", None, False,
        {"video": tuple(
            _metric(key, label, requiredness="required_when_visible", mapping_target=f"content_performance.{key}", source_url=TIKTOK)
            for key, label in (("views", "播放量"), ("likes", "点赞"), ("comments", "评论"), ("shares", "分享"))
        )},
    ),
    PlatformCatalogDefinition(
        "wechat_gzh", "wechat_official_account", "article", "wechat_official_account", True,
        {"article": (
            _metric("reading_users", "阅读人数", "int_page_read_user", requiredness="required_when_visible", mapping_target="content_performance.reading_users", source_url=WECHAT),
            _metric("reading_count", "阅读次数", "int_page_read_count", requiredness="required_when_visible", mapping_target="content_performance.reading_count", source_url=WECHAT),
            _metric("original_page_users", "原文页人数", "ori_page_read_user", mapping_target="content_performance.original_page_users", source_url=WECHAT),
            _metric("original_page_count", "原文页次数", "ori_page_read_count", mapping_target="content_performance.original_page_count", source_url=WECHAT),
            _metric("share_users", "分享人数", "share_user", mapping_target="content_performance.share_users", source_url=WECHAT),
            _metric("share_count", "分享次数", "share_count", mapping_target="content_performance.share_count", source_url=WECHAT),
            _metric("favorites", "收藏", "add_to_fav_user", mapping_target="content_performance.saves", source_url=WECHAT),
        )},
    ),
    PlatformCatalogDefinition(
        "wechat_video", "wechat_channels", "video", "wechat_channels", False,
        {"video": tuple(
            _metric(key, label, requiredness="provisional", mapping_target=None, source_url=CHANNELS, confidence="provisional")
            for key, label in (("views", "播放量"), ("likes", "喜欢"), ("comments", "评论"), ("shares", "转发"))
        )},
    ),
    PlatformCatalogDefinition(
        "x_twitter", "x", "post", None, False,
        {"post": (
            _metric("impressions", "展示次数", "impression_count", requiredness="required_when_visible", mapping_target="impressions", source_url=X_DOCS),
            _metric("likes", "点赞", "like_count", requiredness="required_when_visible", mapping_target="content_performance.likes", source_url=X_DOCS),
            _metric("replies", "回复", "reply_count", requiredness="required_when_visible", mapping_target="content_performance.replies", source_url=X_DOCS),
            _metric("reposts", "转帖", "retweet_count", requiredness="required_when_visible", mapping_target="content_performance.reposts", source_url=X_DOCS),
            _metric("quotes", "引用", "quote_count", mapping_target="content_performance.quotes", source_url=X_DOCS),
            _metric("bookmarks", "书签", "bookmark_count", mapping_target="content_performance.saves", source_url=X_DOCS),
            _metric("profile_clicks", "主页点击", requiredness="provisional", mapping_target=None, source_url=X_DOCS, confidence="provisional"),
            _metric("url_clicks", "链接点击", requiredness="provisional", mapping_target=None, source_url=X_DOCS, confidence="provisional"),
        )},
    ),
    PlatformCatalogDefinition(
        "xiaohongshu", "xiaohongshu", "image_note", "xiaohongshu", True,
        {"image_note": (
            _metric("likes", "点赞", "点赞数", mapping_target="content_performance.likes", source_url=XHS),
            _metric("comments", "评论", "评论数", mapping_target="content_performance.comments", source_url=XHS),
            _metric("collects", "收藏", "收藏数", mapping_target="content_performance.collects", source_url=XHS),
            _metric("views", "浏览量", requiredness="provisional", mapping_target=None, source_url=XHS, confidence="provisional"),
            _metric("shares", "分享", requiredness="provisional", mapping_target=None, source_url=XHS, confidence="provisional"),
            _metric("follows", "涨粉", requiredness="provisional", mapping_target=None, source_url=XHS, confidence="provisional"),
        )},
    ),
    PlatformCatalogDefinition(
        "youtube_shorts", "youtube", "short", None, False,
        {"short": (
            _metric("views", "观看次数", "views", requiredness="required_when_visible", mapping_target="content_performance.views", source_url=YOUTUBE),
            _metric("engaged_views", "互动观看", "engagedViews", requiredness="required_when_visible", mapping_target="content_performance.engaged_views", source_url=YOUTUBE),
            _metric("likes", "点赞", "likes", requiredness="required_when_visible", mapping_target="content_performance.likes", source_url=YOUTUBE),
            _metric("comments", "评论", "comments", requiredness="required_when_visible", mapping_target="content_performance.comments", source_url=YOUTUBE),
            _metric("shares", "分享", "shares", mapping_target="content_performance.shares", source_url=YOUTUBE),
            _metric("subscribers_gained", "新增订阅", "subscribersGained", mapping_target="content_performance.subscribers_gained", source_url=YOUTUBE),
            _metric("subscribers_lost", "流失订阅", "subscribersLost", mapping_target="content_performance.subscribers_lost", source_url=YOUTUBE),
            _metric("watch_time", "观看时长", "estimatedMinutesWatched", value_type="duration", unit="minutes", mapping_target="content_performance.watch_time", source_url=YOUTUBE),
            _metric("average_view_duration", "平均观看时长", "averageViewDuration", value_type="duration", unit="seconds", mapping_target="content_performance.average_view_duration", source_url=YOUTUBE),
        )},
    ),
)

_RATE_RULES: dict[tuple[str, str], EngagementRateRule] = {
    ("blog", "article"): _rate_rule(
        "ga4_engagement_rate",
        "native_rate",
        ("engaged_sessions",),
        "sessions",
        "GA4 会话互动率",
        "互动会话数",
        "会话数",
        source_url=GA4,
        confidence="verified",
    ),
    ("linkedin", "post"): _rate_rule(
        "linkedin_post_engagement_rate",
        "exposure_action_rate",
        ("clicks", "reactions", "comments", "reshares"),
        "impressions",
        "LinkedIn 帖子互动率",
        "点击、回应、评论与转发之和",
        "展示次数",
        source_url=LINKEDIN_ORG,
    ),
    ("instagram", "carousel"): _rate_rule(
        "instagram_carousel_engagement_rate",
        "exposure_action_rate",
        ("instagram_action_total",),
        "reach",
        "Instagram 轮播互动率",
        "Instagram 操作总数",
        "覆盖人数",
        source_url=INSTAGRAM,
    ),
    ("wechat_official_account", "article"): _rate_rule(
        "wechat_article_share_save_rate",
        "content_consumption_action_rate",
        ("share_users", "favorites"),
        "reading_users",
        "公众号文章分享收藏率",
        "分享人数与收藏人数之和",
        "阅读人数",
        source_url=WECHAT,
    ),
    ("substack", "article"): _rate_rule(
        "substack_native_open_rate",
        "native_rate",
        ("opens",),
        "recipients",
        "Substack 打开率",
        "打开数",
        "收件人数",
        source_url=SUBSTACK,
        confidence="verified",
    ),
    ("x", "post"): _rate_rule(
        "x_post_engagement_rate",
        "exposure_action_rate",
        ("likes", "replies", "reposts", "quotes", "bookmarks"),
        "impressions",
        "X 帖子互动率",
        "点赞、回复、转帖、引用与书签之和",
        "展示次数",
        source_url=X_DOCS,
    ),
    ("youtube", "short"): _rate_rule(
        "youtube_short_engagement_rate",
        "content_consumption_action_rate",
        ("likes", "comments", "shares"),
        "views",
        "YouTube Shorts 互动率",
        "点赞、评论与分享之和",
        "观看次数",
        source_url=YOUTUBE,
    ),
}

_BY_SHIPPED = {entry.shipped_label: entry for entry in _CATALOG}
_BY_CANONICAL: dict[str, PlatformCatalogDefinition] = {}
for _entry in _CATALOG:
    _BY_CANONICAL.setdefault(_entry.canonical_platform, _entry)


def normalize_platform_key(value: str) -> str:
    raw = str(value or "").strip().lower()
    canonical = PLATFORM_ALIASES.get(raw)
    if canonical is None:
        raise ValueError(f"Unknown platform key: {value}")
    return canonical


def default_content_type(value: str) -> str:
    return DEFAULT_CONTENT_TYPES[normalize_platform_key(value)]


def get_catalog_definition(platform_key: str) -> PlatformCatalogDefinition:
    raw = str(platform_key or "").strip().lower()
    if raw in _BY_SHIPPED:
        return _BY_SHIPPED[raw]
    canonical = normalize_platform_key(raw)
    return _BY_CANONICAL[canonical]


def list_catalog_definitions() -> tuple[PlatformCatalogDefinition, ...]:
    # Fail loudly if the shipped registry and the metrics catalog drift apart.
    missing = [label for label in SHIPPED_PLATFORM_LABELS if get_platform(label) is None]
    if missing:
        raise RuntimeError(f"Shipped platform registry is missing: {', '.join(missing)}")
    return _CATALOG


def platform_display_name(shipped_label: str) -> str:
    platform = get_platform(shipped_label)
    return platform.name_zh if platform is not None else shipped_label


def applicable_metrics(platform_key: str, content_type_key: str | None = None) -> tuple[MetricDefinition, ...]:
    entry = get_catalog_definition(platform_key)
    content_type = str(content_type_key or entry.default_content_type).strip().lower()
    if content_type not in entry.metrics_by_content_type:
        raise ValueError(
            f"Unsupported content type '{content_type}' for platform '{entry.canonical_platform}'"
        )
    return entry.metrics_by_content_type[content_type]


def engagement_rate_rule(
    platform_key: str,
    content_type_key: str | None = None,
) -> EngagementRateRule | None:
    canonical = normalize_platform_key(platform_key)
    content_type = str(content_type_key or DEFAULT_CONTENT_TYPES[canonical]).strip().lower()
    return _RATE_RULES.get((canonical, content_type))


def normalize_raw_metric_fields(
    platform_key: str,
    content_type_key: str | None,
    supplied: Mapping[str, Any],
) -> dict[str, float | int]:
    """Normalize catalog aliases without inventing values or aggregate fields."""

    metrics = applicable_metrics(platform_key, content_type_key)
    aliases: dict[str, str] = {}
    for metric in metrics:
        aliases[metric.key] = metric.key
        aliases.update({alias: metric.key for alias in metric.raw_field_aliases})

    normalized: dict[str, float | int] = {}
    unknown = sorted(set(supplied) - set(aliases))
    if unknown:
        raise ValueError(f"Unknown metric fields: {', '.join(unknown)}")
    for supplied_key, value in supplied.items():
        canonical_key = aliases[supplied_key]
        if canonical_key in normalized and normalized[canonical_key] != value:
            raise ValueError(f"Conflicting aliases supplied for metric '{canonical_key}'")
        normalized[canonical_key] = value
    return normalized


def derive_content_engagement_rate(
    platform_key: str,
    content_type_key: str | None,
    raw_fields: Mapping[str, float | int],
) -> tuple[float | None, dict[str, Any]]:
    """Apply only a named catalog rule; missing values remain unavailable."""

    canonical = normalize_platform_key(platform_key)
    content_type = str(content_type_key or DEFAULT_CONTENT_TYPES[canonical]).strip().lower()
    rule = engagement_rate_rule(canonical, content_type)
    base_context: dict[str, Any] = {
        "platform": canonical,
        "content_type": content_type,
        "raw_platform_fields": dict(raw_fields),
    }
    if rule is None:
        return None, {
            **base_context,
            "unavailable_reason": "catalog_rate_rule_unavailable",
        }

    context = {
        **base_context,
        "rate_key": rule.rate_key,
        "rate_family": rule.rate_family,
        "rule_version": rule.rule_version,
        "semantic_label_zh": rule.semantic_label_zh,
        "numerator_fields": list(rule.numerator_fields),
        "numerator_label_zh": rule.numerator_label_zh,
        "denominator_field": rule.denominator_field,
        "denominator_label_zh": rule.denominator_label_zh,
        "declared_unavailable_reason": rule.unavailable_reason,
        "source_url": rule.source_url,
        "source_date": rule.source_date,
        "confidence": rule.confidence,
    }
    missing_numerator = [field for field in rule.numerator_fields if field not in raw_fields]
    if missing_numerator:
        return None, {
            **context,
            "unavailable_reason": "numerator_fields_missing",
            "missing_fields": missing_numerator,
        }
    if rule.denominator_field not in raw_fields:
        return None, {
            **context,
            "unavailable_reason": "denominator_field_missing",
            "missing_fields": [rule.denominator_field],
        }

    invalid_fields = [
        field
        for field in (*rule.numerator_fields, rule.denominator_field)
        if isinstance(raw_fields[field], bool)
        or not isinstance(raw_fields[field], (int, float))
        or not isfinite(float(raw_fields[field]))
        or float(raw_fields[field]) < 0
    ]
    if invalid_fields:
        return None, {
            **context,
            "unavailable_reason": "raw_rate_fields_invalid",
            "invalid_fields": invalid_fields,
        }

    denominator = float(raw_fields[rule.denominator_field])
    if denominator <= 0:
        return None, {
            **context,
            "denominator": denominator,
            "unavailable_reason": "denominator_not_positive",
        }
    numerator = sum(float(raw_fields[field]) for field in rule.numerator_fields)
    rate = numerator / denominator
    return rate, {
        **context,
        "numerator": numerator,
        "denominator": denominator,
        "unavailable_reason": None,
    }
