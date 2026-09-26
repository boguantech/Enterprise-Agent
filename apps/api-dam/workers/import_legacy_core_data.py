import argparse
import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, insert, select, text

from database import async_session_factory
from workers.migration_common import (
    LEGACY_JSON_PATH,
    IdMap,
    basename_from_storage_key,
    django_user_status,
    group_by_model,
    load_fixture,
    map_user_role_to_dam_role,
    parse_fixture_datetime,
    placeholder_email,
)

SCHEMA_TABLES_TRUNCATE_ORDER = [
    "dam.media_tags",
    "dam.finished_videos",
    "dam.review_tasks",
    "dam.folder_download_tasks",
    "dam.media_files",
    "dam.upload_tasks",
    "dam.tag_options",
    "dam.tag_dimensions",
    "dam.workspace_members",
    "dam.workspaces",
    "dam.users",
]


async def truncate_core_tables(session):
    for table in SCHEMA_TABLES_TRUNCATE_ORDER:
        await session.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))


async def import_data(dry_run: bool = False, truncate: bool = False):
    rows = load_fixture(LEGACY_JSON_PATH)
    grouped = group_by_model(rows)
    id_map = IdMap()
    id_map.seed_from_grouped(grouped)

    counts = {
        "users": len(grouped.get("users.user", [])),
        "projects": len(grouped.get("users.project", [])),
        "memberships": len(grouped.get("users.projectmembership", [])),
        "tag_dimensions": len(grouped.get("tags.tagdimension", [])),
        "tag_options": len(grouped.get("tags.tagoption", [])),
        "media_files": len(grouped.get("files.mediafile", [])),
        "upload_tasks": len(grouped.get("files.uploadtask", [])),
        "finished_videos": len(grouped.get("finishedvideos.finishedvideo", [])),
    }

    print("[legacy counts]", json.dumps(counts, ensure_ascii=False, indent=2))

    # 先扫描一遍 email 占位数量
    placeholder_count = 0
    for row in grouped.get("users.user", []):
        fields = row["fields"]
        if not (fields.get("email") or "").strip():
            placeholder_count += 1
    print(f"[info] placeholder emails needed: {placeholder_count}")

    if dry_run:
        print("[dry-run] no database changes applied")
        return

    async with async_session_factory() as session:
        async with session.begin():
            if truncate:
                print("[truncate] clearing DAM core tables ...")
                await truncate_core_tables(session)

            # ── users ───────────────────────────────────────────────────────────
            user_rows = []
            for row in grouped.get("users.user", []):
                pk = int(row["pk"])
                fields = row["fields"]
                username = fields.get("username") or f"user{pk}"
                email = (fields.get("email") or "").strip() or placeholder_email(pk, username)
                user_rows.append(
                    {
                        "id": id_map.users[pk],
                        "email": email,
                        "display_name": username,
                        "is_super_admin": bool(fields.get("is_super_admin", False)),
                        "status": django_user_status(bool(fields.get("is_active", True))),
                        "created_at": parse_fixture_datetime(fields.get("date_joined")),
                        "updated_at": parse_fixture_datetime(fields.get("last_login") or fields.get("date_joined")),
                    }
                )
            if user_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.users
                        (id, email, display_name, is_super_admin, status, created_at, updated_at)
                        VALUES
                        (:id, :email, :display_name, :is_super_admin, :status, :created_at, :updated_at)
                        """
                    ),
                    user_rows,
                )

            # ── workspaces ──────────────────────────────────────────────────────
            workspace_rows = []
            for row in grouped.get("users.project", []):
                pk = int(row["pk"])
                fields = row["fields"]
                workspace_rows.append(
                    {
                        "id": id_map.workspaces[pk],
                        "name": fields.get("name") or f"workspace-{pk}",
                        "content_enabled": False,
                        "status": "active",
                        "created_at": parse_fixture_datetime(fields.get("created_at")),
                        "updated_at": parse_fixture_datetime(fields.get("created_at")),
                    }
                )
            if workspace_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.workspaces
                        (id, name, content_enabled, status, created_at, updated_at)
                        VALUES
                        (:id, :name, :content_enabled, :status, :created_at, :updated_at)
                        """
                    ),
                    workspace_rows,
                )

            # ── workspace_members ──────────────────────────────────────────────
            membership_rows = []
            for row in grouped.get("users.projectmembership", []):
                pk = int(row["pk"])
                fields = row["fields"]
                membership_rows.append(
                    {
                        "id": id_map.workspace_members[pk],
                        "user_id": id_map.users[int(fields["user"])],
                        "workspace_id": id_map.workspaces[int(fields["project"])],
                        "dam_role": map_user_role_to_dam_role(fields.get("role")),
                        "content_role": "none",
                        "created_at": None,
                        "updated_at": None,
                    }
                )
            if membership_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.workspace_members
                        (id, user_id, workspace_id, dam_role, content_role, created_at, updated_at)
                        VALUES
                        (:id, :user_id, :workspace_id, :dam_role, :content_role, COALESCE(:created_at, now()), COALESCE(:updated_at, now()))
                        """
                    ),
                    membership_rows,
                )

            # ── tag_dimensions ─────────────────────────────────────────────────
            tag_dimension_rows = []
            for row in grouped.get("tags.tagdimension", []):
                pk = int(row["pk"])
                fields = row["fields"]
                workspace_pk = fields.get("project")
                tag_dimension_rows.append(
                    {
                        "id": id_map.tag_dimensions[pk],
                        "workspace_id": id_map.workspaces.get(int(workspace_pk)) if workspace_pk else None,
                        "name": fields.get("name") or f"dimension-{pk}",
                        "is_system": bool(fields.get("is_system", False)),
                        "ai_prompt": fields.get("ai_prompt") or "",
                        "order": fields.get("order") or 0,
                        "created_at": None,
                        "updated_at": None,
                    }
                )
            if tag_dimension_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.tag_dimensions
                        (id, workspace_id, name, is_system, ai_prompt, "order", created_at, updated_at)
                        VALUES
                        (:id, :workspace_id, :name, :is_system, :ai_prompt, :order, COALESCE(:created_at, now()), COALESCE(:updated_at, now()))
                        """
                    ),
                    tag_dimension_rows,
                )

            # ── tag_options ────────────────────────────────────────────────────
            tag_option_rows = []
            for row in grouped.get("tags.tagoption", []):
                pk = int(row["pk"])
                fields = row["fields"]
                tag_option_rows.append(
                    {
                        "id": id_map.tag_options[pk],
                        "dimension_id": id_map.tag_dimensions[int(fields["dimension"])],
                        "value": fields.get("value") or f"option-{pk}",
                        "ai_style_prompt": fields.get("ai_style_prompt") or "",
                        "order": fields.get("order") or 0,
                        "created_at": None,
                        "updated_at": None,
                    }
                )
            if tag_option_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.tag_options
                        (id, dimension_id, value, ai_style_prompt, "order", created_at, updated_at)
                        VALUES
                        (:id, :dimension_id, :value, :ai_style_prompt, :order, COALESCE(:created_at, now()), COALESCE(:updated_at, now()))
                        """
                    ),
                    tag_option_rows,
                )

            # ── media_files ────────────────────────────────────────────────────
            media_rows = []
            media_tag_rows = []
            for row in grouped.get("files.mediafile", []):
                pk = int(row["pk"])
                fields = row["fields"]
                storage_key = fields.get("file") or ""
                project_pk = fields.get("project")
                if not project_pk:
                    continue
                tag_option_ids = fields.get("tag_options") or []
                media_uuid = id_map.media_files[pk]
                media_rows.append(
                    {
                        "id": media_uuid,
                        "workspace_id": id_map.workspaces[int(project_pk)],
                        "title": fields.get("title") or basename_from_storage_key(storage_key),
                        "original_filename": basename_from_storage_key(storage_key),
                        "storage_key": storage_key,
                        "file_type": fields.get("file_type") or "other",
                        "mime_type": "",
                        "file_size": fields.get("file_size") or 0,
                        "thumbnail_key": None,
                        "note": fields.get("note") or "",
                        "folder_name": fields.get("folder_name") or "",
                        "relative_path": fields.get("relative_path") or "",
                        "uploaded_by": id_map.users[int(fields["uploaded_by"])],
                        "upload_task_id": None,
                        "custom_tags": json.dumps(fields.get("custom_tags") or []),
                        "created_at": parse_fixture_datetime(fields.get("created_at")),
                        "updated_at": parse_fixture_datetime(fields.get("created_at")),
                    }
                )
                for old_tag_pk in tag_option_ids:
                    if int(old_tag_pk) in id_map.tag_options:
                        media_tag_rows.append(
                            {
                                "id": uuid.uuid4(),
                                "workspace_id": id_map.workspaces[int(project_pk)],
                                "media_file_id": media_uuid,
                                "tag_option_id": id_map.tag_options[int(old_tag_pk)],
                                "tag_text": None,
                                "source": "manual",
                                "confidence": None,
                                "created_by": id_map.users[int(fields["uploaded_by"])],
                                "created_at": parse_fixture_datetime(fields.get("created_at")),
                                "updated_at": parse_fixture_datetime(fields.get("created_at")),
                            }
                        )
            if media_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.media_files
                        (id, workspace_id, title, original_filename, storage_key, file_type, mime_type, file_size,
                         thumbnail_key, note, folder_name, relative_path, uploaded_by, upload_task_id, custom_tags,
                         created_at, updated_at)
                        VALUES
                        (:id, :workspace_id, :title, :original_filename, :storage_key, :file_type, :mime_type, :file_size,
                         :thumbnail_key, :note, :folder_name, :relative_path, :uploaded_by, :upload_task_id, CAST(:custom_tags AS jsonb),
                         :created_at, :updated_at)
                        """
                    ),
                    media_rows,
                )
            if media_tag_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.media_tags
                        (id, workspace_id, media_file_id, tag_option_id, tag_text, source, confidence, created_by, created_at, updated_at)
                        VALUES
                        (:id, :workspace_id, :media_file_id, :tag_option_id, :tag_text, :source, :confidence, :created_by, :created_at, :updated_at)
                        """
                    ),
                    media_tag_rows,
                )

            # ── upload_tasks ───────────────────────────────────────────────────
            upload_rows = []
            for row in grouped.get("files.uploadtask", []):
                pk = int(row["pk"])
                fields = row["fields"]
                project_pk = fields.get("project")
                if not project_pk:
                    continue
                media_old_pk = fields.get("media_file")
                upload_rows.append(
                    {
                        "id": id_map.upload_tasks[pk],
                        "workspace_id": id_map.workspaces[int(project_pk)],
                        "uploaded_by": id_map.users[int(fields["uploaded_by"])],
                        "status": fields.get("status") or "pending",
                        "storage_key": fields.get("oss_key") or "",
                        "original_filename": fields.get("original_filename") or basename_from_storage_key(fields.get("oss_key") or ""),
                        "content_type": fields.get("content_type") or "",
                        "expected_size": fields.get("expected_size") or 0,
                        "actual_size": fields.get("actual_size") or 0,
                        "etag": fields.get("etag") or "",
                        "title": fields.get("title") or "",
                        "note": fields.get("note") or "",
                        "folder_name": fields.get("folder_name") or "",
                        "relative_path": fields.get("relative_path") or "",
                        "city": fields.get("city") or "",
                        "script_ids_cache": json.dumps(fields.get("script_ids_cache") or []),
                        "tag_option_ids_cache": json.dumps(fields.get("tag_option_ids_cache") or []),
                        "expire_at": parse_fixture_datetime(fields.get("expire_at")),
                        "error_message": fields.get("error_message") or "",
                        "media_file_id": id_map.media_files.get(int(media_old_pk)) if media_old_pk else None,
                        "created_at": parse_fixture_datetime(fields.get("created_at")),
                        "updated_at": parse_fixture_datetime(fields.get("updated_at") or fields.get("created_at")),
                    }
                )
            if upload_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.upload_tasks
                        (id, workspace_id, uploaded_by, status, storage_key, original_filename, content_type, expected_size,
                         actual_size, etag, title, note, folder_name, relative_path, city, script_ids_cache,
                         tag_option_ids_cache, expire_at, error_message, media_file_id, created_at, updated_at)
                        VALUES
                        (:id, :workspace_id, :uploaded_by, :status, :storage_key, :original_filename, :content_type, :expected_size,
                         :actual_size, :etag, :title, :note, :folder_name, :relative_path, :city, CAST(:script_ids_cache AS jsonb),
                         CAST(:tag_option_ids_cache AS jsonb), :expire_at, :error_message, :media_file_id, :created_at, :updated_at)
                        """
                    ),
                    upload_rows,
                )

            # 回填 media_files.upload_task_id
            for row in grouped.get("files.uploadtask", []):
                pk = int(row["pk"])
                fields = row["fields"]
                media_old_pk = fields.get("media_file")
                if media_old_pk and int(media_old_pk) in id_map.media_files:
                    await session.execute(
                        text(
                            "UPDATE dam.media_files SET upload_task_id = :upload_task_id WHERE id = :media_file_id"
                        ),
                        {
                            "upload_task_id": id_map.upload_tasks[pk],
                            "media_file_id": id_map.media_files[int(media_old_pk)],
                        },
                    )

            # ── finished_videos ────────────────────────────────────────────────
            video_rows = []
            for row in grouped.get("finishedvideos.finishedvideo", []):
                pk = int(row["pk"])
                fields = row["fields"]
                project_pk = fields.get("project")
                if not project_pk:
                    continue
                video_rows.append(
                    {
                        "id": id_map.finished_videos[pk],
                        "workspace_id": id_map.workspaces[int(project_pk)],
                        "title": fields.get("title") or f"video-{pk}",
                        "description": fields.get("description") or "",
                        "storage_key": fields.get("video_file") or "",
                        "mime_type": "",
                        "file_size": 0,
                        "script_id": None,
                        "uploaded_by": id_map.users[int(fields["uploaded_by"])],
                        "review_status": fields.get("review_status") or "pending_review",
                        "reject_reason": fields.get("reject_reason") or "",
                        "review_comment": fields.get("review_comment") or "",
                        "reviewed_by": id_map.users.get(int(fields["reviewed_by"])) if fields.get("reviewed_by") else None,
                        "reviewed_at": None,
                        "created_at": parse_fixture_datetime(fields.get("created_at")),
                        "updated_at": parse_fixture_datetime(fields.get("updated_at") or fields.get("created_at")),
                    }
                )
            if video_rows:
                await session.execute(
                    text(
                        """
                        INSERT INTO dam.finished_videos
                        (id, workspace_id, title, description, storage_key, mime_type, file_size, script_id,
                         uploaded_by, review_status, reject_reason, review_comment, reviewed_by, reviewed_at, created_at, updated_at)
                        VALUES
                        (:id, :workspace_id, :title, :description, :storage_key, :mime_type, :file_size, :script_id,
                         :uploaded_by, :review_status, :reject_reason, :review_comment, :reviewed_by, :reviewed_at, :created_at, :updated_at)
                        """
                    ),
                    video_rows,
                )

        print("[done] core DAM data imported")


def main():
    parser = argparse.ArgumentParser(description="Import legacy DAM core data from db_data.json")
    parser.add_argument("--dry-run", action="store_true", help="Only print counts and checks, no DB writes")
    parser.add_argument("--truncate", action="store_true", help="Truncate core DAM tables before import")
    args = parser.parse_args()
    asyncio.run(import_data(dry_run=args.dry_run, truncate=args.truncate))


if __name__ == "__main__":
    main()
