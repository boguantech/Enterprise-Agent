from __future__ import annotations

import html
import re
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.storage import LocalStorageAdapter
from app.models.asset import Asset
from app.schemas.publishing_executor import (
    PublishExecutionAssetRef,
    PublishExecutionCreationSnapshot,
    PublishExecutionPayloadSummary,
)


RENDERER_VERSION = "content.mmp-compatible.v1"


async def build_platform_payload_summary(
    session: AsyncSession,
    *,
    platform: str,
    creation: PublishExecutionCreationSnapshot,
    assets: list[PublishExecutionAssetRef],
) -> PublishExecutionPayloadSummary:
    resolved_assets = [await _resolve_asset_ref(session, item) for item in assets]
    content = creation.content or ""
    creation_type = str(creation.content_type or "").strip()
    creation_kind = _normalize_creation_kind(creation_type)
    structured = creation.structured_content if isinstance(creation.structured_content, dict) else {}
    tags = _dedupe_tags([*creation.tags, *_extract_hashtags(content), *(structured.get("tags") or [])])
    cover = _pick_cover(resolved_assets)
    images = _pick_images(resolved_assets, cover=cover)

    if platform == "wechat_official_account":
        return _build_wechat_payload(
            creation=creation,
            creation_kind=creation_kind,
            creation_type=creation_type,
            structured=structured,
            content=content,
            tags=tags,
            cover=cover,
            images=images,
        )
    return _build_xiaohongshu_payload(
        creation=creation,
        creation_kind=creation_kind,
        creation_type=creation_type,
        structured=structured,
        content=content,
        tags=tags,
        cover=cover,
        images=images,
    )


def _build_xiaohongshu_payload(
    *,
    creation: PublishExecutionCreationSnapshot,
    creation_kind: str,
    creation_type: str,
    structured: dict[str, Any],
    content: str,
    tags: list[str],
    cover: PublishExecutionAssetRef | None,
    images: list[PublishExecutionAssetRef],
) -> PublishExecutionPayloadSummary:
    warnings: list[str] = []
    raw_title = _first_text(structured.get("xiaohongshu_title"), structured.get("title"), creation.title, _extract_title(content))
    title = raw_title[:20]
    if len(raw_title) > 20:
        warnings.append("xiaohongshu.title_truncated_to_20")

    body = _first_text(structured.get("xiaohongshu_body"), structured.get("desc"), structured.get("description"), content)
    description = _strip_markdown(body)
    if tags:
        tag_line = " ".join(f"#{tag.lstrip('#')}" for tag in tags[:10])
        if tag_line and tag_line not in description:
            description = f"{description}\n\n{tag_line}".strip()
    if len(description) > 1000:
        description = description[:1000]
        warnings.append("xiaohongshu.description_truncated_to_1000")

    image_group = _dedupe_asset_refs([*( [cover] if cover else []), *images])[:9]
    if len(images) > 9:
        warnings.append("xiaohongshu.images_truncated_to_9")
    if not image_group:
        warnings.append("xiaohongshu.no_image_asset")

    return PublishExecutionPayloadSummary(
        platform="xiaohongshu",
        renderer=RENDERER_VERSION,
        creation_kind=creation_kind,
        creation_type=creation_type or None,
        title=title or "Untitled",
        body_text=description,
        description=description,
        tags=tags[:10],
        cover=cover,
        images=image_group,
        warnings=warnings,
        metadata={"format": "image_text_note", "max_images": 9},
    )


def _build_wechat_payload(
    *,
    creation: PublishExecutionCreationSnapshot,
    creation_kind: str,
    creation_type: str,
    structured: dict[str, Any],
    content: str,
    tags: list[str],
    cover: PublishExecutionAssetRef | None,
    images: list[PublishExecutionAssetRef],
) -> PublishExecutionPayloadSummary:
    warnings: list[str] = []
    raw_title = _first_text(structured.get("wechat_title"), structured.get("title"), creation.title, _extract_title(content))
    title = raw_title[:64]
    if len(raw_title) > 64:
        warnings.append("wechat.title_truncated_to_64")

    is_article = creation_kind == "article"
    raw_html = _first_text(structured.get("wechat_html"), structured.get("body_html"), structured.get("html"))
    body_html = (raw_html or _markdown_to_html(content)) if is_article else None
    digest = _first_text(structured.get("digest"), structured.get("summary"), _generate_digest(content))[:120]
    author = _first_text(structured.get("author"), creation.source_app, "")[:8]
    if is_article and not cover:
        warnings.append("wechat.no_cover_asset")
    if not is_article:
        warnings.append(f"wechat.creation_type_{creation_kind}")

    return PublishExecutionPayloadSummary(
        platform="wechat_official_account",
        renderer=RENDERER_VERSION,
        creation_kind=creation_kind,
        creation_type=creation_type or None,
        title=title or "Untitled",
        body_text=_strip_markdown(content),
        body_html=body_html,
        digest=digest,
        author=author,
        tags=tags[:10],
        cover=cover,
        images=images[:10],
        warnings=warnings,
        metadata={
            "format": "official_account_article" if is_article else creation_kind,
            "draft_first": True,
        },
    )


def _normalize_creation_kind(content_type: str) -> str:
    normalized = str(content_type or "").strip().lower()
    if normalized == "article":
        return "article"
    if normalized in {"plain_text", "text_post"}:
        return "plain_text"
    return "unsupported"


async def _resolve_asset_ref(session: AsyncSession, ref: PublishExecutionAssetRef) -> PublishExecutionAssetRef:
    data = ref.model_dump()
    if ref.asset_id:
        asset = await session.get(Asset, ref.asset_id)
        if asset is not None:
            data["kind"] = data.get("kind") or asset.asset_type
            data["mime_type"] = data.get("mime_type") or asset.mime_type
            data["url"] = data.get("url") or LocalStorageAdapter().get_public_url(str(asset.id))
            if asset.storage_uri and not data.get("local_path"):
                data["local_path"] = _safe_local_path(asset.storage_uri)
    if data.get("url") and not data.get("local_path"):
        local_path = _local_path_from_upload_url(str(data["url"]))
        if local_path:
            data["local_path"] = local_path
    return PublishExecutionAssetRef.model_validate(data)


def _safe_local_path(storage_uri: str) -> str | None:
    try:
        return LocalStorageAdapter().get_absolute_path(storage_uri)
    except (OSError, ValueError):
        return None


def _local_path_from_upload_url(url: str) -> str | None:
    marker = "/uploads/"
    if marker not in url:
        return None
    storage_uri = url.split(marker, 1)[1].split("?", 1)[0].lstrip("/")
    return _safe_local_path(storage_uri) if storage_uri else None


def _pick_cover(assets: list[PublishExecutionAssetRef]) -> PublishExecutionAssetRef | None:
    for item in assets:
        if str(item.role or "").lower() == "cover":
            return item
    for item in assets:
        if str(item.kind or "").lower().startswith("image"):
            return item
    return None


def _pick_images(
    assets: list[PublishExecutionAssetRef],
    *,
    cover: PublishExecutionAssetRef | None,
) -> list[PublishExecutionAssetRef]:
    images = [item for item in assets if str(item.kind or "").lower().startswith("image")]
    if cover:
        images = [item for item in images if _asset_key(item) != _asset_key(cover)]
    return _dedupe_asset_refs(images)


def _dedupe_asset_refs(items: list[PublishExecutionAssetRef | None]) -> list[PublishExecutionAssetRef]:
    seen: set[str] = set()
    result: list[PublishExecutionAssetRef] = []
    for item in items:
        if item is None:
            continue
        key = _asset_key(item)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _asset_key(item: PublishExecutionAssetRef) -> str:
    return str(item.asset_id or item.local_path or item.url or id(item))


def _first_text(*values: Any) -> str:
    for value in values:
        text = str(value or "").strip()
        if text:
            return text
    return ""


def _dedupe_tags(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip().lstrip("#")
        if text and text not in result:
            result.append(text)
    return result


def _extract_hashtags(content: str) -> list[str]:
    return [item.lstrip("#") for item in re.findall(r"(?:^|\s)#([\w\u4e00-\u9fff-]+)", content or "")]


def _extract_title(content: str) -> str:
    match = re.search(r"^#{1,6}\s+(.+)$", content or "", flags=re.MULTILINE)
    if match:
        return match.group(1).strip()
    return (content or "").strip().splitlines()[0][:64] if (content or "").strip() else ""


def _strip_markdown(text: str) -> str:
    clean = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", text or "", flags=re.DOTALL)
    clean = re.sub(r"^#{1,6}\s+", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"!\[.*?\]\(.*?\)", "", clean)
    clean = re.sub(r"\[(.+?)\]\(.*?\)", r"\1", clean)
    clean = re.sub(r"\*\*(.+?)\*\*", r"\1", clean)
    clean = re.sub(r"\*(.+?)\*", r"\1", clean)
    clean = re.sub(r"`(.+?)`", r"\1", clean)
    clean = re.sub(r"^[-*+]\s+", "- ", clean, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", clean).strip()


def _generate_digest(content: str, max_len: int = 120) -> str:
    clean = _strip_markdown(content)
    first = clean.split("\n\n", 1)[0].strip()
    if len(first) > max_len:
        return first[: max_len - 3] + "..."
    return first


def _markdown_to_html(content: str) -> str:
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", content or "", flags=re.DOTALL).strip()
    if not text:
        return '<section style="font-size:16px;line-height:1.8;color:#333;"></section>'
    blocks = [block.strip() for block in re.split(r"\n{2,}", text) if block.strip()]
    html_blocks: list[str] = []
    for block in blocks:
        heading = re.match(r"^(#{1,6})\s+(.+)$", block)
        if heading:
            level = min(6, len(heading.group(1)))
            html_blocks.append(f"<h{level}>{html.escape(heading.group(2).strip())}</h{level}>")
            continue
        escaped = html.escape(_strip_inline_markdown(block)).replace("\n", "<br/>")
        html_blocks.append(f"<p>{escaped}</p>")
    return '<section style="font-size:16px;line-height:1.8;color:#333;">' + "\n".join(html_blocks) + "</section>"


def _strip_inline_markdown(text: str) -> str:
    text = re.sub(r"!\[(.*?)\]\((.*?)\)", r"\1", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    return text
