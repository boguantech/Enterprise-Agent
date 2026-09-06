from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.prediction_service import build_prediction_payload
from app.exceptions import NotFoundError
from app.models.creation import Creation
from app.models.offer import Offer
from app.models.prediction_snapshot import PredictionSnapshot, PublishingPredictionSnapshot
from app.models.publishing_job import PublishingJob
from app.models.strategy_simulation import StrategyLearningWeight, StrategySimulationReview

LEARNING_THRESHOLD = 20
PLATFORM_LEARNING_THRESHOLD = 5
DEFAULT_PLATFORM_MULTIPLIER = 1.0
MAX_PLATFORM_MULTIPLIER = 1.5
MIN_PLATFORM_MULTIPLIER = 0.7
DEFAULT_LEARNING_RATE_GAMMA = 0.5


class StrategySimulationReviewService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_review(
        self,
        *,
        creation_id: uuid.UUID,
        refresh: bool = False,
    ) -> StrategySimulationReview:
        creation = await self.session.get(Creation, creation_id)
        if creation is None:
            raise NotFoundError("Creation", str(creation_id))

        if hasattr(self.session, "execute"):
            existing = await self.latest_review_for_creation(creation_id)
            if existing is not None and existing.status in {"pending", "running"}:
                return existing
            if existing is not None and existing.status == "completed" and not refresh:
                return existing

        offer = await self.session.get(Offer, creation.offer_id) if creation.offer_id else None
        platform = _resolve_creation_platform(creation)
        review = StrategySimulationReview(
            workspace_id=creation.workspace_id,
            offer_id=creation.offer_id,
            creation_id=creation.id,
            platform=platform,
            status="pending",
            oransim_request=_safe_payload_summary(creation, platform, offer),
        )
        self.session.add(review)
        await self.session.flush()
        task_params = {"strategy_simulation_review_id": str(review.id)}
        if platform:
            task_params["platform"] = platform
        task = await _enqueue_strategy_review_task(
            self.session,
            creation_id=creation.id,
            params=task_params,
        )
        if not (task.params or {}).get("strategy_simulation_review_id"):
            task.params = {
                **dict(task.params or {}),
                "strategy_simulation_review_id": str(review.id),
            }
        await self.session.flush()
        return review

    async def complete_review(
        self,
        *,
        review: StrategySimulationReview,
        creation: Creation,
        prediction: dict[str, Any],
    ) -> None:
        platform = review.platform or _resolve_creation_platform(creation)
        _store_oransim_prediction(creation, prediction)
        raw_score = _predicted_roi_from_prediction(prediction, platform)
        per_platform_roi = _extract_per_platform_roi(prediction)
        multiplier = DEFAULT_PLATFORM_MULTIPLIER
        weight = await StrategyLearningService(self.session).get_weight(
            workspace_id=creation.workspace_id,
            offer_id=creation.offer_id,
        )
        platform_sample_count = 0
        platform_learning_active = False
        if weight is not None and weight.learning_active and platform:
            platform_sample_count = int((weight.platform_sample_counts or {}).get(platform) or 0)
            platform_learning_active = platform_sample_count >= PLATFORM_LEARNING_THRESHOLD
            if platform_learning_active:
                multiplier = _to_float((weight.platform_multipliers or {}).get(platform)) or DEFAULT_PLATFORM_MULTIPLIER
        adjusted_score = round(raw_score * multiplier, 4) if raw_score is not None else None
        verdict, risk_level, reason, headline = _verdict_from_score(raw_score)
        review.status = "completed"
        review.verdict = verdict
        review.risk_level = risk_level
        review.verdict_reason = reason
        review.raw_score = raw_score
        review.adjusted_score = adjusted_score
        review.oransim_response = prediction
        review.per_platform_roi = per_platform_roi
        review.review_summary = {
            "headline": headline,
            "reason": reason,
            "raw_score": raw_score,
            "adjusted_score": adjusted_score,
            "platform_multiplier": multiplier,
            "learning_active": bool(weight.learning_active) if weight is not None else False,
            "platform_learning_active": platform_learning_active,
            "platform_sample_count": platform_sample_count,
        }
        review.error_message = None
        await self.session.flush()

    async def record_failure(
        self,
        *,
        review: StrategySimulationReview,
        error: Exception,
        terminal: bool,
    ) -> None:
        review.status = "failed" if terminal else "pending"
        review.error_message = str(error)[:4000]
        await self.session.flush()

    async def latest_review_for_creation(self, creation_id: uuid.UUID) -> StrategySimulationReview | None:
        return (
            await self.session.execute(
                select(StrategySimulationReview)
                .where(StrategySimulationReview.creation_id == creation_id)
                .order_by(StrategySimulationReview.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    async def get_review(self, review_id: uuid.UUID) -> StrategySimulationReview | None:
        return await self.session.get(StrategySimulationReview, review_id)

    async def list_reviews_for_creation(self, creation_id: uuid.UUID) -> list[StrategySimulationReview]:
        return list(
            (
                await self.session.execute(
                    select(StrategySimulationReview)
                    .where(StrategySimulationReview.creation_id == creation_id)
                    .order_by(StrategySimulationReview.created_at.desc())
                )
            ).scalars().all()
        )


class StrategyLearningService:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def compute_platform_calibration(
        *,
        workspace_id: uuid.UUID,
        offer_id: uuid.UUID,
        samples: list[dict[str, Any]],
        learning_rate_gamma: float | None,
    ) -> dict[str, Any]:
        gamma = learning_rate_gamma if learning_rate_gamma is not None else DEFAULT_LEARNING_RATE_GAMMA
        gamma = max(0.0, min(1.0, float(gamma)))
        latest_samples: dict[tuple[str, str, str], tuple[int, dict[str, Any]]] = {}
        for index, sample in enumerate(samples):
            platform = _normalize_platform(sample.get("platform")) or ""
            content_type = str(sample.get("content_type") or "unknown").strip().lower()
            job_key = str(sample.get("publishing_job_id") or sample.get("sample_id") or index)
            key = (job_key, platform, content_type)
            existing = latest_samples.get(key)
            sample_time = _parse_datetime(sample.get("last_metrics_at"))
            existing_time = _parse_datetime(existing[1].get("last_metrics_at")) if existing else None
            if existing is None or (
                sample_time is not None and (existing_time is None or sample_time > existing_time)
            ):
                candidate = dict(sample)
                candidate["_dedup_identity"] = job_key
                latest_samples[key] = (index, candidate)

        platform_sample_counts: dict[str, int] = defaultdict(int)
        platform_content_sample_counts: dict[str, int] = defaultdict(int)
        distinct_publishing_jobs: set[str] = set()
        predicted_totals: dict[str, float] = defaultdict(float)
        actual_totals: dict[str, float] = defaultdict(float)
        last_metrics_at: datetime | None = None

        for _, sample in sorted(latest_samples.values(), key=lambda item: item[0]):
            platform = _normalize_platform(sample.get("platform"))
            content_type = str(sample.get("content_type") or "unknown").strip().lower()
            predicted_roi = _to_float(sample.get("predicted_roi"))
            actual_roi = _to_float(sample.get("actual_roi"))
            if not platform or predicted_roi is None or actual_roi is None or predicted_roi <= 0:
                continue
            platform_sample_counts[platform] += 1
            platform_content_sample_counts[f"{platform}:{content_type}"] += 1
            distinct_publishing_jobs.add(str(sample.get("_dedup_identity") or ""))
            predicted_totals[platform] += predicted_roi
            actual_totals[platform] += actual_roi
            sample_time = _parse_datetime(sample.get("last_metrics_at"))
            if sample_time is not None and (last_metrics_at is None or sample_time > last_metrics_at):
                last_metrics_at = sample_time

        sample_count = len({job_id for job_id in distinct_publishing_jobs if job_id})
        learning_active = sample_count >= LEARNING_THRESHOLD
        platform_multipliers: dict[str, float] = {}
        platform_roi_deltas: dict[str, float] = {}
        for platform, count in platform_sample_counts.items():
            if count <= 0:
                continue
            avg_predicted = predicted_totals[platform] / count
            avg_actual = actual_totals[platform] / count
            delta = (avg_actual - avg_predicted) / avg_predicted if avg_predicted > 0 else 0.0
            platform_roi_deltas[platform] = round(delta, 4)
            platform_scope_is_ready = any(
                scope.startswith(f"{platform}:") and scope_count >= PLATFORM_LEARNING_THRESHOLD
                for scope, scope_count in platform_content_sample_counts.items()
            )
            if learning_active and platform_scope_is_ready:
                multiplier = 1.0 + gamma * delta
                multiplier = max(MIN_PLATFORM_MULTIPLIER, min(MAX_PLATFORM_MULTIPLIER, multiplier))
            else:
                multiplier = DEFAULT_PLATFORM_MULTIPLIER
            platform_multipliers[platform] = round(multiplier, 4)

        return {
            "workspace_id": workspace_id,
            "offer_id": offer_id,
            "sample_count": sample_count,
            "threshold": LEARNING_THRESHOLD,
            "learning_active": learning_active,
            "platform_multipliers": dict(platform_multipliers),
            "platform_roi_deltas": dict(platform_roi_deltas),
            "platform_sample_counts": dict(platform_sample_counts),
            "platform_content_sample_counts": dict(platform_content_sample_counts),
            "distinct_publishing_job_count": sample_count,
            "last_metrics_at": last_metrics_at,
            "computed_at": datetime.now(timezone.utc),
            "metadata_json": {
                "learning_rate_gamma": gamma,
                "min_platform_multiplier": MIN_PLATFORM_MULTIPLIER,
                "max_platform_multiplier": MAX_PLATFORM_MULTIPLIER,
                "platform_learning_threshold": PLATFORM_LEARNING_THRESHOLD,
                "dedup_key": "publishing_job_id/platform/content_type",
            },
        }

    async def refresh_for_job(self, job: PublishingJob) -> StrategyLearningWeight | None:
        creation = await self.session.get(Creation, job.creation_id)
        if creation is None or creation.offer_id is None:
            return None
        if job.approval_status != "confirmed":
            return None
        return await self.refresh_for_scope(
            workspace_id=job.workspace_id,
            offer_id=creation.offer_id,
        )

    async def refresh_for_scope(
        self,
        *,
        workspace_id: uuid.UUID,
        offer_id: uuid.UUID,
    ) -> StrategyLearningWeight:
        offer = await self.session.get(Offer, offer_id)
        rows = (
            await self.session.execute(
                select(PublishingJob, Creation, PredictionSnapshot)
                .join(Creation, Creation.id == PublishingJob.creation_id)
                .join(
                    PublishingPredictionSnapshot,
                    PublishingPredictionSnapshot.publishing_job_id == PublishingJob.id,
                )
                .join(
                    PredictionSnapshot,
                    PredictionSnapshot.id == PublishingPredictionSnapshot.prediction_snapshot_id,
                )
                .where(
                    PublishingJob.workspace_id == workspace_id,
                    PublishingJob.approval_status == "confirmed",
                    Creation.workspace_id == workspace_id,
                    Creation.offer_id == offer_id,
                )
            )
        ).all()

        samples: list[dict[str, Any]] = []
        for job, creation, prediction_snapshot in rows:
            refs = dict(job.remote_refs or {})
            metrics = refs.get("actual_metrics")
            if not isinstance(metrics, dict):
                continue
            platform = _resolve_job_platform(job, creation)
            if str(metrics.get("prediction_snapshot_id") or "") != str(prediction_snapshot.id):
                continue
            if not _metrics_are_mature(job, metrics):
                continue
            predicted_roi = _predicted_roi_from_prediction(
                dict(prediction_snapshot.prediction or {}),
                platform,
            )
            if not platform or predicted_roi is None:
                continue
            try:
                actual_roi = compute_actual_roi_from_metrics(metrics, conv_value_cny=None)
            except ValueError:
                continue
            samples.append(
                {
                    "publishing_job_id": str(job.id),
                    "platform": platform,
                    "content_type": str(metrics.get("content_type_key") or creation.content_type or "unknown"),
                    "predicted_roi": predicted_roi,
                    "actual_roi": actual_roi,
                    "last_metrics_at": metrics.get("published_at") or metrics.get("recorded_at"),
                }
            )

        result = self.compute_platform_calibration(
            workspace_id=workspace_id,
            offer_id=offer_id,
            samples=samples,
            learning_rate_gamma=getattr(offer, "learning_rate_gamma", None) if offer is not None else None,
        )
        weight = await self.get_weight(workspace_id=workspace_id, offer_id=offer_id)
        if weight is None:
            weight = StrategyLearningWeight(workspace_id=workspace_id, offer_id=offer_id)
            self.session.add(weight)

        weight.sample_count = result["sample_count"]
        weight.platform_multipliers = result["platform_multipliers"]
        weight.platform_roi_deltas = result["platform_roi_deltas"]
        weight.platform_sample_counts = result["platform_sample_counts"]
        weight.learning_active = result["learning_active"]
        weight.last_metrics_at = result["last_metrics_at"]
        weight.computed_at = result["computed_at"]
        weight.metadata_json = result["metadata_json"]
        await self.session.flush()
        return weight

    async def get_weight(
        self,
        *,
        workspace_id: uuid.UUID,
        offer_id: uuid.UUID | None,
    ) -> StrategyLearningWeight | None:
        if offer_id is None:
            return None
        return (
            await self.session.execute(
                select(StrategyLearningWeight).where(
                    StrategyLearningWeight.workspace_id == workspace_id,
                    StrategyLearningWeight.offer_id == offer_id,
                )
            )
        ).scalar_one_or_none()

    async def learning_status(
        self,
        *,
        workspace_id: uuid.UUID,
        offer_id: uuid.UUID,
        platform: str | None = None,
    ) -> dict[str, Any]:
        normalized_platform = _normalize_platform(platform) if platform else None
        weight = await self.get_weight(workspace_id=workspace_id, offer_id=offer_id)
        if weight is None:
            return {
                "workspace_id": workspace_id,
                "offer_id": offer_id,
                "platform": normalized_platform,
                "sample_count": 0,
                "threshold": LEARNING_THRESHOLD,
                "learning_active": False,
                "platform_multipliers": {},
                "platform_roi_deltas": {},
                "platform_sample_counts": {},
                "platform_sample_count": 0,
                "platform_learning_active": False,
                "platform_multiplier": DEFAULT_PLATFORM_MULTIPLIER,
                "last_metrics_at": None,
                "computed_at": None,
            }
        platform_sample_count = int((weight.platform_sample_counts or {}).get(normalized_platform) or 0) if normalized_platform else 0
        platform_multiplier = (
            _to_float((weight.platform_multipliers or {}).get(normalized_platform))
            if normalized_platform and platform_sample_count >= PLATFORM_LEARNING_THRESHOLD
            else None
        )
        return {
            "workspace_id": weight.workspace_id,
            "offer_id": weight.offer_id,
            "platform": normalized_platform,
            "sample_count": weight.sample_count,
            "threshold": LEARNING_THRESHOLD,
            "learning_active": weight.learning_active,
            "platform_multipliers": weight.platform_multipliers or {},
            "platform_roi_deltas": weight.platform_roi_deltas or {},
            "platform_sample_counts": weight.platform_sample_counts or {},
            "platform_sample_count": platform_sample_count,
            "platform_learning_active": bool(
                weight.learning_active and platform_sample_count >= PLATFORM_LEARNING_THRESHOLD
            ),
            "platform_multiplier": platform_multiplier or DEFAULT_PLATFORM_MULTIPLIER,
            "last_metrics_at": weight.last_metrics_at,
            "computed_at": weight.computed_at,
        }

    async def ranked_creations(
        self,
        *,
        workspace_id: uuid.UUID,
        offer_id: uuid.UUID,
        platform: str,
    ) -> list[dict[str, Any]]:
        platform = _normalize_platform(platform) or ""
        weight = await self.get_weight(workspace_id=workspace_id, offer_id=offer_id)
        is_active = bool(weight.learning_active) if weight is not None else False
        multiplier = DEFAULT_PLATFORM_MULTIPLIER
        platform_sample_count = 0
        platform_learning_active = False
        if is_active and weight is not None and platform:
            platform_sample_count = int((weight.platform_sample_counts or {}).get(platform) or 0)
            platform_learning_active = platform_sample_count >= PLATFORM_LEARNING_THRESHOLD
            if platform_learning_active:
                multiplier = _to_float((weight.platform_multipliers or {}).get(platform)) or DEFAULT_PLATFORM_MULTIPLIER
        rows = (
            await self.session.execute(
                select(Creation)
                .where(
                    Creation.workspace_id == workspace_id,
                    Creation.offer_id == offer_id,
                )
                .order_by(Creation.created_at.desc())
            )
        ).scalars().all()

        ranked: list[dict[str, Any]] = []
        for creation in rows:
            creation_platform = _resolve_creation_platform(creation)
            if platform and creation_platform and _normalize_platform(creation_platform) != platform:
                continue
            snapshot = await _selected_prediction_snapshot(
                self.session,
                creation_id=creation.id,
                platform=platform or creation_platform,
            )
            raw_score = _predicted_roi_from_prediction(
                dict(snapshot.prediction or {}) if snapshot is not None else {},
                platform,
            )
            adjusted_score = round(raw_score * multiplier, 4) if raw_score is not None else None
            if platform_learning_active:
                reason = f"ROI 学习校准 {multiplier} 已生效，平台有效样本 {platform_sample_count} 条"
            elif is_active:
                reason = "该平台缺少有效样本, 使用 Oransim 原始 ROI"
            else:
                reason = "样本不足 20 条, 使用 Oransim 原始 ROI"
            ranked.append(
                {
                    "creation_id": creation.id,
                    "workspace_id": creation.workspace_id,
                    "offer_id": creation.offer_id,
                    "title": creation.title,
                    "platform": platform,
                    "raw_score": raw_score,
                    "adjusted_score": adjusted_score,
                    "platform_multiplier": multiplier,
                    "platform_sample_count": platform_sample_count,
                    "platform_learning_active": platform_learning_active,
                    "rank_reason": reason,
                }
            )
        ranked.sort(key=lambda item: item["adjusted_score"] if item["adjusted_score"] is not None else -1, reverse=True)
        return ranked


def compute_actual_roi_from_metrics(metrics: dict[str, Any], *, conv_value_cny: float | None) -> float:
    """Compute learning ROI from direct attribution only.

    ``conv_value_cny`` remains in the signature for call-site compatibility but
    conversion estimates are deliberately excluded from learning.
    """

    del conv_value_cny
    if str(metrics.get("revenue_attribution") or "") != "direct_attribution":
        raise ValueError(
            "Direct-attributed net revenue requires a direct_attribution label"
        )
    if not metrics.get("currency") or not metrics.get("timezone"):
        raise ValueError("Complete currency metadata is required for learning ROI")
    exchange_rate = _to_float(metrics.get("exchange_rate_to_cny"))
    if exchange_rate is None or exchange_rate <= 0:
        raise ValueError("A positive exchange rate is required for learning ROI")
    cost = _to_float(metrics.get("actual_spend_cny"))
    if cost is None or cost <= 0:
        raise ValueError("A positive cost is required to compute actual ROI")
    revenue = _to_float(metrics.get("direct_attributed_net_revenue_cny"))
    if revenue is None:
        raise ValueError("Direct-attributed net revenue is required for learning ROI")
    return round((revenue - cost) / cost, 4)


def _safe_payload_summary(creation: Creation, platform: str | None, offer: Offer | None = None) -> dict[str, Any]:
    try:
        return build_prediction_payload({"platform": platform} if platform else None, creation, offer=offer)
    except Exception:
        return {
            "creation_id": str(creation.id),
            "platform": platform,
            "caption": creation.content[:200],
        }


async def _enqueue_strategy_review_task(
    session: AsyncSession,
    *,
    creation_id: uuid.UUID,
    params: dict[str, Any],
):
    from app.application.task_service import enqueue_task

    return await enqueue_task(
        session,
        task_type="predict.oransim",
        entity_type="creation",
        entity_id=creation_id,
        params=params,
        unique_key=f"predict.oransim:{creation_id}",
        max_attempts=2,
    )


def _store_oransim_prediction(creation: Creation, prediction: dict[str, Any]) -> None:
    structured = dict(getattr(creation, "structured_content", None) or {})
    structured["oransim_prediction"] = prediction
    creation.structured_content = structured


def _predicted_roi_for_platform(creation: Creation, platform: str | None) -> float | None:
    structured = dict(getattr(creation, "structured_content", None) or {})
    prediction = structured.get("oransim_prediction") or {}
    if not isinstance(prediction, dict):
        return None
    return _predicted_roi_from_prediction(prediction, platform)


def _predicted_roi_from_prediction(prediction: dict[str, Any], platform: str | None) -> float | None:
    normalized_platform = _normalize_platform(platform)
    per_platform = prediction.get("per_platform") or {}
    if normalized_platform and isinstance(per_platform, dict):
        for key, value in per_platform.items():
            if _normalize_platform(key) == normalized_platform and isinstance(value, dict):
                roi = _to_float(value.get("roi"))
                if roi is not None:
                    return roi
    return _to_float(prediction.get("roi_p50"))


async def _selected_prediction_snapshot(
    session: AsyncSession,
    *,
    creation_id: uuid.UUID,
    platform: str | None,
) -> PredictionSnapshot | None:
    normalized_platform = _normalize_platform(platform)
    rows = list(
        (
            await session.execute(
                select(PredictionSnapshot, PublishingPredictionSnapshot)
                .join(
                    PublishingPredictionSnapshot,
                    PublishingPredictionSnapshot.prediction_snapshot_id == PredictionSnapshot.id,
                )
                .join(
                    PublishingJob,
                    PublishingJob.id == PublishingPredictionSnapshot.publishing_job_id,
                )
                .where(
                    PublishingJob.creation_id == creation_id,
                    PublishingJob.approval_status == "confirmed",
                    PredictionSnapshot.status == "completed",
                )
                .order_by(
                    PublishingJob.created_at.desc(),
                    PublishingPredictionSnapshot.created_at.desc(),
                )
            )
        ).all()
    )
    return next(
        (
            snapshot
            for snapshot, binding in rows
            if not normalized_platform
            or _normalize_platform(binding.platform) == normalized_platform
        ),
        None,
    )


def _metrics_are_mature(job: PublishingJob, metrics: dict[str, Any]) -> bool:
    try:
        if int(metrics["attribution_window_days"]) != 14:
            return False
    except (KeyError, TypeError, ValueError):
        return False
    source = str(metrics.get("source") or "").strip().lower()
    if not source or source in {"mock", "synthetic", "fallback"}:
        return False
    refs = dict(job.remote_refs or {})
    external = refs.get("external_execution")
    external = external if isinstance(external, dict) else {}
    user_confirmation = external.get("user_confirmation")
    user_confirmation = user_confirmation if isinstance(user_confirmation, dict) else {}
    sent_at = _parse_datetime(
        user_confirmation.get("confirmed_at")
        or external.get("platform_timestamp")
        or external.get("executed_at")
        or external.get("confirmed_at")
        or job.sent_at
    )
    manual_snapshot = metrics.get("manual_snapshot")
    manual_snapshot = manual_snapshot if isinstance(manual_snapshot, dict) else {}
    if not manual_snapshot.get("snapshot_id"):
        return False
    observed_at = _parse_datetime(manual_snapshot.get("snapshot_at"))
    if sent_at is None or observed_at is None:
        return False
    matures_at = _parse_datetime(metrics.get("matures_at"))
    if matures_at is None:
        return False
    return observed_at >= matures_at


def _extract_per_platform_roi(prediction: dict[str, Any]) -> dict[str, float]:
    per_platform = prediction.get("per_platform") or {}
    result: dict[str, float] = {}
    if not isinstance(per_platform, dict):
        return result
    for key, value in per_platform.items():
        if not isinstance(value, dict):
            continue
        platform = _normalize_platform(key)
        roi = _to_float(value.get("roi"))
        if platform and roi is not None:
            result[platform] = roi
    return result


def _verdict_from_score(raw_score: float | None) -> tuple[str, str, str, str]:
    if raw_score is None:
        return ("needs_adjustment", "medium", "缺少可用仿真分, 建议人工复核", "建议调整")
    if raw_score >= 1.5:
        return ("recommended", "low", "仿真 ROI 达到发布建议线, 可进入发布确认", "建议通过")
    if raw_score >= 0.8:
        return ("needs_adjustment", "medium", "仿真 ROI 处于观察区间, 建议优化内容或投放组合", "建议调整")
    return ("not_recommended", "high", "仿真 ROI 低于保守发布线, 建议暂缓发布", "不建议发布")


def _resolve_creation_platform(creation: Creation) -> str | None:
    structured = dict(getattr(creation, "structured_content", None) or {})
    for key in ("platform_id", "platform"):
        value = str(structured.get(key) or "").strip()
        if value:
            return _normalize_platform(value)
    return None


def _resolve_job_platform(job: PublishingJob, creation: Creation) -> str | None:
    if job.source_platform_id:
        return _normalize_platform(job.source_platform_id)
    snapshot = dict(job.payload_snapshot or {})
    if snapshot.get("source_platform_id"):
        return _normalize_platform(snapshot["source_platform_id"])
    if snapshot.get("platform_id"):
        return _normalize_platform(snapshot["platform_id"])
    return _resolve_creation_platform(creation)


def _normalize_platform(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    if not text:
        return None
    return {"xiaohongshu": "xhs", "rednote": "xhs", "小红书": "xhs"}.get(text, text)


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed
