"""Product boundary for superseded browser-backed platform automation."""

from app.exceptions import AppError


def raise_platform_automation_disabled() -> None:
    raise AppError(
        code="PLATFORM_AUTOMATION_DISABLED",
        message="公开核验与平台指标自动同步已退出产品能力，请使用用户确认和手工累计指标。",
        status_code=410,
    )
