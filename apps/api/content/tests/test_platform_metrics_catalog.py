import pytest
from pydantic import ValidationError

from app.application.platform_metrics_catalog import (
    SHIPPED_PLATFORM_LABELS,
    applicable_metrics,
    default_content_type,
    get_catalog_definition,
    list_catalog_definitions,
    normalize_platform_key,
)
from app.schemas.publishing_executor import PlatformMetricsCatalogResponse


def test_catalog_covers_exact_shipped_platform_labels():
    entries = list_catalog_definitions()
    assert tuple(entry.shipped_label for entry in entries) == SHIPPED_PLATFORM_LABELS
    assert len({entry.canonical_platform for entry in entries}) == 13


def test_aliases_resolve_to_one_canonical_platform_and_default_content_type():
    expected = {
        "wechat_gzh": ("wechat_official_account", "article"),
        "wechat_official_account": ("wechat_official_account", "article"),
        "wechat_video": ("wechat_channels", "video"),
        "wechat_channels": ("wechat_channels", "video"),
        "x_twitter": ("x", "post"),
        "x": ("x", "post"),
        "instagram_carousel": ("instagram", "carousel"),
        "instagram": ("instagram", "carousel"),
        "youtube_shorts": ("youtube", "short"),
        "youtube": ("youtube", "short"),
    }
    for alias, (canonical, content_type) in expected.items():
        assert normalize_platform_key(alias) == canonical
        assert default_content_type(alias) == content_type


def test_catalog_separates_content_types_and_does_not_advertise_extra_executors():
    linkedin = get_catalog_definition("linkedin")
    assert set(linkedin.metrics_by_content_type) == {"post", "article"}
    assert applicable_metrics("linkedin", "post")
    assert applicable_metrics("linkedin", "article") == ()

    draft_supported = {entry.shipped_label for entry in list_catalog_definitions() if entry.draft_supported}
    assert draft_supported == {"wechat_gzh", "xiaohongshu"}


def test_provisional_fields_never_become_required_or_mapped():
    for platform in ("douyin", "wechat_video"):
        metrics = applicable_metrics(platform)
        assert metrics
        assert all(field.requiredness == "provisional" for field in metrics)
        assert all(field.mapping_target is None for field in metrics)

    creator_only = {field.key: field for field in applicable_metrics("xiaohongshu")}
    for key in ("views", "shares", "follows"):
        assert creator_only[key].requiredness == "provisional"
        assert creator_only[key].mapping_target is None


def test_discord_explicitly_reports_per_content_metrics_as_unsupported():
    discord = get_catalog_definition("discord")
    assert applicable_metrics("discord", "text_post") == ()
    assert discord.unsupported_reason
    assert "服务器级" in discord.unsupported_reason


def test_catalog_contains_only_safe_metadata():
    serialized = repr(list_catalog_definitions()).lower()
    for forbidden in ("cookie", "token", "remote_id", "artifact_ref", "local_path", "profile_root"):
        assert forbidden not in serialized


def test_catalog_dto_financial_metadata_is_typed_and_extra_forbidden():
    response = PlatformMetricsCatalogResponse(entries=[])
    assert response.financial_metadata.currency == "ISO-4217"
    assert response.financial_metadata.attribution_window_days == 14

    with pytest.raises(ValidationError, match="extra_forbidden"):
        PlatformMetricsCatalogResponse(
            entries=[],
            financial_metadata={
                "currency": "ISO-4217",
                "timezone": "IANA",
                "exchange_rate_target": "CNY",
                "attribution_window_days": 14,
                "exchange_rate": 1,
            },
        )
