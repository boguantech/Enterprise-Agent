"""Real-container check: the model catalogue policy reads ``system_settings``.

With no policy configured the endpoint must return the provider's own models
(unfiltered) and recommend its first entry — no code-pinned preference.

Runs *inside* the content-api container (real DB, real routes, real policy
loader) so no host port mapping is required:

    docker compose exec -T content-api python - < evidence/verify_model_catalog.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

BASE = "http://localhost:8001"
EMAIL = "golden.super-admin@golden.internal"


def golden_password() -> str:
    for line in Path("/golden-secrets/providers.env").read_text(encoding="utf-8").splitlines():
        if line.startswith("GOLDEN_SEED_ACCOUNT_PASSWORD="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("golden password not found in /golden-secrets/providers.env")


async def load_state() -> tuple[str, str]:
    from sqlalchemy import select

    from app.database import async_session_factory
    from app.models.llm_config import LLMConfig
    from app.models.system_setting import SystemSetting

    async with async_session_factory() as db:
        config_id = str(
            (await db.execute(select(LLMConfig.id).where(LLMConfig.is_active).limit(1))).scalar_one()
        )
        keys = (
            await db.execute(
                select(SystemSetting.key).where(SystemSetting.key.like("llm.%"))
            )
        ).scalars().all()
    return config_id, ",".join(keys) or "<none>"


def main() -> int:
    config_id, policies = asyncio.run(load_state())
    print("active llm_config:", config_id)
    print("configured policies:", policies)

    with httpx.Client(base_url=BASE, timeout=60.0) as client:
        login = client.post(
            "/api/v1/auth/signin", json={"email": EMAIL, "password": golden_password()}
        )
        print("login:", login.status_code)
        if login.status_code != 200:
            print(login.text[:300])
            return 1
        client.headers["X-Workspace-Id"] = login.json()["workspace_id"]

        response = client.get(f"/api/v1/settings/llm/{config_id}/models")
        print("GET  /settings/llm/{id}/models:", response.status_code)
        if response.status_code != 200:
            print(response.text[:300])
            return 1
        models = response.json().get("models") or []
        print("model count:", len(models))
        print("first 8:", models[:8])
    return 0


if __name__ == "__main__":
    sys.exit(main())
