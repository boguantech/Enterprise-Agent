"""Insert-only repair for the Golden Seed DAM IAM projection.

A probe run deleted the shared `dam.workspaces` / `dam.users` /
`dam.workspace_members` rows for the golden binding (see the incident note in
`verification-evidence.md`). The Content-side binding rows were never touched,
so re-deriving the projection from the same deterministic formula used by
`apps/api/content/scripts/golden_seed.py::_seed_dam_projection` restores the
exact original identities.

This script only INSERTs (ON CONFLICT DO UPDATE on the same columns the seed
writes) and never deletes.
"""
from __future__ import annotations

import subprocess
import sys
import uuid

ROLE_BY_EMAIL = {
    "golden.super-admin@golden.internal": "dam_admin",
    "golden.source-admin@golden.internal": "dam_admin",
    "golden.clone-admin@golden.internal": "dam_admin",
    "golden.source-user@golden.internal": "dam_downloader",
    "golden.clone-user@golden.internal": "dam_downloader",
}


def psql(sql: str) -> str:
    return subprocess.run(
        [
            "docker", "compose", "exec", "-T", "postgres",
            "psql", "-U", "postgres", "-d", "unified_platform", "-t", "-A", "-c", sql,
        ],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()


def dam_workspace_id(workspace_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"golden-dam-workspace:{workspace_id}"))


def dam_actor_id(user_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"golden-dam-actor:{user_id}"))


def membership_id(actor_id: str, workspace_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"golden-dam-membership:{actor_id}:{workspace_id}"))


def main() -> int:
    workspaces = [
        row.split("|")
        for row in psql(
            "SELECT id, name FROM public.workspaces WHERE is_active ORDER BY created_at"
        ).splitlines()
        if row
    ]
    users = [
        row.split("|")
        for row in psql(
            "SELECT id, email, content_role, coalesce(workspace_id::text,'') "
            "FROM public.users WHERE is_active AND content_role <> 'none' ORDER BY created_at"
        ).splitlines()
        if row
    ]
    print(f"content workspaces={len(workspaces)} users={len(users)}")

    statements: list[str] = []
    for workspace_id, name in workspaces:
        statements.append(
            "INSERT INTO dam.workspaces (id, name, content_enabled, status) "
            f"VALUES ('{dam_workspace_id(workspace_id)}', '{name} · DAM', true, 'active') "
            "ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, content_enabled = true, status = 'active';"
        )
    for user_id, email, content_role, workspace_id in users:
        actor = dam_actor_id(user_id)
        statements.append(
            "INSERT INTO dam.users (id, email, display_name, is_super_admin, status) "
            f"VALUES ('{actor}', '{email}', '{email.split('@')[0]}', "
            f"{'true' if content_role == 'super_admin' else 'false'}, 'active') "
            "ON CONFLICT (id) DO UPDATE SET email = EXCLUDED.email, "
            "display_name = EXCLUDED.display_name, is_super_admin = EXCLUDED.is_super_admin, "
            "status = 'active';"
        )
        targets = workspaces if content_role == "super_admin" else [
            pair for pair in workspaces if pair[0] == workspace_id
        ]
        for target_id, _ in targets:
            dam_ws = dam_workspace_id(target_id)
            statements.append(
                "INSERT INTO dam.workspace_members (id, user_id, workspace_id, dam_role, content_role) "
                f"VALUES ('{membership_id(actor, dam_ws)}', '{actor}', '{dam_ws}', "
                f"'{ROLE_BY_EMAIL.get(email, 'dam_pending')}', 'none') "
                "ON CONFLICT (user_id, workspace_id) DO UPDATE SET dam_role = EXCLUDED.dam_role, "
                "content_role = 'none';"
            )

    psql(" ".join(statements))
    restored = psql(
        "SELECT 'workspaces='||(SELECT count(*) FROM dam.workspaces)||"
        " ' users='||(SELECT count(*) FROM dam.users)||"
        " ' members='||(SELECT count(*) FROM dam.workspace_members)"
    )
    print("restored:", restored)
    return 0


if __name__ == "__main__":
    sys.exit(main())
