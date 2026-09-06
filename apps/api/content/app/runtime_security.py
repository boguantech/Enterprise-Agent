from __future__ import annotations

from app.config import settings


DEFAULT_SECRET_KEYS = {
    "change-me-in-production-use-a-long-random-string",
    "change-me-in-production",
}


def validate_runtime_security() -> None:
    env = (settings.ENVIRONMENT or "").strip().lower()
    production_like = env in {"prod", "production", "staging"}
    if production_like and settings.DISABLE_AUTH:
        raise RuntimeError("DISABLE_AUTH=true is not allowed when ENVIRONMENT is production/staging")
    if production_like and settings.SECRET_KEY in DEFAULT_SECRET_KEYS:
        raise RuntimeError("SECRET_KEY must be set to a strong random value before production startup")
    if production_like and not (settings.APP_URL or "").strip():
        raise RuntimeError("APP_URL must be set before production startup")
    if production_like and settings.CONTENT_EXECUTOR_FAKE:
        raise RuntimeError("CONTENT_EXECUTOR_FAKE=true is forbidden in production/staging")
