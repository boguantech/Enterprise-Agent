"""钱言AI management CLI — direct-DB ops commands.

Run via: ``docker compose exec app python -m app.cli <subcommand>``

Use case: ops actions that should bypass the HTTP API and email layer.
The most common one is reset-password — the email-driven flow at
``/api/v1/auth/forgot-password`` is unusable when MAIL_FROM /
RESEND_API_KEY / SMTP_HOST are all empty (the URL just lands in
docker logs).

This is intentionally separate from ``tools/openlucid`` (the HTTP CLI):
that one talks to the running app over REST and needs login state.
For "auth is broken, recover the admin password" we want a path that
sidesteps HTTP / email / login entirely — direct DB access via the
async session factory the app already uses.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

from app.application import auth_service
from app.application.dam_identity_service import DamBindingError, import_dam_bindings
from app.application.publishing_snapshot_backfill import backfill_publishing_snapshot_hashes
from app.database import async_session_factory
from app.models.user import User


_AUTHORIZED_ASSISTANT_MEMORY_ROWS = 12
_AUTHORIZED_LEGACY_MEMORY_ENTRY_ROWS = 1


async def _reset_password(email: str, new_password: str) -> int:
    async with async_session_factory() as session:
        user = await auth_service.get_user_by_email(session, email)
        if not user:
            print(f"error: no user found with email {email}", file=sys.stderr)
            return 2
        try:
            await auth_service.update_password(session, user, new_password)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 3
        print(f"ok: password updated for {user.email}")
        return 0


async def _reset_email(email: str, new_email: str, email_confirm: str) -> int:
    if new_email != email_confirm:
        print("error: --new-email and --email-confirm do not match", file=sys.stderr)
        return 1
    async with async_session_factory() as session:
        user = await auth_service.get_user_by_email(session, email)
        if not user:
            print(f"error: no user found with email {email}", file=sys.stderr)
            return 2
        # Unique-constraint pre-check — clearer error than the raw IntegrityError
        existing = await auth_service.get_user_by_email(session, new_email)
        if existing and existing.id != user.id:
            print(f"error: email already in use: {new_email}", file=sys.stderr)
            return 3
        try:
            await auth_service.update_email(session, user, new_email)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 4
        print(f"ok: email changed from {email} to {user.email}")
        return 0


async def _create_admin(email: str, password: str) -> int:
    async with async_session_factory() as session:
        existing = await auth_service.get_user_by_email(session, email)
        if existing:
            print(f"error: user already exists: {email}", file=sys.stderr)
            return 2
        try:
            user = await auth_service.create_admin(session, email, password)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 3
        print(f"ok: admin created: {user.email}")
        return 0


async def _import_dam_bindings(
    manifest_path: str,
    *,
    apply: bool,
    actor_user_id: uuid.UUID | None,
) -> int:
    try:
        raw_manifest = Path(manifest_path).read_bytes()
    except OSError as exc:
        print(f"error: unable to read binding manifest: {exc}", file=sys.stderr)
        return 2

    async with async_session_factory() as session:
        actor = await session.get(User, actor_user_id) if actor_user_id else None
        try:
            result = await import_dam_bindings(
                session,
                raw_manifest=raw_manifest,
                apply=apply,
                actor=actor,
            )
        except DamBindingError as exc:
            await session.commit()
            print(
                json.dumps(
                    {
                        "ok": False,
                        "code": exc.code,
                        "message": exc.message,
                        "mode": "apply" if apply else "dry-run",
                    },
                    ensure_ascii=True,
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
            return 3
        await session.commit()
        print(
            json.dumps(
                {"ok": True, **result.model_dump(mode="json")},
                ensure_ascii=True,
                sort_keys=True,
            )
        )
        return 0


async def _backfill_publishing_snapshot_hashes(*, apply: bool, limit: int) -> int:
    async with async_session_factory() as session:
        result = await backfill_publishing_snapshot_hashes(
            session,
            apply=apply,
            limit=limit,
        )
        if apply:
            await session.commit()
        else:
            await session.rollback()
        print(
            json.dumps(
                {"ok": True, **result.model_dump(mode="json")},
                ensure_ascii=True,
                sort_keys=True,
            )
        )
        return 0


async def _cleanup_assistant_pi_legacy(
    *,
    confirm: bool,
    expected_assistant_memories: int | None,
    expected_legacy_memory_entries: int | None,
) -> int:
    """Explicit one-shot cleanup; never invoked by startup or migrations."""
    if not confirm:
        print(
            "error: pass --confirm-legacy-cleanup after verifying the target environment",
            file=sys.stderr,
        )
        return 2
    if (
        expected_assistant_memories != _AUTHORIZED_ASSISTANT_MEMORY_ROWS
        or expected_legacy_memory_entries != _AUTHORIZED_LEGACY_MEMORY_ENTRY_ROWS
    ):
        print(
            "error: this cleanup requires the authorized snapshot "
            "--expected-assistant-memories 12 --expected-legacy-memory-entries 1",
            file=sys.stderr,
        )
        return 2
    from sqlalchemy import delete, func, inspect, select, text
    from app.models.memory_entry import MemoryEntry
    from app.models.mcp_token import McpToken

    async with async_session_factory() as session:
        connection = await session.connection()
        table_names = await connection.run_sync(lambda conn: inspect(conn).get_table_names())
        assistant_count = 0
        if "assistant_memories" in table_names:
            assistant_count = int(
                (await session.execute(text("SELECT COUNT(*) FROM assistant_memories"))).scalar_one() or 0
            )
        # Contract cleanup is limited to rows carried forward from the legacy
        # schema.  Accepted/candidate/rejected entries are live contract data
        # and must never be removed by this one-shot command. Both counts are
        # collected before any DELETE so an unauthorized snapshot is strictly
        # read-only even inside the database transaction.
        legacy_memory_filter = MemoryEntry.status == "legacy"
        memory_count = int(
            (
                await session.execute(
                    select(func.count()).select_from(MemoryEntry).where(legacy_memory_filter)
                )
            ).scalar_one()
            or 0
        )
        if (
            assistant_count != expected_assistant_memories
            or memory_count != expected_legacy_memory_entries
        ):
            print(
                json.dumps(
                    {
                        "ok": False,
                        "assistant_memories_actual": assistant_count,
                        "assistant_memories_expected": expected_assistant_memories,
                        "legacy_memory_entries_actual": memory_count,
                        "legacy_memory_entries_expected": expected_legacy_memory_entries,
                    },
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
            return 3
        if "assistant_memories" in table_names:
            await session.execute(text("DELETE FROM assistant_memories"))
        await session.execute(delete(MemoryEntry).where(legacy_memory_filter))
        token_rows = (await session.execute(select(McpToken))).scalars().all()
        legacy_tokens = [row for row in token_rows if not row.workspace_id or not row.tool_profiles_json]
        for token in legacy_tokens:
            await session.delete(token)
        await session.commit()
    print(
        json.dumps(
            {
                "ok": True,
                "assistant_memories_deleted": assistant_count,
                "memory_entries_deleted": memory_count,
                "legacy_mcp_tokens_deleted": len(legacy_tokens),
            },
            sort_keys=True,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="钱言AI management CLI (direct-DB ops commands).",
        epilog=(
            "Routine data operations (list offers, write a script, query KB) "
            "go through the host-side 'openlucid' CLI over HTTP — install it "
            "with 'bash tools/install.sh' and run 'openlucid --help' to see "
            "those commands. This in-container CLI is only for recovery cases "
            "where the HTTP path can't be used (auth broken, email not "
            "configured, no admin user yet). See SELF_HOSTING.md."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    rp = sub.add_parser(
        "reset-password",
        help="Set a user's password directly. Bypasses email + HTTP auth.",
        description=(
            "Reset a user's password directly in the database. "
            "Use when email is not configured (no Resend / SMTP) so the "
            "/forgot-password flow has no way to deliver the reset link."
        ),
    )
    rp.add_argument("--email", required=True)
    rp.add_argument(
        "--new-password",
        required=True,
        help="Plaintext password. Must be 8+ chars with at least one letter and one digit.",
    )

    re_ = sub.add_parser(
        "reset-email",
        help="Change a user's email address.",
        description=(
            "Change the email on an existing account. Useful when the "
            "original email is no longer accessible and the account "
            "owner needs to reroute future password-reset / login mail."
        ),
    )
    re_.add_argument("--email", required=True, help="Current email on the account.")
    re_.add_argument("--new-email", required=True)
    re_.add_argument(
        "--email-confirm",
        required=True,
        help="Must match --new-email. Typo guard — same shape as Dify's reset-email.",
    )

    ca = sub.add_parser(
        "create-admin",
        help="Create an account directly. Headless alternative to /install.html.",
        description=(
            "Create a new user account from the command line. The same path "
            "the install wizard uses; suitable for IaC / CI provisioning "
            "where the web installer can't be reached."
        ),
    )
    ca.add_argument("--email", required=True)
    ca.add_argument(
        "--password",
        required=True,
        help="Plaintext password. Must be 8+ chars with at least one letter and one digit.",
    )

    dib = sub.add_parser(
        "import-dam-bindings",
        help="Strictly validate or atomically apply a content-dam-bindings.v1 manifest.",
        description=(
            "Defaults to dry-run. --apply performs one-time ETL into the Content "
            "binding projection and requires an active configured global-admin account."
        ),
    )
    dib.add_argument("--manifest", required=True, help="Path to the versioned JSON manifest.")
    dib.add_argument("--apply", action="store_true", help="Apply atomically after validation.")
    dib.add_argument(
        "--actor-user-id",
        type=uuid.UUID,
        help="Active global-admin User UUID; required for --apply.",
    )

    bps = sub.add_parser(
        "backfill-publishing-snapshot-hashes",
        help="Dry-run or apply canonical hashes for PublishingJob rows where snapshot_hash is null.",
    )
    bps.add_argument("--apply", action="store_true", help="Persist hashes; default is dry-run.")
    bps.add_argument("--limit", type=int, default=1000, choices=range(1, 10001))

    cleanup = sub.add_parser(
        "cleanup-assistant-pi-legacy",
        help="Delete legacy Assistant/Memory data and unscoped MCP tokens once.",
    )
    cleanup.add_argument("--confirm-legacy-cleanup", action="store_true")
    cleanup.add_argument(
        "--expected-assistant-memories",
        type=int,
        help="Required authorized old-table count; must be 12.",
    )
    cleanup.add_argument(
        "--expected-legacy-memory-entries",
        type=int,
        help="Required authorized legacy memory_entries count; must be 1.",
    )

    # Demo dataset (in-repo, idempotent).  See app/scripts/demo_seed.py and the
    # D14-D32 decisions in docs/playbook/browser-click-acceptance-human.md.
    demo = sub.add_parser(
        "demo-seed",
        help="Materialise or verify the idempotent demo dataset.",
        description=(
            "Deterministic demo data for walkthroughs: enterprise-scoped knowledge "
            "covering every knowledge_type, offer-scoped selling points, and repair "
            "of asset binaries that reference files missing from the uploads volume. "
            "Safe to re-run; every row is keyed by uuid5 so a second run updates "
            "instead of duplicating."
        ),
    )
    demo.add_argument("command", choices=("build", "verify"))

    args = parser.parse_args()
    if args.cmd == "reset-password":
        return asyncio.run(_reset_password(args.email, args.new_password))
    if args.cmd == "reset-email":
        return asyncio.run(_reset_email(args.email, args.new_email, args.email_confirm))
    if args.cmd == "create-admin":
        return asyncio.run(_create_admin(args.email, args.password))
    if args.cmd == "import-dam-bindings":
        return asyncio.run(
            _import_dam_bindings(
                args.manifest,
                apply=args.apply,
                actor_user_id=args.actor_user_id,
            )
        )
    if args.cmd == "backfill-publishing-snapshot-hashes":
        return asyncio.run(
            _backfill_publishing_snapshot_hashes(
                apply=args.apply,
                limit=args.limit,
            )
        )
    if args.cmd == "cleanup-assistant-pi-legacy":
        return asyncio.run(
            _cleanup_assistant_pi_legacy(
                confirm=args.confirm_legacy_cleanup,
                expected_assistant_memories=args.expected_assistant_memories,
                expected_legacy_memory_entries=args.expected_legacy_memory_entries,
            )
        )
    if args.cmd == "demo-seed":
        from app.scripts import demo_seed

        if args.command == "build":
            summary = asyncio.run(demo_seed.build())
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
            return 0
        report = asyncio.run(demo_seed.verify())
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
        return 0 if report.get("ok") else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
