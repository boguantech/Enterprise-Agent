"""Run inside the Content container against existing Golden Seed projections.

Exercises the existing CLI; never reseeds users or creates another importer.
"""
import asyncio
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import noload

from app.application.dam_identity_service import dam_binding_resolver
from app.database import async_session_factory
from app.models.user import User
from app.models.workspace import Workspace


async def main():
    async with async_session_factory() as db:
        users = (await db.execute(select(User).where(User.is_active, User.email.like("golden.%@golden.internal")))).scalars().all()
        workspaces = {w.id: w for w in (await db.execute(select(Workspace).options(noload(Workspace.offers)).where(Workspace.dam_binding_enabled))).scalars()}
        assert len(users) == 5 and len(workspaces) == 2
        admin = next(u for u in users if u.content_role == "super_admin")
        actor_id = str(admin.id)
        rows = []
        for user in users:
            workspace = workspaces[user.workspace_id]
            assert user.dam_binding_verified_at == workspace.dam_binding_verified_at
            rows.append(dict(local_user_id=str(user.id), local_workspace_id=str(workspace.id), dam_actor_id=str(user.dam_actor_id), dam_workspace_id=str(workspace.dam_workspace_id), enabled=user.dam_binding_enabled, verified_at=user.dam_binding_verified_at.isoformat()))
    payload = dict(schema_version="content-dam-bindings.v1", generated_at=datetime.now(timezone.utc).isoformat(), bindings=rows)
    results = []
    with tempfile.TemporaryDirectory(prefix="dam-etl-") as temp:
        manifest = Path(temp) / "bindings.json"
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        command = [sys.executable, "-m", "app.cli", "import-dam-bindings", "--manifest", str(manifest), "--actor-user-id", actor_id]
        for apply in (False, True, True):
            if len(results) == 2:
                manifest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            result = subprocess.run(command + (["--apply"] if apply else []), capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            summary = json.loads(result.stdout)
            results.append(summary)
    assert not manifest.exists()
    async with async_session_factory() as db:
        for row in rows:
            from uuid import UUID
            binding = await dam_binding_resolver.resolve(db, local_user_id=UUID(row["local_user_id"]), local_workspace_id=UUID(row["local_workspace_id"]))
            assert str(binding.dam_actor_id) == row["dam_actor_id"]
            assert str(binding.dam_workspace_id) == row["dam_workspace_id"]
    print(json.dumps(dict(cli_results=results, runtime_without_manifest={"actors": len(rows), "workspaces": len(workspaces), "resolved": True})))


asyncio.run(main())
