import json
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

LEGACY_JSON_PATH = Path(r"D:\南通实习\media-platform\db_data.json")


def load_fixture(path: Path = LEGACY_JSON_PATH) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def group_by_model(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["model"]].append(row)
    return dict(grouped)


class IdMap:
    def __init__(self) -> None:
        self.users: dict[int, uuid.UUID] = {}
        self.workspaces: dict[int, uuid.UUID] = {}
        self.workspace_members: dict[int, uuid.UUID] = {}
        self.tag_dimensions: dict[int, uuid.UUID] = {}
        self.tag_options: dict[int, uuid.UUID] = {}
        self.media_files: dict[int, uuid.UUID] = {}
        self.upload_tasks: dict[int, uuid.UUID] = {}
        self.finished_videos: dict[int, uuid.UUID] = {}

    def seed_from_grouped(self, grouped: dict[str, list[dict[str, Any]]]) -> None:
        for row in grouped.get("users.user", []):
            self.users[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("users.project", []):
            self.workspaces[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("users.projectmembership", []):
            self.workspace_members[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("tags.tagdimension", []):
            self.tag_dimensions[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("tags.tagoption", []):
            self.tag_options[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("files.mediafile", []):
            self.media_files[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("files.uploadtask", []):
            self.upload_tasks[int(row["pk"])] = uuid.uuid4()
        for row in grouped.get("finishedvideos.finishedvideo", []):
            self.finished_videos[int(row["pk"])] = uuid.uuid4()


def placeholder_email(old_pk: int, username: str) -> str:
    safe = (username or f"user{old_pk}").strip().replace(" ", "_")
    return f"{safe}.{old_pk}@legacy.local"


def map_user_role_to_dam_role(role: str) -> str:
    mapping = {
        "admin": "dam_admin",
        "operator": "dam_operator",
        "editor": "dam_editor",
        "copywriter": "dam_copywriter",
        "downloader": "dam_downloader",
        "pending": "dam_pending",
    }
    return mapping.get(role or "pending", "dam_pending")


def django_user_status(is_active: bool) -> str:
    return "active" if is_active else "disabled"


def parse_fixture_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def basename_from_storage_key(storage_key: str) -> str:
    storage_key = storage_key or ""
    return storage_key.replace("\\", "/").split("/")[-1]
