from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.report_service import ReportService
from app.models.creation import Creation
from app.models.workspace import Workspace
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.schemas.reports import PredictionVsActualReportResponse

_TZ_CN = timezone(timedelta(hours=8))
_HELP_TEXT = (
    "支持的命令：\n"
    "/预测摘要 [workspace]\n"
    "/脚本列表 [workspace]\n"
    "/报告 [workspace] [周]\n"
    "周参数支持 `2026-W20`、`2026-05-11`、`本周`、`上周`。"
)


@dataclass
class ParsedCommand:
    action: str
    workspace_ref: str | None = None
    week_ref: str | None = None


class BotService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def handle_command(self, text: str) -> dict[str, Any]:
        try:
            command = self._parse_command(text)
        except ValueError as exc:
            return self._error_card("命令无法识别", str(exc))

        try:
            workspace = await self._resolve_workspace(command.workspace_ref)
        except LookupError as exc:
            return self._error_card("商家不存在", str(exc))

        if command.action == "prediction_summary":
            return await self._prediction_summary_card(workspace)
        if command.action == "script_list":
            return await self._pending_script_list_card(workspace)
        if command.action == "report":
            try:
                start_date, end_date = _resolve_week_window(command.week_ref)
            except ValueError as exc:
                return self._error_card("周参数不合法", str(exc))
            return await self._report_card(workspace, start_date=start_date, end_date=end_date)
        return self._error_card("命令无法识别", _HELP_TEXT)

    def _parse_command(self, text: str) -> ParsedCommand:
        raw = str(text or "").strip()
        if not raw:
            raise ValueError(_HELP_TEXT)

        parts = raw.split()
        head = parts[0]
        if head == "/预测摘要":
            return ParsedCommand(action="prediction_summary", workspace_ref=_join_args(parts, 1, _HELP_TEXT))
        if head == "/脚本列表":
            return ParsedCommand(action="script_list", workspace_ref=_join_args(parts, 1, _HELP_TEXT))
        if head == "/报告":
            tail = parts[1:]
            if not tail:
                raise ValueError(_HELP_TEXT)
            week_ref = tail[-1] if _looks_like_week_ref(tail[-1]) else None
            workspace_tokens = tail[:-1] if week_ref else tail
            return ParsedCommand(
                action="report",
                workspace_ref=_join_args([head, *workspace_tokens], 1, _HELP_TEXT),
                week_ref=week_ref,
            )
        raise ValueError(_HELP_TEXT)

    async def _resolve_workspace(self, workspace_ref: str | None) -> Workspace:
        value = str(workspace_ref or "").strip()
        if not value:
            raise LookupError("命令里必须提供 workspace 名称或 UUID。")

        try:
            workspace_id = uuid.UUID(value)
        except ValueError:
            workspace_id = None

        if workspace_id is not None:
            workspace = await self.session.get(Workspace, workspace_id)
            if workspace is not None:
                return workspace

        exact = (
            await self.session.execute(
                select(Workspace).where(Workspace.name == value).limit(1)
            )
        ).scalar_one_or_none()
        if exact is not None:
            return exact

        fuzzy_matches = (
            await self.session.execute(
                select(Workspace)
                .where(Workspace.name.ilike(f"%{value}%"))
                .order_by(Workspace.created_at.asc())
                .limit(2)
            )
        ).scalars().all()
        if len(fuzzy_matches) == 1:
            return fuzzy_matches[0]
        if len(fuzzy_matches) > 1:
            names = "、".join(match.name for match in fuzzy_matches)
            raise LookupError(f"匹配到多个 workspace，请改用更精确名称或 UUID。候选：{names}")
        raise LookupError(f"未找到 workspace：{value}")

    async def _prediction_summary_card(self, workspace: Workspace) -> dict[str, Any]:
        since = datetime.now(timezone.utc) - timedelta(days=7)
        rows = (
            await self.session.execute(
                select(Creation)
                .where(
                    Creation.workspace_id == workspace.id,
                    Creation.created_at >= since,
                )
                .order_by(Creation.created_at.desc())
                .limit(50)
            )
        ).scalars().all()

        predicted_items: list[dict[str, Any]] = []
        for creation in rows:
            structured = dict(creation.structured_content or {})
            prediction = dict(structured.get("oransim_prediction") or {})
            roi_p50 = _to_float(prediction.get("roi_p50"))
            if roi_p50 is None:
                continue
            predicted_items.append(
                {
                    "title": creation.title,
                    "platform": str(structured.get("platform_id") or "").strip() or "unknown",
                    "roi_p50": roi_p50,
                    "predicted_at": str(prediction.get("predicted_at") or creation.updated_at.isoformat()),
                }
            )

        if not predicted_items:
            return self._empty_card(
                title="预测摘要",
                subtitle=workspace.name,
                body="近 7 天没有可用预测数据。",
                template="orange",
            )

        predicted_items.sort(key=lambda item: item["roi_p50"], reverse=True)
        roi_values = [item["roi_p50"] for item in predicted_items]
        avg_roi = sum(roi_values) / len(roi_values)
        summary = (
            f"**近 7 天预测数**：{len(predicted_items)}\n"
            f"**ROI P50 均值**：{avg_roi:.4f}\n"
            f"**ROI P50 最高**：{max(roi_values):.4f}\n"
            f"**ROI P50 最低**：{min(roi_values):.4f}"
        )
        top_lines = [
            f"{index}. {item['title']}｜{item['platform']}｜ROI P50 {item['roi_p50']:.4f}"
            for index, item in enumerate(predicted_items[:5], start=1)
        ]
        return self._card(
            title="预测摘要",
            subtitle=workspace.name,
            template="blue",
            markdown_blocks=[summary],
            panel_title="ROI Top 5",
            panel_lines=top_lines,
        )

    async def _pending_script_list_card(self, workspace: Workspace) -> dict[str, Any]:
        rows = (
            await self.session.execute(
                select(PublishingJob, Creation)
                .join(Creation, Creation.id == PublishingJob.creation_id)
                .where(
                    PublishingJob.workspace_id == workspace.id,
                    PublishingJob.approval_status == "pending",
                    PublishingJob.review_status.in_(["queued", "sending", "delivered"]),
                )
                .order_by(PublishingJob.created_at.asc())
                .limit(10)
            )
        ).all()

        if not rows:
            return self._empty_card(
                title="脚本列表",
                subtitle=workspace.name,
                body="当前没有待审核脚本。",
                template="green",
            )

        lines: list[str] = []
        for index, (job, creation) in enumerate(rows, start=1):
            prediction = dict((creation.structured_content or {}).get("oransim_prediction") or {})
            roi_p50 = _to_float(prediction.get("roi_p50"))
            roi_text = f"{roi_p50:.4f}" if roi_p50 is not None else "n/a"
            lines.append(
                f"{index}. {creation.title}\n"
                f"状态：review={job.review_status} / approval={job.approval_status}\n"
                f"ROI P50：{roi_text}\n"
                f"实例号：{job.feishu_approval_instance_code or '尚未生成'}"
            )

        summary = f"**待审核脚本数**：{len(rows)}\n**最早创建**：{rows[0][0].created_at.astimezone(_TZ_CN).strftime('%Y-%m-%d %H:%M')}"
        return self._card(
            title="脚本列表",
            subtitle=workspace.name,
            template="wathet",
            markdown_blocks=[summary],
            panel_title="待审核明细",
            panel_lines=lines,
        )

    async def _report_card(
        self,
        workspace: Workspace,
        *,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        report, source = await self._load_cached_or_live_report(
            workspace_id=workspace.id,
            start_date=start_date,
            end_date=end_date,
        )
        summary = report.summary
        if not report.items:
            return self._empty_card(
                title="周报摘要",
                subtitle=f"{workspace.name}｜{start_date} ~ {end_date}",
                body="当前周期没有带实际回传数据的发布记录。",
                template="orange",
            )

        worst_items = sorted(
            report.items,
            key=lambda item: abs(item.deviation_pct or 0.0),
            reverse=True,
        )[:5]
        detail_lines = [
            f"{index}. {item.script_title}\n"
            f"预测 ROI P50：{item.predicted_roi_p50:.4f}\n"
            f"直接归因 ROI：{(item.direct_attribution_roi or 0.0):.4f}\n"
            f"{item.engagement_rate_semantic_zh or item.engagement_metric_label_zh}："
            f"{item.engagement_rate if item.engagement_rate is not None else item.unavailable_reason or '暂不可用'}\n"
            f"偏差：{(item.deviation_pct or 0.0):.2f}%"
            for index, item in enumerate(worst_items, start=1)
        ]
        summary_md = (
            f"**周期**：{start_date} ~ {end_date}\n"
            f"**样本数**：{summary.total_scripts}\n"
            f"**实际花费**：{summary.total_actual_spend_cny:.2f}\n"
            f"**直接归因净收入**：{summary.total_direct_attributed_net_revenue_cny:.2f}\n"
            f"**平均偏差**：{(summary.avg_deviation_pct or 0.0):.2f}%\n"
            f"**高估 / 低估 / 匹配**：{summary.overestimated_count} / {summary.underestimated_count} / {summary.matched_count}\n"
            f"**数据来源**：{source}"
        )
        return self._card(
            title="周报摘要",
            subtitle=workspace.name,
            template="purple",
            markdown_blocks=[summary_md],
            panel_title="偏差最大的 5 条",
            panel_lines=detail_lines,
        )

    async def _load_cached_or_live_report(
        self,
        *,
        workspace_id: uuid.UUID,
        start_date: date,
        end_date: date,
    ):
        cached = await self._load_cached_weekly_report(
            workspace_id=workspace_id,
            start_date=start_date,
            end_date=end_date,
        )
        if cached is not None:
            return cached, "weekly.report cached"
        report = await ReportService(self.session).generate_weekly_report(
            workspace_id=workspace_id,
            start_date=start_date,
            end_date=end_date,
        )
        return report, "live"

    async def _load_cached_weekly_report(
        self,
        *,
        workspace_id: uuid.UUID,
        start_date: date,
        end_date: date,
    ):
        rows = (
            await self.session.execute(
                select(TaskRun)
                .where(
                    TaskRun.task_type == "weekly.report",
                    TaskRun.status == "completed",
                )
                .order_by(TaskRun.created_at.desc())
                .limit(20)
            )
        ).scalars().all()
        for task in rows:
            params = dict(task.params or {})
            if str(params.get("start_date") or "") != start_date.isoformat():
                continue
            if str(params.get("end_date") or "") != end_date.isoformat():
                continue
            for raw_report in params.get("reports") or []:
                if str(raw_report.get("workspace_id") or "") != str(workspace_id):
                    continue
                return PredictionVsActualReportResponse.model_validate(raw_report)
        return None

    @staticmethod
    def _card(
        *,
        title: str,
        subtitle: str,
        template: str,
        markdown_blocks: list[str],
        panel_title: str | None = None,
        panel_lines: list[str] | None = None,
    ) -> dict[str, Any]:
        elements = [{"tag": "markdown", "content": block} for block in markdown_blocks]
        if panel_title and panel_lines:
            elements.append(
                {
                    "tag": "collapsible_panel",
                    "expanded": False,
                    "header": {"title": {"tag": "plain_text", "content": panel_title}},
                    "elements": [
                        {"tag": "markdown", "content": "\n\n".join(panel_lines)}
                    ],
                }
            )
        return {
            "msg_type": "interactive",
            "card": {
                "schema": "2.0",
                "header": {
                    "title": {"tag": "plain_text", "content": title},
                    "subtitle": {"tag": "plain_text", "content": subtitle},
                    "template": template,
                },
                "body": {
                    "direction": "vertical",
                    "padding": "12px 12px 12px 12px",
                    "elements": elements,
                },
            },
        }

    def _empty_card(self, *, title: str, subtitle: str, body: str, template: str) -> dict[str, Any]:
        return self._card(
            title=title,
            subtitle=subtitle,
            template=template,
            markdown_blocks=[body],
        )

    def _error_card(self, title: str, body: str) -> dict[str, Any]:
        return self._card(
            title=title,
            subtitle="钱言AI Feishu Bot",
            template="red",
            markdown_blocks=[body],
        )


def _join_args(parts: list[str], index: int, help_text: str) -> str:
    if len(parts) <= index:
        raise ValueError(help_text)
    value = " ".join(part.strip() for part in parts[index:] if part.strip()).strip()
    if not value:
        raise ValueError(help_text)
    return value


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _resolve_week_window(week_ref: str | None) -> tuple[date, date]:
    today = datetime.now(_TZ_CN).date()
    ref = str(week_ref or "").strip()
    if not ref or ref == "上周":
        year, week, _weekday = (today - timedelta(days=7)).isocalendar()
        start = date.fromisocalendar(year, week, 1)
        return start, start + timedelta(days=6)
    if ref == "本周":
        year, week, _weekday = today.isocalendar()
        start = date.fromisocalendar(year, week, 1)
        return start, start + timedelta(days=6)
    if "-W" in ref:
        try:
            year_text, week_text = ref.split("-W", 1)
            start = date.fromisocalendar(int(year_text), int(week_text), 1)
        except Exception as exc:  # pragma: no cover - defensive parse branch
            raise ValueError("周参数必须是 `YYYY-Www` 或 `YYYY-MM-DD`。") from exc
        return start, start + timedelta(days=6)
    try:
        parsed = date.fromisoformat(ref)
    except ValueError as exc:
        raise ValueError("周参数必须是 `YYYY-Www`、`YYYY-MM-DD`、`本周` 或 `上周`。") from exc
    return parsed, parsed + timedelta(days=6)


def _looks_like_week_ref(value: str) -> bool:
    text = str(value or "").strip()
    if text in {"本周", "上周"}:
        return True
    return bool(re.fullmatch(r"\d{4}-W\d{1,2}|\d{4}-\d{2}-\d{2}", text))


def extract_event_text(payload: dict[str, Any]) -> str | None:
    if "text" in payload and str(payload.get("text") or "").strip():
        return str(payload["text"]).strip()
    event = payload.get("event")
    if not isinstance(event, dict):
        return None
    message = event.get("message")
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    if isinstance(content, str):
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            parsed = {"text": content}
    elif isinstance(content, dict):
        parsed = content
    else:
        return None
    text = str(parsed.get("text") or "").strip()
    return text or None
