from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
import time
from typing import Any
import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.creation import Creation
from app.models.prediction_snapshot import PredictionSnapshot, PublishingPredictionSnapshot
from app.models.publishing_job import PublishingJob
from app.schemas.prediction import (
    APPROVED_PREDICTION_PROFILES,
    PREDICTION_PROFILE_DEFAULT,
    PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE,
    PredictionProfile,
    PredictionShadowGateResponse,
)

ORANSIM_PREDICT_PATH = "/api/predict"
ORANSIM_LIGHTGBM_PATH = "/api/v2/world_model/predict"
PERCENTILE_STD_FACTOR = 0.44
LIGHTGBM_MODEL_NAME = "lightgbm_quantile"
LIGHTGBM_MODEL_VERSION = "0.2.0-alpha"
# Oransim's shipped artifact stores feature_version=demo_v2, but its current
# v2 response does not return that field. Keep the verified compatibility pair
# explicit and fail on any other model version. The mapped label is a recorded
# traceability limitation, not a functional route or production-success gate.
LIGHTGBM_FEATURE_VERSION_BY_MODEL_VERSION = {LIGHTGBM_MODEL_VERSION: "demo_v2"}
LIGHTGBM_FEATURE_VERSION = LIGHTGBM_FEATURE_VERSION_BY_MODEL_VERSION[LIGHTGBM_MODEL_VERSION]
PERSONA_REQUIRED_SOULS = 8
PERSONA_FACTOR_MIN = 0.8
PERSONA_FACTOR_MAX = 1.2
SHADOW_GATE_ITEMS = 10_000
SHADOW_GATE_DAYS = 30
PREDICTION_INTERNAL_INPUT = "__prediction_input_snapshot"
PREDICTION_INTERNAL_PERSONA = "__persona_provenance"
_SENSITIVE_SNAPSHOT_KEYS = frozenset(
    {
        "api_key",
        "base_url",
        "credential",
        "credentials",
        "llm_provider",
        "persona_card",
        "prompt",
        "raw_prompt",
        "raw_response",
        "_raw_response",
        "full_response",
        "secret",
        "token",
        "_raw_preview",
    }
)
SUPPORTED_PLATFORMS = frozenset(
    {
        "douyin",
        "xhs",
        "tiktok",
        "bilibili",
        "kuaishou",
        "instagram",
        "youtube_shorts",
    }
)
PLATFORM_ALIASES = {
    "xiaohongshu": "xhs",
    "rednote": "xhs",
    "xhs": "xhs",
    "douyin": "douyin",
    "tiktok": "tiktok",
    "bilibili": "bilibili",
    "kuaishou": "kuaishou",
    "instagram": "instagram",
    "youtube_shorts": "youtube_shorts",
}
TEST_MODE_DEFAULTS = {
    "n_souls": 16,
    "lifecycle_days": 7,
}

LIGHTGBM_PLATFORM_IDS = {
    "xhs": 0,
    "douyin": 1,
    "tiktok": 2,
    "bilibili": 3,
    "kuaishou": 4,
    "instagram": 5,
    "youtube_shorts": 6,
}
LIGHTGBM_NICHES = frozenset(
    {"beauty", "fashion", "food", "electronics", "travel", "parenting", "fitness", "home", "beverage", "pet"}
)


@dataclass
class PredictionRouteError(Exception):
    failure_source: str
    profile: str
    mode: str
    platform: str
    input_snapshot: dict[str, Any]
    message: str
    persona_provenance: list[dict[str, Any]] | None = None
    persona_source: str | None = None

    def __str__(self) -> str:
        return self.message

OPENAI_COMPATIBLE_PROVIDERS = frozenset(
    {
        "openai",
        "openai_compat",
        "openai_compatible",
        "custom",
        "deepseek",
        "deepseek_api",
        "deepseek_compatible",
        "kimi",
        "grok",
        "minimax",
        "ollama",
    }
)


def _build_llm_provider_override(llm_config: Any | None) -> dict[str, Any] | None:
    if llm_config is None:
        return None
    # Production callers resolve providers through the governed scene path.
    # Re-check the approval flags at the route boundary so direct callers
    # cannot accidentally inject an inactive/unapproved credential.
    if not bool(getattr(llm_config, "is_active", False)):
        raise ValueError("persona_provider_inactive")
    if not bool(getattr(llm_config, "is_approved", False)):
        raise ValueError("persona_provider_unapproved")
    provider = str(getattr(llm_config, "provider", "") or "").strip().lower()
    # Provider labels are operator-entered and historically used spaces,
    # hyphens and slashes interchangeably.  Canonicalise those separators
    # before applying the explicit Oransim compatibility allow-list; unknown
    # values remain unsupported rather than falling through to another
    # credential or mock mode.
    provider = re.sub(r"[^a-z0-9]+", "_", provider).strip("_")
    source_provider = provider
    if provider in OPENAI_COMPATIBLE_PROVIDERS:
        provider = "openai"
    elif provider == "qwen":
        provider = "qwen_dashscope"
    if provider not in {"openai", "anthropic", "gemini", "qwen_dashscope"}:
        raise ValueError("Selected LLM provider is not supported by Oransim")
    api_key = str(getattr(llm_config, "api_key", "") or "").strip()
    base_url = str(getattr(llm_config, "base_url", "") or "").strip()
    model = str(getattr(llm_config, "model_name", "") or "").strip()
    if not api_key or not base_url or not model:
        raise ValueError("Selected Oransim LLM provider is incomplete")
    override: dict[str, Any] = {
        # ``provider`` is the Oransim transport protocol; source_provider is
        # the governed credential's real provider label retained for audit.
        "provider": provider,
        "source_provider": source_provider,
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
        "config_source": str(getattr(llm_config, "source", "global_scene_default")),
    }
    config_id = getattr(llm_config, "id", None)
    if config_id is not None:
        override["config_id"] = str(config_id)
    return override


def _resolve_platform(value: Any) -> str:
    raw = str(value or "").strip().lower()
    if not raw:
        return "douyin"
    platform = PLATFORM_ALIASES.get(raw, raw)
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Unsupported Oransim platform: {value}")
    return platform


def _normalize_platform_alloc(value: Any) -> dict[str, float]:
    if not isinstance(value, dict) or not value:
        raise ValueError("platform_alloc is required for Oransim prediction")

    normalized: dict[str, float] = {}
    for platform, weight in value.items():
        normalized[_resolve_platform(platform)] = float(weight)

    if not any(weight > 0 for weight in normalized.values()):
        raise ValueError("platform_alloc must contain at least one positive weight")
    return normalized


def build_prediction_payload(
    task_params: dict[str, Any] | None,
    creation: Creation,
    *,
    offer: Any | None = None,
    workspace_is_test: bool = False,
) -> dict[str, Any]:
    params = dict(task_params or {})
    if workspace_is_test:
        for key, value in TEST_MODE_DEFAULTS.items():
            params.setdefault(key, value)

    if "creative" in params and "platform_alloc" in params:
        payload = dict(params)
        payload["platform_alloc"] = _normalize_platform_alloc(payload["platform_alloc"])
        return payload

    structured = dict(creation.structured_content or {})
    caption = (
        params.get("creative_text")
        or structured.get("script_body")
        or creation.content
        or creation.title
    )
    platform = _resolve_platform(params.get("platform") or structured.get("platform_id") or "douyin")
    offer_budget = getattr(offer, "platform_budget_json", None) if offer is not None else None
    if isinstance(offer_budget, dict) and offer_budget:
        platform_budget = {key: float(value) for key, value in offer_budget.items() if float(value) > 0}
        total_budget = sum(platform_budget.values()) or float(params.get("total_budget", 50_000))
        platform_alloc = {
            _resolve_platform(key): round(value / total_budget, 6)
            for key, value in platform_budget.items()
            if value > 0
        }
    else:
        total_budget = float(params.get("total_budget", 50_000))
        platform_alloc = {platform: 1.0}
    kol_niche = params.get("kol_niche") or params.get("niche")
    target_niches = params.get("target_niches")
    if target_niches is None and kol_niche:
        target_niches = [kol_niche]

    payload = {
        "creative": {
            "caption": caption,
            "duration_sec": float(params.get("duration_sec", 15.0)),
            "visual_style": params.get("visual_style", "bright"),
            "music_mood": params.get("music_mood", "upbeat"),
            "has_celeb": bool(params.get("has_celeb", False)),
        },
        "total_budget": float(total_budget),
        "platform_alloc": platform_alloc,
        "kol_niche": kol_niche,
        "target_niches": target_niches,
        "category": params.get("category"),
        "own_brand": params.get("own_brand"),
        "competitors": list(params.get("competitors") or []),
        "n_souls": int(params.get("n_souls", 100)),
        "lifecycle_days": int(params.get("lifecycle_days", 14)),
        "use_llm": bool(params.get("use_llm", False)),
        "real_kol": _extract_real_kol(creation),
    }
    conv_value = getattr(offer, "conv_value_cny", None) if offer is not None else None
    if conv_value is not None:
        payload["conv_value_cny"] = float(conv_value)
    return payload


def _extract_real_kol(creation: Creation) -> dict | None:
    """If the creation has a selected KOL from review stage, return it
    as a ``real_kol`` dict for the Oransim PredictRequest."""
    structured = dict(creation.structured_content or {})
    review_config = structured.get("review_config") or {}
    selected_kol = review_config.get("selected_kol") or {}
    if not selected_kol.get("kol_profile_id"):
        return None
    return {
        "kol_profile_id": selected_kol["kol_profile_id"],
        "display_name": selected_kol.get("kol_display_name", ""),
        "platform": selected_kol.get("platform", ""),
        "niche": selected_kol.get("niche", ""),
        "follower_count": selected_kol.get("follower_count"),
        "engagement_rate": selected_kol.get("engagement_rate"),
        "workspace_id": str(creation.workspace_id),
    }


def _interval(mean: float, std: float, *, clamp_min: float | None = None) -> tuple[float, float, float]:
    p50 = round(mean, 4)
    delta = std * PERCENTILE_STD_FACTOR
    low = mean - delta
    high = mean + delta
    if clamp_min is not None:
        low = max(clamp_min, low)
        high = max(clamp_min, high)
    return p50, round(low, 4), round(high, 4)


def normalize_prediction_result(result: dict[str, Any]) -> dict[str, Any]:
    kpis = dict(result.get("kpis") or {})
    roi_p50, roi_p35, roi_p65 = _interval(float(kpis["roi"]), float(kpis.get("roi_std", 0.0)))
    ctr_p50, ctr_p35, ctr_p65 = _interval(
        float(kpis["ctr"]),
        float(kpis.get("ctr_std", 0.0)),
        clamp_min=0.0,
    )
    cvr_p50, cvr_p35, cvr_p65 = _interval(
        float(kpis["cvr"]),
        float(kpis.get("cvr_std", 0.0)),
        clamp_min=0.0,
    )

    prediction = {
        "roi_p50": roi_p50,
        "roi_p35": roi_p35,
        "roi_p65": roi_p65,
        "ctr_p50": ctr_p50,
        "ctr_p35": ctr_p35,
        "ctr_p65": ctr_p65,
        "cvr_p50": cvr_p50,
        "cvr_p35": cvr_p35,
        "cvr_p65": cvr_p65,
        "status": "done",
        "predicted_at": datetime.now(timezone.utc).isoformat(),
    }

    for key in ("roi_std", "ctr_std", "cvr_std", "impressions", "clicks", "conversions", "revenue", "cost"):
        if key in kpis:
            prediction[key] = kpis[key]
    if "per_platform" in result:
        prediction["per_platform"] = result["per_platform"]
    if "scenario_summary" in result:
        prediction["scenario_summary"] = result["scenario_summary"]
    for key in ("schema_outputs", "predicted_sentiment", "extras"):
        if key in result:
            prediction[key] = result[key]
    return prediction


def _canonical_json_hash(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _redact_prediction_snapshot_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _redact_prediction_snapshot_value(item)
            for key, item in value.items()
            if str(key).strip().lower() not in _SENSITIVE_SNAPSHOT_KEYS
        }
    if isinstance(value, list):
        return [_redact_prediction_snapshot_value(item) for item in value]
    return value


def _resolve_profile(value: Any) -> PredictionProfile:
    normalized = value.value if isinstance(value, PredictionProfile) else str(value or "").strip()
    if not normalized:
        return PREDICTION_PROFILE_DEFAULT
    if normalized not in APPROVED_PREDICTION_PROFILES:
        raise ValueError(f"CONTENT_PREDICTION_PROFILE_UNSUPPORTED: {normalized}")
    return PredictionProfile(normalized)


def _budget_bucket(value: float) -> int:
    if value < 10_000:
        return 0
    if value < 50_000:
        return 1
    if value < 200_000:
        return 2
    return 3


def _kol_tier(follower_count: Any) -> str:
    try:
        count = int(follower_count or 0)
    except (TypeError, ValueError):
        count = 0
    if count < 10_000:
        return "nano"
    if count < 100_000:
        return "micro"
    if count < 500_000:
        return "mid"
    if count < 1_000_000:
        return "macro"
    return "mega"


def _normalize_niche(value: Any) -> str:
    niche = str(value or "").strip().lower()
    aliases = {
        "tech": "electronics",
        "technology": "electronics",
        "3c": "electronics",
        "parent": "parenting",
        "pets": "pet",
    }
    niche = aliases.get(niche, niche)
    return niche if niche in LIGHTGBM_NICHES else "beauty"


def _platform_payloads(payload: dict[str, Any]) -> list[tuple[str, float, dict[str, Any]]]:
    allocation = _normalize_platform_alloc(payload.get("platform_alloc"))
    positive = {platform: weight for platform, weight in allocation.items() if weight > 0}
    total_weight = sum(positive.values())
    total_budget = float(payload.get("total_budget") or 0)
    if total_budget <= 0:
        raise ValueError("LightGBM prediction requires a positive total_budget")
    real_kol = dict(payload.get("real_kol") or {})
    niche = _normalize_niche(payload.get("kol_niche") or payload.get("category"))
    follower_count = real_kol.get("follower_count") or payload.get("kol_fan_count")
    engagement_rate = real_kol.get("engagement_rate") or payload.get("kol_engagement_rate") or 0.03
    rows: list[tuple[str, float, dict[str, Any]]] = []
    for platform, weight in sorted(positive.items()):
        budget = total_budget * weight / total_weight
        rows.append(
            (
                platform,
                budget,
                {
                    "platform_id": LIGHTGBM_PLATFORM_IDS[platform],
                    "niche": niche,
                    "budget": round(budget, 6),
                    "budget_bucket": _budget_bucket(budget),
                    "kol_tier": _kol_tier(follower_count),
                    "kol_fan_count": int(follower_count or 0),
                    "kol_engagement_rate": float(engagement_rate),
                },
            )
        )
    return rows


def _parse_lightgbm_response(body: dict[str, Any]) -> dict[str, dict[str, float]]:
    if str(body.get("model") or "") not in {"lightgbm", "lgbm", LIGHTGBM_MODEL_NAME}:
        raise ValueError("LightGBM response model is missing or unsupported")
    if str(body.get("model_version") or "") != LIGHTGBM_MODEL_VERSION:
        raise ValueError("LightGBM model version mismatch")
    upstream_feature_version = body.get("feature_version")
    if upstream_feature_version is not None and str(upstream_feature_version) != LIGHTGBM_FEATURE_VERSION:
        raise ValueError("LightGBM feature version mismatch")
    raw = body.get("kpi_quantiles")
    if not isinstance(raw, dict):
        raise ValueError("LightGBM response has no kpi_quantiles")
    parsed: dict[str, dict[str, float]] = {}
    for kpi in ("impressions", "clicks", "conversions", "revenue"):
        values = raw.get(kpi)
        if not isinstance(values, dict):
            raise ValueError(f"LightGBM response is missing {kpi} quantiles")
        parsed[kpi] = {}
        for quantile in ("0.35", "0.5", "0.65"):
            candidate = values.get(quantile)
            if candidate is None:
                candidate = values.get(str(float(quantile)))
            if candidate is None:
                raise ValueError(f"LightGBM response is missing {kpi} q={quantile}")
            parsed[kpi][quantile] = max(0.0, float(candidate))
    return parsed


def _prediction_from_platform_quantiles(
    platform_rows: list[tuple[str, float, dict[str, dict[str, float]]]],
    *,
    profile: PredictionProfile,
    mode: str,
    input_snapshot_hash: str,
    persona_factors: dict[str, float] | None = None,
) -> dict[str, Any]:
    quantiles = ("0.35", "0.5", "0.65")
    aggregate = {kpi: {q: 0.0 for q in quantiles} for kpi in ("impressions", "clicks", "conversions", "revenue")}
    per_platform: dict[str, dict[str, Any]] = {}
    total_cost = 0.0
    for platform, cost, values in platform_rows:
        factor = (persona_factors or {}).get(platform, 1.0)
        calibrated = {
            kpi: {
                q: value * factor if kpi != "impressions" else value
                for q, value in qmap.items()
            }
            for kpi, qmap in values.items()
        }
        for kpi, qmap in calibrated.items():
            for q, value in qmap.items():
                aggregate[kpi][q] += value
        total_cost += cost
        roi = {q: round((calibrated["revenue"][q] - cost) / cost, 4) for q in quantiles}
        per_platform[platform] = {
            "impressions": round(calibrated["impressions"]["0.5"], 4),
            "clicks": round(calibrated["clicks"]["0.5"], 4),
            "conversions": round(calibrated["conversions"]["0.5"], 4),
            "revenue": round(calibrated["revenue"]["0.5"], 4),
            "cost": round(cost, 4),
            "roi": roi["0.5"],
            "roi_p35": roi["0.35"],
            "roi_p50": roi["0.5"],
            "roi_p65": roi["0.65"],
            "persona_factor": factor if persona_factors is not None else None,
        }
    aggregate_roi = {q: round((aggregate["revenue"][q] - total_cost) / total_cost, 4) for q in quantiles}
    impressions = aggregate["impressions"]
    clicks = aggregate["clicks"]
    conversions = aggregate["conversions"]

    def ratio(numerator: dict[str, float], denominator: dict[str, float], q: str) -> float:
        return round(numerator[q] / denominator[q], 6) if denominator[q] > 0 else 0.0

    return {
        "profile": profile.value,
        "mode": mode,
        "status": "done",
        "model_version": LIGHTGBM_MODEL_VERSION,
        "feature_version": LIGHTGBM_FEATURE_VERSION,
        "input_snapshot_hash": input_snapshot_hash,
        "roi_p35": aggregate_roi["0.35"],
        "roi_p50": aggregate_roi["0.5"],
        "roi_p65": aggregate_roi["0.65"],
        "ctr_p35": ratio(clicks, impressions, "0.35"),
        "ctr_p50": ratio(clicks, impressions, "0.5"),
        "ctr_p65": ratio(clicks, impressions, "0.65"),
        "cvr_p35": ratio(conversions, clicks, "0.35"),
        "cvr_p50": ratio(conversions, clicks, "0.5"),
        "cvr_p65": ratio(conversions, clicks, "0.65"),
        "impressions": round(impressions["0.5"], 4),
        "clicks": round(clicks["0.5"], 4),
        "conversions": round(conversions["0.5"], 4),
        "revenue": round(aggregate["revenue"]["0.5"], 4),
        "cost": round(total_cost, 4),
        "per_platform": per_platform,
        "predicted_at": datetime.now(timezone.utc).isoformat(),
    }


def _persona_prompt_hash(card: str, platform: str, payload: dict[str, Any]) -> str:
    return _canonical_json_hash(
        {
            "persona_card": card,
            "platform": platform,
            "creative": payload.get("creative"),
            "kol": payload.get("real_kol"),
        }
    )


def _safe_nonnegative_int(value: Any) -> int | None:
    try:
        normalized = int(value)
    except (TypeError, ValueError):
        return None
    return normalized if normalized >= 0 else None


def _safe_nonnegative_float(value: Any) -> float | None:
    try:
        normalized = float(value)
    except (TypeError, ValueError):
        return None
    return round(normalized, 6) if normalized >= 0 else None


def _provider_provenance(provider: dict[str, Any], *, source: str) -> dict[str, Any]:
    value: dict[str, Any] = {
        "source": source,
        "provider": provider.get("source_provider", provider["provider"]),
        "model": provider["model"],
        "provider_source": provider.get("config_source", "global_scene_default"),
    }
    if provider.get("config_id"):
        value["provider_config_id"] = provider["config_id"]
    return value


def _append_safe_soul_telemetry(target: dict[str, Any], item: dict[str, Any]) -> None:
    latency_ms = _safe_nonnegative_int(item.get("_latency_ms"))
    tokens_in = _safe_nonnegative_int(item.get("_tokens_in"))
    tokens_out = _safe_nonnegative_int(item.get("_tokens_out"))
    batch_cost_cny = _safe_nonnegative_float(item.get("_batch_cost_cny"))
    batch_tokens = item.get("_batch_tokens")
    if latency_ms is not None:
        target["latency_ms"] = latency_ms
    if tokens_in is not None:
        target["tokens_in"] = tokens_in
    if tokens_out is not None:
        target["tokens_out"] = tokens_out
    if batch_cost_cny is not None:
        target["batch_cost_cny"] = batch_cost_cny
    if isinstance(batch_tokens, dict):
        safe_in = _safe_nonnegative_int(batch_tokens.get("in"))
        safe_out = _safe_nonnegative_int(batch_tokens.get("out"))
        if safe_in is not None or safe_out is not None:
            target["batch_tokens"] = {
                key: value
                for key, value in (("in", safe_in), ("out", safe_out))
                if value is not None
            }


def _persona_attempt_provenance(
    provider: dict[str, Any],
    *,
    source: str = "llm",
    request_latency_ms: int | None = None,
) -> list[dict[str, Any]]:
    """Redacted provider provenance for failures before a Soul card exists."""
    value = _provider_provenance(provider, source=source)
    value["attempt_only"] = True
    if request_latency_ms is not None:
        value["request_latency_ms"] = max(0, int(request_latency_ms))
    return [value]


def _persona_response_source(body: dict[str, Any] | None) -> str:
    souls = body.get("soul_quotes") if isinstance(body, dict) else None
    sources = {
        str(item.get("source") or "missing").strip().lower()
        for item in souls or []
        if isinstance(item, dict)
    }
    if len(sources) == 1:
        return next(iter(sources))
    if sources:
        return "mixed"
    return "missing"


def _parse_error_present(value: Any) -> bool:
    """Treat any explicit non-zero/non-empty parse error marker as failure."""
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "none", "null", "[]", "{}"}
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def _assert_no_persona_parse_errors(body: dict[str, Any], souls: list[Any]) -> None:
    for key in ("parse_errors", "parse_error_count"):
        if _parse_error_present(body.get(key)):
            raise ValueError("persona_parse_error")
    for item in souls:
        if not isinstance(item, dict):
            continue
        for key in ("parse_errors", "parse_error_count", "_parse_errors", "_parse_error_count"):
            if _parse_error_present(item.get(key)):
                raise ValueError("persona_parse_error")


def _redacted_failed_persona_provenance(
    body: dict[str, Any] | None,
    *,
    platform: str,
    payload: dict[str, Any],
    provider: dict[str, Any],
    request_latency_ms: int,
) -> list[dict[str, Any]]:
    souls = body.get("soul_quotes") if isinstance(body, dict) else None
    if not isinstance(souls, list) or not souls:
        return _persona_attempt_provenance(
            provider,
            source=_persona_response_source(body),
            request_latency_ms=request_latency_ms,
        )
    evidence: list[dict[str, Any]] = []
    for item in souls[:PERSONA_REQUIRED_SOULS]:
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "missing").strip().lower()
        row = _provider_provenance(provider, source=source)
        row["platform"] = platform
        row["attempt_only"] = True
        row["request_latency_ms"] = max(0, int(request_latency_ms))
        if item.get("persona_id") is not None:
            row["persona_id"] = str(item["persona_id"])
        card = str(item.get("persona_card") or "")
        if card:
            row["persona_card_hash"] = hashlib.sha256(card.encode("utf-8")).hexdigest()
            row["prompt_hash"] = _persona_prompt_hash(card, platform, payload)
        _append_safe_soul_telemetry(row, item)
        evidence.append(row)
    return evidence or _persona_attempt_provenance(
        provider,
        source=_persona_response_source(body),
        request_latency_ms=request_latency_ms,
    )


def _validate_persona_response(
    body: dict[str, Any],
    *,
    platform: str,
    payload: dict[str, Any],
    provider: dict[str, Any],
    request_latency_ms: int,
) -> tuple[float, list[dict[str, Any]]]:
    souls = body.get("soul_quotes")
    if not isinstance(souls, list) or len(souls) != PERSONA_REQUIRED_SOULS:
        raise ValueError("persona_evidence_incomplete")
    _assert_no_persona_parse_errors(body, souls)
    evidence: list[dict[str, Any]] = []
    for item in souls:
        if not isinstance(item, dict) or item.get("source") != "llm":
            raise ValueError("persona_source_unsupported")
        persona_id = item.get("persona_id")
        card = str(item.get("persona_card") or "")
        will_click = item.get("will_click")
        intent = item.get("purchase_intent_7d")
        reason = str(item.get("reason") or "")
        if persona_id is None or not card or not isinstance(will_click, bool):
            raise ValueError("persona_response_incomplete")
        try:
            intent_value = float(intent)
        except (TypeError, ValueError) as exc:
            raise ValueError("persona_response_incomplete") from exc
        if (
            not 0 <= intent_value <= 1
            or reason.strip().lower().startswith("(parse error")
            or item.get("_error")
        ):
            raise ValueError("persona_response_malformed")
        row = _provider_provenance(provider, source="llm")
        row.update(
            {
                "persona_id": str(persona_id),
                "platform": platform,
                "persona_card_hash": hashlib.sha256(card.encode("utf-8")).hexdigest(),
                "prompt_hash": _persona_prompt_hash(card, platform, payload),
                "will_click": will_click,
                "purchase_intent_7d": intent_value,
                "request_latency_ms": max(0, int(request_latency_ms)),
                "parse_error_count": 0,
            }
        )
        _append_safe_soul_telemetry(row, item)
        evidence.append(row)
    calibration = body.get("macro")
    calibration = calibration.get("llm_calibration") if isinstance(calibration, dict) else None
    raw_factor = calibration.get("global_factor") if isinstance(calibration, dict) else None
    try:
        factor = float(raw_factor)
    except (TypeError, ValueError) as exc:
        raise ValueError("persona_calibration_missing") from exc
    return min(PERSONA_FACTOR_MAX, max(PERSONA_FACTOR_MIN, factor)), evidence


async def predict_creation(
    creation: Creation,
    *,
    task_params: dict[str, Any] | None = None,
    offer: Any | None = None,
    workspace_is_test: bool = False,
    llm_config: Any | None = None,
    base_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    params = dict(task_params or {})
    try:
        profile = _resolve_profile(params.get("prediction_profile"))
    except ValueError as exc:
        raise PredictionRouteError(
            failure_source=PREDICTION_PROFILE_UNSUPPORTED_ERROR_CODE,
            profile=str(params.get("prediction_profile") or ""),
            mode="lightgbm",
            platform=_resolve_platform(params.get("platform")),
            input_snapshot={"task_params": params},
            message=str(exc),
        ) from exc
    mode = "lightgbm_persona" if profile is PredictionProfile.LIGHTGBM_PERSONA_ACCURACY else "lightgbm"
    payload = build_prediction_payload(params, creation, offer=offer, workspace_is_test=False)
    payload["use_llm"] = profile is PredictionProfile.LIGHTGBM_PERSONA_ACCURACY
    platform_inputs = _platform_payloads(payload)
    input_snapshot = {
        "profile": profile.value,
        "mode": mode,
        "creation_id": str(creation.id),
        "workspace_id": str(creation.workspace_id),
        "payload": payload,
        "lightgbm_features": {platform: features for platform, _budget, features in platform_inputs},
        "model_version": LIGHTGBM_MODEL_VERSION,
        "feature_version": LIGHTGBM_FEATURE_VERSION,
    }
    input_snapshot_hash = _canonical_json_hash(input_snapshot)
    primary_platform = platform_inputs[0][0]
    if profile is PredictionProfile.LIGHTGBM_PERSONA_ACCURACY and workspace_is_test:
        raise PredictionRouteError(
            failure_source="persona_test_workspace_forbidden",
            profile=profile.value,
            mode=mode,
            platform=primary_platform,
            input_snapshot=input_snapshot,
            message="Production Persona predictions are forbidden in test workspaces",
        )
    provider_override: dict[str, Any] | None = None
    if profile is PredictionProfile.LIGHTGBM_PERSONA_ACCURACY:
        try:
            provider_override = _build_llm_provider_override(llm_config)
        except ValueError as exc:
            raise PredictionRouteError(
                failure_source="persona_provider_invalid",
                profile=profile.value,
                mode=mode,
                platform=primary_platform,
                input_snapshot=input_snapshot,
                message=str(exc),
            ) from exc
        if provider_override is None:
            raise PredictionRouteError(
                failure_source="persona_provider_missing",
                profile=profile.value,
                mode=mode,
                platform=primary_platform,
                input_snapshot=input_snapshot,
                message="A real Persona provider is required",
            )

    resolved_base_url = base_url or settings.ORANSIM_BASE_URL
    platform_rows: list[tuple[str, float, dict[str, dict[str, float]]]] = []
    persona_factors: dict[str, float] = {}
    persona_provenance: list[dict[str, Any]] = []
    async with httpx.AsyncClient(base_url=resolved_base_url, timeout=timeout, transport=transport) as client:
        for platform, budget, features in platform_inputs:
            try:
                response = await client.post(
                    ORANSIM_LIGHTGBM_PATH,
                    params={"model": LIGHTGBM_MODEL_NAME},
                    json={"features": features, "n_samples": 1},
                )
                response.raise_for_status()
                quantiles = _parse_lightgbm_response(response.json())
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                source = "lightgbm_model_version_mismatch" if "version mismatch" in str(exc) else "lightgbm_upstream_failure"
                raise PredictionRouteError(
                    failure_source=source,
                    profile=profile.value,
                    mode=mode,
                    platform=platform,
                    input_snapshot=input_snapshot,
                    message=str(exc),
                ) from exc
            platform_rows.append((platform, budget, quantiles))

            if profile is PredictionProfile.LIGHTGBM_PERSONA_ACCURACY:
                persona_payload = dict(payload)
                persona_payload["total_budget"] = budget
                persona_payload["platform_alloc"] = {platform: 1.0}
                persona_payload["use_llm"] = True
                persona_payload["llm_calibrate"] = True
                persona_payload["n_souls"] = PERSONA_REQUIRED_SOULS
                persona_payload["lifecycle_days"] = 14
                for flag in (
                    "enable_crossplat",
                    "enable_discourse",
                    "enable_brand_memory",
                    "enable_recsys_rl",
                    "enable_groupchat",
                    "enable_kol_ilp",
                    "enable_search_elasticity",
                ):
                    persona_payload[flag] = False
                persona_payload["llm_provider"] = {
                    key: provider_override[key]
                    for key in ("provider", "api_key", "base_url", "model")
                }
                persona_started = time.perf_counter()
                persona_body: dict[str, Any] | None = None
                try:
                    response = await client.post(ORANSIM_PREDICT_PATH, json=persona_payload)
                    response.raise_for_status()
                    persona_body = response.json()
                    if not isinstance(persona_body, dict):
                        raise ValueError("persona_response_malformed")
                    request_latency_ms = int((time.perf_counter() - persona_started) * 1000)
                    factor, evidence = _validate_persona_response(
                        persona_body,
                        platform=platform,
                        payload=persona_payload,
                        provider=provider_override,
                        request_latency_ms=request_latency_ms,
                    )
                except (httpx.TimeoutException, httpx.ReadTimeout) as exc:
                    request_latency_ms = int((time.perf_counter() - persona_started) * 1000)
                    raise PredictionRouteError(
                        failure_source="persona_timeout",
                        profile=profile.value,
                        mode=mode,
                        platform=platform,
                        input_snapshot=input_snapshot,
                        message=str(exc),
                        persona_provenance=persona_provenance or _persona_attempt_provenance(
                            provider_override,
                            request_latency_ms=request_latency_ms,
                        ),
                        persona_source="llm",
                    ) from exc
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    request_latency_ms = int((time.perf_counter() - persona_started) * 1000)
                    source = str(exc) if str(exc).startswith("persona_") else "persona_upstream_failure"
                    response_source = _persona_response_source(persona_body)
                    raise PredictionRouteError(
                        failure_source=source,
                        profile=profile.value,
                        mode=mode,
                        platform=platform,
                        input_snapshot=input_snapshot,
                        message=str(exc),
                        persona_provenance=persona_provenance or _redacted_failed_persona_provenance(
                            persona_body,
                            platform=platform,
                            payload=persona_payload,
                            provider=provider_override,
                            request_latency_ms=request_latency_ms,
                        ),
                        persona_source=response_source if response_source != "missing" else "llm",
                    ) from exc
                persona_factors[platform] = factor
                persona_provenance.extend(evidence)

    prediction = _prediction_from_platform_quantiles(
        platform_rows,
        profile=profile,
        mode=mode,
        input_snapshot_hash=input_snapshot_hash,
        persona_factors=persona_factors if persona_factors else None,
    )
    prediction["persona_source"] = "llm" if persona_provenance else None
    prediction["persona_failure_reason"] = None
    if persona_factors:
        prediction["persona_calibration"] = {
            platform: {"bounded_factor": factor, "bounds": [PERSONA_FACTOR_MIN, PERSONA_FACTOR_MAX]}
            for platform, factor in persona_factors.items()
        }
    prediction[PREDICTION_INTERNAL_INPUT] = input_snapshot
    prediction[PREDICTION_INTERNAL_PERSONA] = persona_provenance or None
    return prediction


def _public_prediction(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if not key.startswith("__prediction_") and key != PREDICTION_INTERNAL_PERSONA}


async def persist_prediction_result(
    session: AsyncSession,
    *,
    creation: Creation,
    prediction: dict[str, Any] | None = None,
    error: PredictionRouteError | None = None,
) -> tuple[PredictionSnapshot, dict[str, Any]]:
    if (prediction is None) == (error is None):
        raise ValueError("Provide exactly one of prediction or error")
    if prediction is not None:
        input_snapshot = _redact_prediction_snapshot_value(
            dict(prediction.get(PREDICTION_INTERNAL_INPUT) or {})
        )
        raw_persona_provenance = prediction.get(PREDICTION_INTERNAL_PERSONA)
        persona_provenance = (
            _redact_prediction_snapshot_value(raw_persona_provenance)
            if isinstance(raw_persona_provenance, list)
            else None
        )
        public = _public_prediction(prediction)
        if persona_provenance:
            public["persona_provenance"] = persona_provenance
        result_platforms = list((public.get("per_platform") or {}).keys())
        platform = result_platforms[0] if len(result_platforms) == 1 else "multi"
        snapshot = PredictionSnapshot(
            workspace_id=creation.workspace_id,
            creation_id=creation.id,
            platform=platform,
            profile=str(public["profile"]),
            mode=str(public["mode"]),
            status="completed",
            model_version=str(public["model_version"]),
            feature_version=str(public["feature_version"]),
            input_snapshot=input_snapshot,
            input_snapshot_hash=str(public["input_snapshot_hash"]),
            prediction=public,
            persona_provenance=persona_provenance,
            persona_source=public.get("persona_source"),
        )
    else:
        assert error is not None
        redacted_input_snapshot = _redact_prediction_snapshot_value(error.input_snapshot)
        input_hash = _canonical_json_hash(redacted_input_snapshot)
        public = {
            "profile": error.profile,
            "mode": error.mode,
            "status": "failed",
            "model_version": LIGHTGBM_MODEL_VERSION,
            "feature_version": LIGHTGBM_FEATURE_VERSION,
            "input_snapshot_hash": input_hash,
            "persona_source": error.persona_source,
            "persona_failure_reason": error.failure_source if error.mode == "lightgbm_persona" else None,
            "failure_source": error.failure_source,
            "predicted_at": datetime.now(timezone.utc).isoformat(),
        }
        snapshot = PredictionSnapshot(
            workspace_id=creation.workspace_id,
            creation_id=creation.id,
            platform=error.platform,
            profile=error.profile,
            mode=error.mode,
            status="failed",
            model_version=LIGHTGBM_MODEL_VERSION,
            feature_version=LIGHTGBM_FEATURE_VERSION,
            input_snapshot=redacted_input_snapshot,
            input_snapshot_hash=input_hash,
            prediction=None,
            persona_provenance=(
                _redact_prediction_snapshot_value(error.persona_provenance)
                if isinstance(error.persona_provenance, list)
                else None
            ),
            persona_source=error.persona_source,
            persona_failure_reason=public["persona_failure_reason"],
            failure_source=error.failure_source,
        )
        if snapshot.persona_provenance:
            public["persona_provenance"] = snapshot.persona_provenance
    session.add(snapshot)
    await session.flush()
    public["prediction_snapshot_id"] = str(snapshot.id)
    if snapshot.status == "completed":
        snapshot.prediction = public
    return snapshot, public


async def freeze_publishing_prediction_snapshot(
    session: AsyncSession,
    *,
    job: PublishingJob,
    creation: Creation,
    platform: str | None,
    prediction_snapshot_id: Any | None = None,
) -> PublishingPredictionSnapshot | None:
    normalized_platform = _resolve_platform(platform)
    if prediction_snapshot_id is not None:
        try:
            prediction_snapshot_id = uuid.UUID(str(prediction_snapshot_id))
        except (TypeError, ValueError):
            return None
    existing = (
        await session.execute(
            select(PublishingPredictionSnapshot).where(
                PublishingPredictionSnapshot.publishing_job_id == job.id,
                PublishingPredictionSnapshot.platform == normalized_platform,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        if (
            prediction_snapshot_id is not None
            and existing.prediction_snapshot_id != prediction_snapshot_id
        ):
            raise ValueError("prediction_snapshot_binding_immutable")
        return existing
    snapshots = list((
        await session.execute(
            select(PredictionSnapshot)
            .where(
                PredictionSnapshot.creation_id == creation.id,
                PredictionSnapshot.status == "completed",
                PredictionSnapshot.profile.in_(APPROVED_PREDICTION_PROFILES),
                *(
                    (PredictionSnapshot.id == prediction_snapshot_id,)
                    if prediction_snapshot_id is not None
                    else ()
                ),
            )
            .order_by(PredictionSnapshot.created_at.desc(), PredictionSnapshot.id.desc())
        )
    ).scalars().all())
    snapshot = next(
        (
            item
            for item in snapshots
            if item.platform == normalized_platform
            or normalized_platform in dict((item.prediction or {}).get("per_platform") or {})
        ),
        None,
    )
    if snapshot is None:
        return None
    binding = PublishingPredictionSnapshot(
        publishing_job_id=job.id,
        platform=normalized_platform,
        prediction_snapshot_id=snapshot.id,
    )
    session.add(binding)
    await session.flush()
    return binding


async def resolve_publishing_prediction_snapshot(
    session: AsyncSession,
    *,
    job_id: Any,
    platform: str,
) -> PredictionSnapshot | None:
    normalized_platform = _resolve_platform(platform)
    return (
        await session.execute(
            select(PredictionSnapshot)
            .join(
                PublishingPredictionSnapshot,
                PublishingPredictionSnapshot.prediction_snapshot_id == PredictionSnapshot.id,
            )
            .where(
                PublishingPredictionSnapshot.publishing_job_id == job_id,
                PublishingPredictionSnapshot.platform == normalized_platform,
            )
        )
    ).scalar_one_or_none()


def evaluate_shadow_backtest_gate(samples: list[dict[str, Any]]) -> PredictionShadowGateResponse:
    eligible_dates: list[datetime] = []
    qualified = 0
    forbidden_sources = {"mock", "synthetic", "fallback", "mock-fallback"}
    for sample in samples:
        source = str(sample.get("source") or "").strip().lower()
        persona_source = str(sample.get("persona_source") or "").strip().lower()
        if source in forbidden_sources or persona_source in forbidden_sources:
            continue
        if sample.get("status") != "completed" or not sample.get("prediction_snapshot_id"):
            continue
        if sample.get("actual") is None:
            continue
        observed_at = sample.get("observed_at")
        if isinstance(observed_at, str):
            try:
                observed_at = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
            except ValueError:
                continue
        if not isinstance(observed_at, datetime):
            continue
        eligible_dates.append(observed_at)
        qualified += 1
    observation_days = 0
    previous_day = None
    current_streak = 0
    for observed_day in sorted({item.date() for item in eligible_dates}):
        if previous_day is not None and (observed_day - previous_day).days == 1:
            current_streak += 1
        else:
            current_streak = 1
        observation_days = max(observation_days, current_streak)
        previous_day = observed_day
    return PredictionShadowGateResponse(
        qualified_items=qualified,
        observation_days=observation_days,
        passed=qualified >= SHADOW_GATE_ITEMS or observation_days >= SHADOW_GATE_DAYS,
    )
