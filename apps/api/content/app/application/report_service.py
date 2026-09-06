from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.prediction_service import _resolve_platform as _resolve_prediction_platform
from app.models.creation import Creation
from app.models.offer import Offer
from app.models.prediction_snapshot import PredictionSnapshot, PublishingPredictionSnapshot
from app.models.publishing_job import PublishingJob
from app.schemas.reports import (
    PredictionVsActualItem,
    PredictionVsActualReportResponse,
    PredictionVsActualSummary,
)


class ReportService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def generate_weekly_report(
        self,
        workspace_id: uuid.UUID,
        start_date: date,
        end_date: date,
        platform: str | None = None,
    ) -> PredictionVsActualReportResponse:
        result = await self.session.execute(
            select(
                PublishingJob,
                Creation,
                Offer,
                PublishingPredictionSnapshot,
                PredictionSnapshot,
            )
            .join(Creation, Creation.id == PublishingJob.creation_id)
            .outerjoin(Offer, Offer.id == Creation.offer_id)
            .outerjoin(
                PublishingPredictionSnapshot,
                PublishingPredictionSnapshot.publishing_job_id == PublishingJob.id,
            )
            .outerjoin(
                PredictionSnapshot,
                PredictionSnapshot.id == PublishingPredictionSnapshot.prediction_snapshot_id,
            )
            .where(PublishingJob.workspace_id == workspace_id)
            .order_by(PublishingJob.created_at.desc())
        )

        items: list[PredictionVsActualItem] = []
        for job, creation, offer, binding, prediction_snapshot in result.all():
            item = self._build_item(
                job,
                creation,
                offer,
                start_date,
                end_date,
                platform=platform,
                binding=binding,
                prediction_snapshot=prediction_snapshot,
            )
            if item is not None:
                items.append(item)

        items.sort(key=lambda item: item.published_at, reverse=True)
        summary = self._build_summary(items)
        return PredictionVsActualReportResponse(
            workspace_id=workspace_id,
            start_date=start_date,
            end_date=end_date,
            platform=platform,
            generated_at=datetime.now(timezone.utc),
            items=items,
            summary=summary,
        )

    def _build_item(
        self,
        job: PublishingJob,
        creation: Creation,
        offer: Offer | None,
        start_date: date,
        end_date: date,
        *,
        platform: str | None,
        binding: PublishingPredictionSnapshot | None = None,
        prediction_snapshot: PredictionSnapshot | None = None,
    ) -> PredictionVsActualItem | None:
        refs = dict(job.remote_refs or {})
        actual_metrics = refs.get("actual_metrics")
        if not isinstance(actual_metrics, dict):
            return None

        published_at = _parse_datetime(actual_metrics.get("published_at"))
        if published_at is None:
            return None
        if not _is_in_date_range(published_at, start_date, end_date):
            return None

        resolved_platform = str(actual_metrics.get("platform_key") or "").strip() or _resolve_platform(job, creation)
        if platform and (resolved_platform or "").strip().lower() != platform.strip().lower():
            return None

        metrics_snapshot_id = str(actual_metrics.get("prediction_snapshot_id") or "")
        selected_snapshot_id = str(prediction_snapshot.id) if prediction_snapshot is not None else ""
        binding_platform = str(binding.platform or "") if binding is not None else ""
        binding_matches_platform = not binding_platform
        if binding_platform:
            try:
                binding_matches_platform = bool(resolved_platform) and (
                    _resolve_prediction_platform(binding_platform)
                    == _resolve_prediction_platform(resolved_platform)
                )
            except ValueError:
                binding_matches_platform = binding_platform.lower() == (resolved_platform or "").lower()
            if not binding_matches_platform:
                return None
        prediction = (
            dict(prediction_snapshot.prediction or {})
            if prediction_snapshot is not None
            and metrics_snapshot_id == selected_snapshot_id
            and binding_matches_platform
            else {}
        )
        predicted_roi_p50 = _to_float(prediction.get("roi_p50"))
        predicted_roi_p35 = _to_float(prediction.get("roi_p35"))
        predicted_roi_p65 = _to_float(prediction.get("roi_p65"))
        actual_spend_cny = _to_float(actual_metrics.get("actual_spend_cny"))
        stored_revenue_attribution = str(
            actual_metrics.get("revenue_attribution") or "unavailable"
        )
        direct_revenue_cny = (
            _to_float(actual_metrics.get("direct_attributed_net_revenue_cny"))
            if stored_revenue_attribution == "direct_attribution"
            else None
        )
        conversion_estimate_revenue_cny = _resolve_conversion_estimate(
            actual_metrics,
            conv_value_cny=getattr(offer, "conv_value_cny", None) if offer is not None else None,
        )
        direct_attribution_roi = _roi(actual_spend_cny, direct_revenue_cny)
        conversion_estimate_roi = _roi(actual_spend_cny, conversion_estimate_revenue_cny)
        conversions = _to_int(actual_metrics.get("conversions"))
        deviation_ratio = (
            round((direct_attribution_roi - predicted_roi_p50) / predicted_roi_p50, 6)
            if direct_attribution_roi is not None and predicted_roi_p50 not in {None, 0}
            else None
        )
        deviation_pct = round(deviation_ratio * 100.0, 4) if deviation_ratio is not None else None
        content_performance = actual_metrics.get("content_performance")
        safe_performance = content_performance if isinstance(content_performance, dict) else {}
        engagement_context = safe_performance.get("engagement_rate_context")
        if not isinstance(engagement_context, dict):
            engagement_context = {}
        revenue_attribution = (
            "direct_attribution"
            if direct_revenue_cny is not None
            else "conversion_estimate"
            if conversion_estimate_revenue_cny is not None
            else "unavailable"
        )

        rate_key = str(engagement_context.get("rate_key") or "")
        engagement_value = _to_float(safe_performance.get("content_engagement_rate"))
        unavailable_reason = str(
            engagement_context.get("unavailable_reason")
            or ("catalog_rate_rule_unavailable" if engagement_value is None else "")
        )
        unavailable_reason_zh = (
            {
                "catalog_rate_rule_unavailable": "平台目录尚无适用的互动率规则",
                "numerator_fields_missing": "平台回传缺少互动动作字段",
                "denominator_field_missing": "平台回传缺少互动率分母字段",
                "denominator_not_positive": "互动率分母必须大于零",
                "raw_rate_fields_invalid": "平台回传的互动率字段不是有效非负数值",
            }.get(unavailable_reason, "平台目录尚无适用规则或回传字段不足")
            if unavailable_reason
            else None
        )

        return PredictionVsActualItem(
            publishing_job_id=job.id,
            creation_id=creation.id,
            script_title=creation.title,
            platform=resolved_platform,
            prediction_snapshot_id=(prediction_snapshot.id if prediction else None),
            predicted_roi_p50=predicted_roi_p50,
            predicted_roi_p35=predicted_roi_p35,
            predicted_roi_p65=predicted_roi_p65,
            predicted_roi_range=_format_roi_range(predicted_roi_p35, predicted_roi_p65),
            direct_attribution_roi=direct_attribution_roi,
            direct_attributed_net_revenue_cny=direct_revenue_cny,
            actual_spend_cny=actual_spend_cny,
            conversion_estimate_revenue_cny=conversion_estimate_revenue_cny,
            conversion_estimate_roi=conversion_estimate_roi,
            revenue_attribution=revenue_attribution,
            actual_conversions=conversions,
            engagement_rate=engagement_value,
            engagement_metric_label_zh=(
                "内容打开率" if rate_key == "substack_native_open_rate" else "内容互动率"
            ),
            engagement_rate_semantic_zh=(
                str(engagement_context.get("semantic_label_zh"))
                if engagement_context.get("semantic_label_zh")
                else None
            ),
            unavailable_reason=unavailable_reason_zh,
            roi_eligible=direct_attribution_roi is not None,
            deviation_ratio=deviation_ratio,
            deviation_pct=deviation_pct,
            deviation_direction=(
                _deviation_direction(deviation_ratio)
                if deviation_ratio is not None
                else "not_applicable"
            ),
            published_at=published_at,
            status="published",
        )

    @staticmethod
    def _build_summary(items: list[PredictionVsActualItem]) -> PredictionVsActualSummary:
        deviations = [item.deviation_pct for item in items if item.deviation_pct is not None]
        actual_rois = [
            item.direct_attribution_roi
            for item in items
            if item.direct_attribution_roi is not None
        ]
        predicted_rois = [item.predicted_roi_p50 for item in items if item.predicted_roi_p50 is not None]
        return PredictionVsActualSummary(
            total_scripts=len(items),
            total_direct_attributed_net_revenue_cny=round(
                sum(item.direct_attributed_net_revenue_cny or 0 for item in items), 4
            ),
            total_actual_spend_cny=round(sum(item.actual_spend_cny or 0 for item in items), 4),
            total_conversion_estimate_revenue_cny=round(
                sum(item.conversion_estimate_revenue_cny or 0 for item in items), 4
            ),
            total_conversions=sum(item.actual_conversions or 0 for item in items),
            avg_direct_attribution_roi=(sum(actual_rois) / len(actual_rois)) if actual_rois else None,
            avg_predicted_roi=(sum(predicted_rois) / len(predicted_rois)) if predicted_rois else None,
            avg_deviation_pct=(sum(deviations) / len(deviations)) if deviations else None,
            overestimated_count=sum(1 for item in items if item.deviation_direction == "overestimated"),
            underestimated_count=sum(1 for item in items if item.deviation_direction == "underestimated"),
            matched_count=sum(1 for item in items if item.deviation_direction == "matched"),
        )


def _parse_datetime(value) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _is_in_date_range(value: datetime, start_date: date, end_date: date) -> bool:
    start_dt = datetime.combine(start_date, time.min, tzinfo=value.tzinfo)
    end_dt = datetime.combine(end_date, time.max, tzinfo=value.tzinfo)
    return start_dt <= value <= end_dt


def _resolve_platform(job: PublishingJob, creation: Creation) -> str | None:
    if job.source_platform_id:
        return job.source_platform_id
    structured = dict(creation.structured_content or {})
    for key in ("platform_id", "platform"):
        value = str(structured.get(key) or "").strip()
        if value:
            return value
    return None


def _to_float(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _resolve_conversion_estimate(
    metrics: dict,
    *,
    conv_value_cny: float | None,
) -> float | None:
    conversions = _to_float(metrics.get("conversions"))
    if conversions is None or conv_value_cny is None:
        return None
    return round(conversions * float(conv_value_cny), 4)


def _roi(spend_cny: float | None, revenue_cny: float | None) -> float | None:
    if spend_cny is None or revenue_cny is None or spend_cny <= 0:
        return None
    return round((revenue_cny - spend_cny) / spend_cny, 6)


def _format_roi_range(low: float | None, high: float | None) -> str | None:
    if low is None and high is None:
        return None
    return f"{low} ~ {high}"


def _deviation_direction(deviation_ratio: float) -> str:
    if deviation_ratio > 0:
        return "underestimated"
    if deviation_ratio < 0:
        return "overestimated"
    return "matched"
