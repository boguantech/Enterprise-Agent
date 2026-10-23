from __future__ import annotations

import io
import logging
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Literal

import json as json_mod

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.ai import get_ai_adapter, OpenAICompatibleAdapter, StubAIAdapter
from app.api.apps import router as apps_router
from app.api.deps import PaginationDep, get_db, require_admin_user
from app.application.account_context_service import (
    enforce_request_workspace_id,
    ensure_offer_access,
    get_request_user,
)
from app.application.knowledge_inference_service import (
    build_offer_data as _service_build_offer_data,
    friendly_llm_error as _service_friendly_llm_error,
)
from app.application.script_service import ScriptService
from app.models.kol_profile import KOLProfile
from app.models.workspace_kol_relation import WorkspaceKOLRelation
from app.schemas.common import PaginatedResponse
from app.schemas.ai import (
    ExtractTextResponse,
    InferOfferKnowledgeRequest,
    InferOfferKnowledgeResponse,
    InferredKnowledgeItem,
    KOLProfileCreate,
    KOLProfileResponse,
    KOLProfileUpdate,
    WorkspaceKOLRelationCreate,
    WorkspaceKOLRelationResponse,
    WorkspaceKOLRelationUpdate,
    ScriptWriterBatchRequest,
    ScriptWriterBatchResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["ai"])
_KOL_SEED_PATH = Path("data/seed/kols.json")


# ``GET /api/v1/ai/status`` was removed by
# ``close-content-unwired-surface-gaps``: no caller in any surface (the
# ``/settings/llm`` scene probe and ``/health`` cover the same ground).
#
# NOTE: ``OPEN_ACCESS_ALLOWLIST`` in ``app/main.py`` carried a matching
# ``("GET", "/api/v1/ai/status")`` entry; that entry is removed too, so a
# fresh no-token deployment no longer advertises the path.


def _build_offer_data(body: InferOfferKnowledgeRequest) -> dict:
    """Adapter from the WebUI request shape to the canonical offer_data
    dict used by ``OpenAICompatibleAdapter.infer_knowledge``.

    v1.2.0: the actual dict construction lives in
    ``KnowledgeInferenceService.build_offer_data`` so MCP / CLI /
    REST entry points all feed the LLM the same payload shape. This
    wrapper just translates the WebUI ``InferOfferKnowledgeRequest``
    (used by the create-wizard preview endpoints) into the keyword
    args the service helper expects.
    """
    knowledge_items = (
        [
            {"knowledge_type": k.knowledge_type, "title": k.title, "content_raw": k.content_raw}
            for k in body.existing_knowledge
        ]
        if body.existing_knowledge
        else []
    )
    return _service_build_offer_data(
        offer_name=body.name,
        offer_type=body.offer_type,
        description=body.description,
        existing_knowledge=knowledge_items,
    )


def _infer_language_from_body(body: InferOfferKnowledgeRequest) -> str:
    """KB-centric language for knowledge inference.

    AI smart update / create-wizard KB generation has no UI language
    picker — the only signal is the brief text and any existing KB. Under
    the system-wide rule (presence of ``language`` is the explicit API
    override; anything else follows the content), we intentionally pass
    ``None`` for the explicit side so a Chinese UI uploading an English
    brief still gets English KB back. ``body.language`` is just the UI
    locale, not a user pick, so we don't forward it as authoritative.
    """
    from app.libs.lang_detect import resolve_output_language

    sample_parts: list[str] = [body.name or "", body.description or ""]
    if body.existing_knowledge:
        for k in body.existing_knowledge[:15]:
            sample_parts.append((k.title or "") + " " + (k.content_raw or "")[:500])
    sample = "\n".join(p for p in sample_parts if p)
    return resolve_output_language(None, sample, caller="infer_knowledge")


def _friendly_llm_error(e: Exception, adapter) -> str:
    """Backwards-compat alias — the body moved to v1.2.0's shared
    service helper at ``app/application/knowledge_inference_service.
    friendly_llm_error`` so MCP / CLI / REST get the same Chinese-
    localised error format. Endpoints below still call this name;
    the body is one line."""
    return _service_friendly_llm_error(e, adapter)


def _suggestion_items(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _suggestion_text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _suggestion_confidence(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


_KNOWLEDGE_TYPE_ALIASES = {
    "brand": "brand",
    "audience": "audience",
    "target_audience": "audience",
    "target_audiences": "audience",
    "scenario": "scenario",
    "target_scenario": "scenario",
    "target_scenarios": "scenario",
    "pain": "pain_point",
    "pain_point": "pain_point",
    "selling_point": "selling_point",
    "selling_points": "selling_point",
    "objection": "objection",
    "objections": "objection",
    "proof": "proof",
    "proof_note": "proof",
    "evidence": "proof",
    "faq": "faq",
    "faqs": "faq",
    "general": "general",
}


def _normalise_knowledge_type(value) -> str:
    key = _suggestion_text(value).lower().replace("-", "_").replace(" ", "_")
    return _KNOWLEDGE_TYPE_ALIASES.get(key, "general")


def _build_suggestions(raw: dict) -> dict[str, list[InferredKnowledgeItem]]:
    suggestions = {}
    for raw_category, items in raw.items():
        category = _normalise_knowledge_type(raw_category)
        category_items = []
        for item in _suggestion_items(items):
            if isinstance(item, dict):
                title = _suggestion_text(item.get("title") or item.get("name"))
                content_raw = _suggestion_text(
                    item.get("content_raw") or item.get("content") or item.get("description") or title
                )
                confidence = _suggestion_confidence(item.get("confidence", 0.0))
            else:
                title = _suggestion_text(item)
                content_raw = title
                confidence = 0.0
            if not title and content_raw:
                title = content_raw[:80]
            if not title and not content_raw:
                continue
            category_items.append(
                InferredKnowledgeItem(
                    knowledge_type=category,
                    title=title,
                    content_raw=content_raw,
                    confidence=confidence,
                )
            )
        suggestions.setdefault(category, []).extend(category_items)
    return suggestions


@router.post("/infer-offer-knowledge", response_model=InferOfferKnowledgeResponse)
async def infer_offer_knowledge(body: InferOfferKnowledgeRequest, db: AsyncSession = Depends(get_db)):
    """Infer knowledge from offer info. Works for both creation (no existing) and update (with existing)."""
    offer_data = _build_offer_data(body)
    effective_lang = _infer_language_from_body(body)

    adapter = await get_ai_adapter(db, scene_key="knowledge")
    if isinstance(adapter, StubAIAdapter):
        raise HTTPException(
            status_code=503,
            detail="NO_LLM_CONFIGURED",
        )
    try:
        raw = await adapter.infer_knowledge(offer_data, effective_lang)
    except Exception as e:
        desc_len = len(body.description or "")
        logger.error(
            "infer-offer-knowledge failed | name=%s type=%s desc_len=%d lang=%s | %s",
            body.name, body.offer_type, desc_len, effective_lang, e,
            exc_info=True,
        )
        raise HTTPException(status_code=502, detail=_friendly_llm_error(e, adapter))

    if not raw:
        logger.error("infer-offer-knowledge returned empty | name=%s type=%s desc_len=%d lang=%s",
                      body.name, body.offer_type, len(body.description or ""), effective_lang)
        raise HTTPException(status_code=502, detail="LLM returned empty response")

    # Extract description generated by LLM (if present), remove from raw before building suggestions
    description = raw.pop("description", None) if isinstance(raw, dict) else None

    return InferOfferKnowledgeResponse(
        offer_name=body.name,
        description=description,
        suggestions=_build_suggestions(raw),
    )


@router.post("/infer-offer-knowledge-stream")
async def infer_offer_knowledge_stream(body: InferOfferKnowledgeRequest, db: AsyncSession = Depends(get_db)):
    """Streaming version: sends SSE events with thinking text, then final result."""
    offer_data = _build_offer_data(body)
    effective_lang = _infer_language_from_body(body)

    adapter = await get_ai_adapter(db, scene_key="knowledge")
    if isinstance(adapter, StubAIAdapter):
        raise HTTPException(status_code=503, detail="NO_LLM_CONFIGURED")
    if not isinstance(adapter, OpenAICompatibleAdapter):
        raise HTTPException(status_code=501, detail="Streaming not supported for this adapter")

    async def event_stream():
        try:
            async for event_type, data in adapter.infer_knowledge_stream(offer_data, effective_lang):
                if event_type == "thinking":
                    yield f"data: {json_mod.dumps({'type': 'thinking', 'text': data}, ensure_ascii=False)}\n\n"
                elif event_type == "error":
                    yield f"data: {json_mod.dumps({'type': 'error', 'detail': data}, ensure_ascii=False)}\n\n"
                elif event_type == "result":
                    description = data.pop("description", None) if isinstance(data, dict) else None
                    suggestions = {
                        cat: [item.model_dump() for item in items]
                        for cat, items in _build_suggestions(data).items()
                    }
                    result = {
                        "type": "result",
                        "offer_name": body.name,
                        "description": description,
                        "suggestions": suggestions,
                    }
                    yield f"data: {json_mod.dumps(result, ensure_ascii=False)}\n\n"
        except Exception as e:
            logger.error("infer-offer-knowledge-stream failed | name=%s | %s", body.name, e, exc_info=True)
            yield f"data: {json_mod.dumps({'type': 'error', 'detail': _friendly_llm_error(e, adapter)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


def _extract_pdf_text_layer(content: bytes) -> str:
    from PyPDF2 import PdfReader
    reader = PdfReader(io.BytesIO(content))
    parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text)
    return "\n".join(parts)


def _extract_pdf_ocr_text(content: bytes, *, max_pages: int = 50, dpi: int = 200) -> str:
    """OCR PDF page images when optional OCR dependencies are available."""
    try:
        from pdf2image import convert_from_bytes
        import pytesseract
    except Exception as e:
        logger.info("PDF OCR dependencies unavailable, using text layer only: %s", e)
        return ""

    try:
        images = convert_from_bytes(
            content,
            dpi=dpi,
            first_page=1,
            last_page=max_pages,
        )
    except Exception as e:
        logger.warning("PDF rasterization for OCR failed: %s", e)
        return ""

    parts: list[str] = []
    for idx, image in enumerate(images, 1):
        try:
            text = pytesseract.image_to_string(image, lang="chi_sim+eng").strip()
        except Exception as e:
            logger.warning("PDF OCR failed on page %d: %s", idx, e)
            continue
        if text:
            parts.append(f"[OCR page {idx}]\n{text}")
    return "\n\n".join(parts)


def _merge_pdf_text_sources(text_layer: str, ocr_text: str) -> str:
    sources = [s.strip() for s in (text_layer, ocr_text) if s and s.strip()]
    if not sources:
        return ""
    sources.sort(key=len, reverse=True)
    seen: set[str] = set()
    merged_lines: list[str] = []
    for source in sources:
        for line in source.splitlines():
            key = " ".join(line.split())
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            merged_lines.append(line)
        if merged_lines and merged_lines[-1].strip():
            merged_lines.append("")
    return "\n".join(merged_lines).strip()


def _extract_pdf_text(content: bytes) -> str:
    text_layer = ""
    try:
        text_layer = _extract_pdf_text_layer(content)
    except Exception as e:
        logger.warning("PDF text-layer extraction failed; continuing with OCR: %s", e)
    ocr_text = _extract_pdf_ocr_text(content)
    return _merge_pdf_text_sources(text_layer, ocr_text)


def _strip_jina_metadata(text: str) -> str:
    """Strip Jina Reader's own metadata + warning lines. Leave content
    as-is — LLM handles markdown fine.

    Jina prepends ``Title:`` / ``URL Source:`` / ``Published Time:`` /
    ``Markdown Content:`` lines, and on JS-rendered SPAs it also leaks
    ``Warning: This page contains iframe...`` / ``Warning: This is a
    cached snapshot...`` etc. Both are diagnostic noise that should not
    reach the LLM as if they were product copy.
    """
    import re
    text = re.sub(r"^(Title|URL Source|Published Time|Markdown Content):.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^Warning:.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _harvest_structured_metadata(raw_html: str) -> str:
    """Pull JSON-LD product/SoftwareApplication blocks + nav anchor text out
    of raw HTML before any stripping passes destroy them.

    Why this matters: product sites embed an authoritative "what this is"
    summary in ``<script type="application/ld+json">`` (schema.org
    SoftwareApplication / Product / Service). It enumerates the actual
    feature list, price, OS support, and category — exactly the fields
    our infer-knowledge prompt needs but normally has to guess from
    marketing copy. The previous ``_extract_url_text`` flow killed this
    in two places (Jina Reader's plain-text view drops scripts; the
    direct-fetch fallback explicitly strips ``<script>``), so an LLM
    looking at PrivacyCrop's homepage saw "Privacy Blur" hero copy and
    confidently summarised the whole product as "screenshot redaction"
    — missing the 6 other features the JSON-LD listed by name.

    Returns a labelled prefix block (or empty string if nothing useful
    was found). Callers prepend this to whatever the page-text extractor
    yields, so the LLM sees the structured metadata first.
    """
    import json as _json
    import re as _re
    if not raw_html:
        return ""

    sections: list[str] = []

    # 1) JSON-LD product-ish blocks — schema.org gives canonical product data
    try:
        ld_pattern = _re.compile(
            r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>([\s\S]*?)</script>',
            _re.IGNORECASE,
        )
        relevant_types = {"SoftwareApplication", "Product", "Service", "WebApplication", "MobileApplication"}
        for m in ld_pattern.finditer(raw_html):
            blob = m.group(1).strip()
            if not blob:
                continue
            try:
                data = _json.loads(blob)
            except _json.JSONDecodeError:
                continue
            # @graph wraps multi-entity payloads
            entities = data.get("@graph") if isinstance(data, dict) and "@graph" in data else (
                data if isinstance(data, list) else [data]
            )
            for ent in entities or []:
                if not isinstance(ent, dict):
                    continue
                t = ent.get("@type")
                if isinstance(t, list):
                    matched = any(x in relevant_types for x in t)
                else:
                    matched = t in relevant_types
                if not matched:
                    continue
                # Trim to the high-signal fields the LLM actually needs.
                trimmed = {
                    k: ent.get(k) for k in
                    ("@type", "name", "description", "applicationCategory",
                     "operatingSystem", "browserRequirements", "featureList",
                     "offers", "category")
                    if ent.get(k) is not None
                }
                sections.append(_json.dumps(trimmed, ensure_ascii=False, indent=2))
    except Exception:
        pass

    # 2) Top-level <nav> anchor text — the sidebar / header navigation
    # usually IS the product's feature list, written by the site owner.
    # Pulling these as a flat list complements the JSON-LD when the
    # latter is missing or sparse.
    try:
        nav_pattern = _re.compile(r"<nav[^>]*>([\s\S]*?)</nav>", _re.IGNORECASE)
        anchor_pattern = _re.compile(r"<a[^>]*>([\s\S]*?)</a>", _re.IGNORECASE)
        tag_pattern = _re.compile(r"<[^>]+>")
        nav_items: list[str] = []
        # Cap at first 3 <nav> blocks; large sites have multi-level nav.
        nav_blocks = list(nav_pattern.finditer(raw_html))[:3]
        for nav_match in nav_blocks:
            for a_match in anchor_pattern.finditer(nav_match.group(1)):
                text = tag_pattern.sub(" ", a_match.group(1))
                text = " ".join(text.split())
                if text and 1 < len(text) <= 60 and text not in nav_items:
                    nav_items.append(text)
        if nav_items:
            sections.append("Navigation items:\n  - " + "\n  - ".join(nav_items[:30]))
    except Exception:
        pass

    if not sections:
        return ""
    body = "\n\n".join(sections)
    return f"[STRUCTURED PRODUCT METADATA — extracted from page schema/nav, treat as authoritative]\n{body}\n\n[/STRUCTURED PRODUCT METADATA]\n\n"


async def _extract_url_text(url: str) -> str:
    """Extract text from a URL using Jina Reader (handles JS-rendered SPA pages).

    Now also harvests JSON-LD ``SoftwareApplication`` / ``Product`` blocks
    and nav-anchor text from the raw HTML and prepends them as a labelled
    "[STRUCTURED PRODUCT METADATA]" prefix. This survives even when Jina
    Reader's plain-text view drops the original script tags. Without it
    the LLM only sees marketing hero copy and confidently mis-classifies
    multi-feature products by their loudest hero section.
    """
    import re

    # Fetch raw HTML once up front so we can both harvest structured
    # metadata AND fall back to it if Jina is unavailable.
    raw_html = ""
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; OpenLucid)"})
            resp.raise_for_status()
            raw_html = resp.text
    except Exception:
        raw_html = ""
    metadata_prefix = _harvest_structured_metadata(raw_html)

    # Jina Reader does the heavy lifting (JS-render + content extraction).
    # Headers we add (per https://jina.ai/reader docs):
    #   X-Return-Format: markdown  — structured output instead of raw text
    #     dump; preserves headings/lists so downstream LLM can read hierarchy
    #   X-Retain-Images: none      — drop ![alt](url) markdown image refs;
    #     OpenLucid's KB inference uses text only, image links are noise
    #
    # NOT setting X-Remove-Selector. Tried it (nav/footer/aside/[role=*]
    # to drop boilerplate); it cleaned ~17% off privacycrop.com but
    # *destroyed* chanjing.cc — chanjing wraps real product features in
    # ``<nav>`` and ``[role=navigation]``-style landmarks, so our generic
    # boilerplate selector sliced into the actual content. Trusting Jina's
    # default extraction is safer than imposing our own structural
    # heuristic across heterogeneous sites.
    jina_url = f"https://r.jina.ai/{url}"
    jina_headers = {
        "Accept": "text/plain",
        "X-Return-Format": "markdown",
        "X-Retain-Images": "none",
    }
    jina_error = None
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=45) as client:
            resp = await client.get(jina_url, headers=jina_headers)
            resp.raise_for_status()
            text = _strip_jina_metadata(resp.text)
            # Quality threshold mirrors the fallback path's: under 200
            # chars usually means Jina hit a JS-only SPA and could only
            # extract the <title>. Letting that through would feed the
            # KB-inference LLM ~30 chars of nothing and produce shallow
            # output. Fall through to the raw-HTML fallback (which often
            # at least has marketing copy in the initial HTML payload),
            # and if THAT also comes up dry, raise the existing "please
            # paste content directly" message.
            if text and len(text) >= 200:
                return metadata_prefix + text
            logger.info(
                "Jina returned thin content for %s (%d chars after strip) — trying direct-fetch fallback",
                url, len(text),
            )
    except Exception as e:
        jina_error = str(e)
        logger.warning("Jina Reader failed for %s: %s, falling back to direct fetch", url, jina_error)

    # Fallback: direct fetch + strip tags. Reuse the raw HTML we already
    # pulled to avoid a second network round-trip.
    if not raw_html:
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                raw_html = resp.content.decode("utf-8", errors="ignore")
        except Exception as e:
            raise HTTPException(400, f"Unable to access URL: {e}")

    text = re.sub(r"<script[^>]*>[\s\S]*?</script>", "", raw_html)
    text = re.sub(r"<style[^>]*>[\s\S]*?</style>", "", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    # If extracted text is too short, the page likely requires JS rendering
    # and direct fetch only got an empty shell. Fail with a clear message.
    if len(text) < 200:
        raise HTTPException(
            400,
            "This page returned very little text content — it likely requires "
            "JavaScript to render. Please copy and paste the page content directly.",
        )

    # Detect code/script noise in extracted text (SPA frameworks leak inline JS)
    noise_chars = sum(1 for c in text if c in '{}();=>')
    noise_ratio = noise_chars / len(text) if text else 0
    if noise_ratio > 0.03:
        logger.warning("URL text has high code noise (%.1f%%): %s", noise_ratio * 100, url)
        raise HTTPException(
            400,
            "The extracted page content contains too much script/code noise — "
            "this site likely requires JavaScript to render properly. "
            "Please copy and paste the page content directly.",
        )

    return metadata_prefix + text


def _extract_docx_text(content: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(content))
    lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def _extract_legacy_doc_text(content: bytes) -> str:
    """Extract plain text from a legacy Word ``.doc`` on Linux.

    Prefer ``catdoc`` (understands the Word 97 Unicode stream and writes
    UTF-8), then ``antiword``. Both are small CLI packages installed in the
    content image; neither preserves layout or images, which is all this
    endpoint promises.
    """
    catdoc = shutil.which("catdoc")
    antiword = shutil.which("antiword")
    if not catdoc and not antiword:
        raise HTTPException(400, "旧版 Word 文档解析组件不可用，请另存为 DOCX 后重试。")

    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "source.doc"
        source.write_bytes(content)
        attempts: list[str] = []
        if catdoc:
            result = subprocess.run(
                [catdoc, "-d", "utf-8", str(source)], capture_output=True, check=False
            )
            text = result.stdout.decode("utf-8", errors="ignore").strip()
            if result.returncode == 0 and text:
                return text
            attempts.append(result.stderr.decode("utf-8", errors="ignore")[:200])
        if antiword:
            result = subprocess.run(
                [antiword, "-m", "UTF-8.txt", str(source)], capture_output=True, check=False
            )
            text = result.stdout.decode("utf-8", errors="ignore").strip()
            if result.returncode == 0 and text:
                return text
            attempts.append(result.stderr.decode("utf-8", errors="ignore")[:200])
        detail = "；".join(item for item in attempts if item) or "未提取到正文"
        raise HTTPException(400, f"旧版 Word 文档解析失败：{detail}")


def _extract_pptx_text(content: bytes) -> str:
    from pptx import Presentation
    prs = Presentation(io.BytesIO(content))
    lines = []
    for i, slide in enumerate(prs.slides, 1):
        slide_lines = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = "".join(r.text for r in para.runs).strip()
                    if t:
                        slide_lines.append(t)
            elif shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        slide_lines.append(" | ".join(cells))
        if slide_lines:
            lines.append(f"[Slide {i}]")
            lines.extend(slide_lines)
    return "\n".join(lines)


def _extract_excel_text(content: bytes) -> str:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    lines = []
    for sheet in wb.worksheets:
        if len(wb.worksheets) > 1:
            lines.append(f"[{sheet.title}]")
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c).strip() for c in row if c is not None]
            if cells:
                lines.append("\t".join(cells))
    wb.close()
    return "\n".join(lines)


def _legacy_office_format_detail(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower()
    mapping = {
        "doc": "Word .doc",
        "ppt": "PowerPoint .ppt",
        "xls": "Excel .xls",
    }
    label = mapping.get(ext, f".{ext}")
    modern = {
        "doc": ".docx",
        "ppt": ".pptx",
        "xls": ".xlsx",
    }.get(ext, "a modern Office format")
    return (
        f"Legacy {label} files are not supported. "
        f"Please resave the file as {modern} and upload it again."
    )


def _raise_parse_failed(filename: str, detail: str) -> None:
    raise HTTPException(400, f"Failed to parse {filename}: {detail}")


_MAX_UPLOAD_BYTES = 300 * 1024 * 1024  # 300 MB

# Extraction output caps. Tuned to comfortably fit the LLM's attention
# budget for a single KB-inference call while leaving headroom for the
# system prompt and existing-knowledge context.
#
# Rationale:
#   - 50k chars ≈ 25k tokens of input. claude-opus processes it in
#     ~15-25s and costs ~$0.12 at current prices; trivially fits any
#     modern context window.
#   - URLs tend to be single-page marketing copy — 10k is almost always
#     enough and Jina Reader has already stripped the chrome.
#   - Files (briefs, decks, whitepapers) are the variable-size source;
#     50k lets a 100-slide deck through after deduping, but caps
#     pathological uploads before they tank latency/cost/quality.
_EXTRACT_CAP_FILE = 50_000
_EXTRACT_CAP_URL = 10_000


async def _ensure_seed_kol_profiles(db: AsyncSession) -> None:
    total = (await db.execute(select(func.count()).select_from(KOLProfile))).scalar_one()
    if total > 0 or not _KOL_SEED_PATH.exists():
        return

    payload = json_mod.loads(_KOL_SEED_PATH.read_text(encoding="utf-8"))
    profiles = payload.get("kol_profiles") or []
    if not isinstance(profiles, list) or not profiles:
        return

    db.add_all([KOLProfile(**item) for item in profiles if isinstance(item, dict)])
    await db.flush()
    logger.info("Seeded %d KOL profiles from %s", len(profiles), _KOL_SEED_PATH)


def _normalize_extracted(text: str, max_chars: int) -> str:
    """Deduplicate exact-match lines and cap total length.

    Two low-cost cleanups that together kill the dominant sources of
    repetition in real-world source material:

    1. PPT decks repeat master slides (footer, page number, disclaimers,
       branding strap-lines) on every slide. Extracting every text frame
       verbatim produces N copies of the same 3-10 lines. Exact-match
       line dedup removes them while preserving the first occurrence so
       content order / `[Slide N]` markers stay intact.
    2. PDFs inherit the same footer/header repetition.
    3. URL fallback extracts nav/footer/cookie-banner links repeatedly
       from multi-column layouts — same pattern, same fix.

    We preserve single blank lines (they anchor section boundaries for
    the LLM), collapse runs of 3+ blank lines to a single break, and
    hard-cap at ``max_chars`` so pathologically large inputs can't
    blow up prompt length / LLM latency / cost.
    """
    seen: set[str] = set()
    lines: list[str] = []
    for line in text.splitlines():
        key = line.strip()
        if not key:
            # Keep blank lines — they carry paragraph structure. Collapse
            # runs later.
            lines.append("")
            continue
        if key in seen:
            continue
        seen.add(key)
        lines.append(line)

    out = "\n".join(lines)
    # Collapse 3+ consecutive newlines down to exactly 2 (one blank line).
    import re
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    return out[:max_chars]


async def extract_text_from_source(
    *,
    file: UploadFile | None,
    url: str | None,
    context_label: str = "extract-text",
) -> tuple[str, str, str | None]:
    """Shared helper: normalize a file-or-URL input into clean text.

    Both ``/ai/extract-text`` and ``/brandkits/{id}/extract-profile``
    consume the exact same set of input formats through the exact same
    pipeline — this helper is the single source of truth so they can't
    drift. (Historic drift caused PPTX to silently break on the brandkit
    path while working on the KB path.)

    Returns ``(normalized_text, source, filename)`` where ``source`` is
    ``"file"`` or ``"url"``. Raises ``HTTPException`` on unsupported
    format, oversized upload, empty result, or when neither input was
    provided.

    Applies ``_normalize_extracted`` (line dedup + length cap) before
    returning. ``context_label`` is only used in the log line.
    """
    if file and file.filename:
        declared = getattr(file, "size", None)
        if declared is not None and declared > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                413,
                f"File too large: {declared / 1024 / 1024:.1f} MB. Maximum 300 MB.",
            )
        content = await file.read()
        if len(content) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                413,
                f"File too large: {len(content) / 1024 / 1024:.1f} MB. Maximum 300 MB.",
            )
        filename = file.filename.lower()

        try:
            if filename.endswith(".pdf"):
                text = _extract_pdf_text(content)
            elif filename.endswith(".docx"):
                text = _extract_docx_text(content)
            elif filename.endswith(".doc"):
                text = _extract_legacy_doc_text(content)
            elif filename.endswith(".xlsx"):
                text = _extract_excel_text(content)
            elif filename.endswith(".xls"):
                raise HTTPException(400, _legacy_office_format_detail(file.filename))
            elif filename.endswith(".pptx"):
                text = _extract_pptx_text(content)
            elif filename.endswith(".ppt"):
                raise HTTPException(400, _legacy_office_format_detail(file.filename))
            elif filename.endswith((".txt", ".csv", ".md")):
                text = content.decode("utf-8", errors="ignore")
            else:
                raise HTTPException(
                    400,
                    f"Unsupported file format: {file.filename}. Supported: PDF, DOC, DOCX, PPTX, XLSX, CSV, TXT, MD",
                )
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("%s | parse failed for %s: %s", context_label, file.filename, e, exc_info=True)
            if filename.endswith(".pdf"):
                _raise_parse_failed(file.filename, "the PDF may be image-only or malformed")
            _raise_parse_failed(file.filename, "the file may be malformed or saved in an unsupported variant")

        if not text.strip():
            if filename.endswith(".pdf"):
                raise HTTPException(
                    400,
                    "Failed to extract text from the PDF. The file may be image-only; please OCR it first or paste the text directly.",
                )
            raise HTTPException(400, "Failed to extract text content from the file")

        raw_len = len(text)
        normalized = _normalize_extracted(text, max_chars=_EXTRACT_CAP_FILE)
        logger.info(
            "%s | file=%s raw=%d normalized=%d (dedup+cap=%.1f%%)",
            context_label, file.filename, raw_len, len(normalized),
            100 * (1 - len(normalized) / raw_len) if raw_len else 0,
        )
        return normalized, "file", file.filename

    if url:
        # Normalize: users routinely paste ``privacycrop.com`` or
        # ``www.privacycrop.com`` without a scheme. Prepend ``https://`` so
        # httpx accepts the URL; if the host doesn't resolve the user will
        # get a real DNS error instead of the confusing "missing protocol"
        # message. Protocol-relative URLs (``//host/path``) keep their path.
        import re as _re_url
        url = url.strip()
        if url.startswith("//"):
            url = "https:" + url
        elif not _re_url.match(r"^https?://", url, _re_url.IGNORECASE):
            url = "https://" + url
        lowered = url.lower()
        if lowered.endswith((".pdf", ".docx", ".doc")):
            try:
                async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
                    resp = await client.get(url)
                    resp.raise_for_status()
            except Exception as e:
                raise HTTPException(400, f"Unable to access URL: {e}")

            try:
                if lowered.endswith(".pdf"):
                    text = _extract_pdf_text(resp.content)
                elif lowered.endswith(".doc"):
                    text = _extract_legacy_doc_text(resp.content)
                else:
                    text = _extract_docx_text(resp.content)
            except HTTPException:
                raise
            except Exception as e:
                logger.warning("%s | remote document parse failed for %s: %s", context_label, url, e, exc_info=True)
                if lowered.endswith(".pdf"):
                    raise HTTPException(400, "Failed to extract text from the PDF URL. The file may be image-only or malformed.")
                raise HTTPException(400, "Failed to parse the remote document. Please download it, convert it to DOCX if needed, and upload again.")
        else:
            text = await _extract_url_text(url)

        if not text.strip():
            raise HTTPException(400, "Failed to extract text content from the URL")

        raw_len = len(text)
        normalized = _normalize_extracted(text, max_chars=_EXTRACT_CAP_URL)
        logger.info(
            "%s | url=%s raw=%d normalized=%d (dedup+cap=%.1f%%)",
            context_label, url[:80], raw_len, len(normalized),
            100 * (1 - len(normalized) / raw_len) if raw_len else 0,
        )
        return normalized, "url", None

    raise HTTPException(400, "Please provide a file or URL")


class PromptOptimizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class PromptOptimizeResponse(BaseModel):
    text: str


@router.post("/optimize-prompt", response_model=PromptOptimizeResponse)
async def optimize_prompt(payload: PromptOptimizeRequest, db: AsyncSession = Depends(get_db)):
    adapter = await get_ai_adapter(db, scene_key="assistant", model_type="text_llm")
    optimized = await adapter.complete(
        "你是提示词编辑器。只返回优化后的提示词正文，不加解释。",
        payload.text,
        max_tokens=1200,
        temperature=0.2,
    )
    if not optimized.strip():
        raise HTTPException(502, "提示词优化没有返回内容。")
    return PromptOptimizeResponse(text=optimized.strip())


def _localized_extract_error_detail(detail: object) -> str:
    """Project parser/network failures into stable user-facing Chinese copy."""
    text = str(detail or "").strip()
    lowered = text.lower()
    if "javascript" in lowered or "very little text" in lowered or "script/code noise" in lowered:
        return "页面内容无法直接提取，可能需要脚本渲染。请复制正文后重试。"
    if "unable to access url" in lowered or "network" in lowered or "timeout" in lowered:
        return "暂时无法访问该链接，请检查地址后重试。"
    if "旧版 word" in lowered or "旧版word" in lowered:
        return "旧版 Word 文档解析失败，请另存为 DOCX 后重试。"
    if "unsupported file format" in lowered or "legacy" in lowered:
        return "文件格式暂不支持，请转换为 PDF、DOCX、PPTX、XLSX、CSV 或 TXT 后重试。"
    if "parse" in lowered or "malformed" in lowered or "extract text" in lowered:
        return "文档解析失败，请转换为受支持格式后重试。"
    if "file too large" in lowered:
        return "文件过大，请压缩到 300 MB 以内后重试。"
    if "provide a file or url" in lowered:
        return "请上传文件或填写链接后重试。"
    return "内容解析失败，请检查输入后重试。"


@router.post("/extract-text", response_model=ExtractTextResponse)
async def extract_text(
    file: UploadFile | None = File(None),
    url: str | None = Form(None),
):
    """Extract text from a PDF/Word/PowerPoint/Excel file or a URL."""
    try:
        text, source, filename = await extract_text_from_source(
            file=file, url=url, context_label="extract-text",
        )
    except HTTPException as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=_localized_extract_error_detail(exc.detail),
        ) from exc
    return ExtractTextResponse(text=text, source=source, filename=filename)


# The non-streaming batch twins were removed by
# ``close-content-unwired-surface-gaps``: each was registered under BOTH
# prefixes (``/apps/script-writer`` and ``/ai/script-writer`` via the
# ``apps_router`` + ``router`` double decorator) and no surface (frontend,
# MCP, CLI, tests) called either the non-streaming or the ``/ai`` variant.
# The streaming twin below stays and is the single remaining batch path.
# ``ScriptWriterBatchRequest`` / ``ScriptWriterBatchResponse`` /
# ``ScriptService`` are still used by it, so their imports stay.


@apps_router.post("/script-writer/generate-multi/stream")
@router.post("/script-writer/generate/stream")
async def script_writer_generate_stream(
    data: ScriptWriterBatchRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_offer_access(db, request, data.offer_id)
    if not data.save_creation:
        raise HTTPException(status_code=400, detail="A2 batch generation requires save_creation=true")
    svc = ScriptService(db)
    return StreamingResponse(
        svc.generate_versions_stream(data),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _apply_kol_profile_filters(
    stmt,
    count_stmt,
    *,
    platform: str | None,
    niche: str | None,
    q: str | None,
    active_only: bool,
    activity: Literal["active", "inactive", "all"] | None,
):
    if platform:
        stmt = stmt.where(KOLProfile.platform == platform)
        count_stmt = count_stmt.where(KOLProfile.platform == platform)
    if niche:
        stmt = stmt.where(KOLProfile.niche == niche)
        count_stmt = count_stmt.where(KOLProfile.niche == niche)

    if activity == "active" or (activity is None and active_only):
        stmt = stmt.where(KOLProfile.is_active.is_(True))
        count_stmt = count_stmt.where(KOLProfile.is_active.is_(True))
    elif activity == "inactive":
        stmt = stmt.where(KOLProfile.is_active.is_(False))
        count_stmt = count_stmt.where(KOLProfile.is_active.is_(False))

    if q:
        pattern = f"%{q}%"
        clause = or_(
            KOLProfile.display_name.ilike(pattern),
            KOLProfile.handle.ilike(pattern),
            KOLProfile.niche.ilike(pattern),
        )
        stmt = stmt.where(clause)
        count_stmt = count_stmt.where(clause)
    return stmt, count_stmt


async def _flush_kol_write(
    db: AsyncSession,
    *,
    conflict_detail: str,
) -> None:
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail=conflict_detail) from exc


@router.get("/kol-profiles", response_model=PaginatedResponse[KOLProfileResponse])
async def list_kol_profiles(
    pagination: PaginationDep,
    request: Request,
    platform: str | None = Query(None),
    niche: str | None = Query(None),
    q: str | None = Query(None),
    active_only: bool = Query(True),
    activity: Literal["active", "inactive", "all"] | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    if await get_request_user(db, request) is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    await _ensure_seed_kol_profiles(db)

    stmt = select(KOLProfile)
    count_stmt = select(func.count()).select_from(KOLProfile)
    stmt, count_stmt = _apply_kol_profile_filters(
        stmt,
        count_stmt,
        platform=platform,
        niche=niche,
        q=q,
        active_only=active_only,
        activity=activity,
    )

    total = (await db.execute(count_stmt)).scalar_one()
    offset = (pagination["page"] - 1) * pagination["page_size"]
    rows = (
        await db.execute(
            stmt.order_by(KOLProfile.platform.asc(), KOLProfile.follower_count.desc().nullslast())
            .offset(offset)
            .limit(pagination["page_size"])
        )
    ).scalars().all()
    return PaginatedResponse(items=list(rows), total=total, **pagination)


@router.get("/kol-profiles/{kol_profile_id}", response_model=KOLProfileResponse)
async def get_kol_profile(
    kol_profile_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if await get_request_user(db, request) is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    profile = await db.get(KOLProfile, kol_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="KOL profile not found")
    return profile


@router.post("/kol-profiles", response_model=KOLProfileResponse, status_code=201)
async def create_kol_profile(
    data: KOLProfileCreate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    profile = KOLProfile(**data.model_dump())
    db.add(profile)
    await _flush_kol_write(db, conflict_detail="KOL profile already exists")
    await db.refresh(profile)
    return profile


@router.patch("/kol-profiles/{kol_profile_id}", response_model=KOLProfileResponse)
async def update_kol_profile(
    kol_profile_id: uuid.UUID,
    data: KOLProfileUpdate,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    profile = await db.get(KOLProfile, kol_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="KOL profile not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)
    await _flush_kol_write(db, conflict_detail="KOL profile already exists")
    await db.refresh(profile)
    return profile


@router.delete("/kol-profiles/{kol_profile_id}", status_code=204)
async def delete_kol_profile(
    kol_profile_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_admin_user),
):
    profile = await db.get(KOLProfile, kol_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="KOL profile not found")
    await db.delete(profile)
    await db.flush()


@router.get("/workspace-kol-relations", response_model=PaginatedResponse[WorkspaceKOLRelationResponse])
async def list_workspace_kol_relations(
    pagination: PaginationDep,
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    kol_profile_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await enforce_request_workspace_id(db, request, workspace_id)

    stmt = select(WorkspaceKOLRelation)
    count_stmt = select(func.count()).select_from(WorkspaceKOLRelation)
    if workspace_id:
        stmt = stmt.where(WorkspaceKOLRelation.workspace_id == workspace_id)
        count_stmt = count_stmt.where(WorkspaceKOLRelation.workspace_id == workspace_id)
    if status:
        stmt = stmt.where(WorkspaceKOLRelation.status == status)
        count_stmt = count_stmt.where(WorkspaceKOLRelation.status == status)
    if kol_profile_id:
        stmt = stmt.where(WorkspaceKOLRelation.kol_profile_id == kol_profile_id)
        count_stmt = count_stmt.where(WorkspaceKOLRelation.kol_profile_id == kol_profile_id)

    total = (await db.execute(count_stmt)).scalar_one()
    offset = (pagination["page"] - 1) * pagination["page_size"]
    rows = (
        await db.execute(
            stmt.order_by(
                WorkspaceKOLRelation.is_preferred.desc(),
                WorkspaceKOLRelation.updated_at.desc(),
            )
            .offset(offset)
            .limit(pagination["page_size"])
        )
    ).scalars().all()
    return PaginatedResponse(items=list(rows), total=total, **pagination)


@router.get("/workspace-kol-relations/{relation_id}", response_model=WorkspaceKOLRelationResponse)
async def get_workspace_kol_relation(
    relation_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    relation = await db.get(WorkspaceKOLRelation, relation_id)
    if relation is None:
        raise HTTPException(status_code=404, detail="Workspace-KOL relation not found")
    await enforce_request_workspace_id(db, request, relation.workspace_id)
    return relation


@router.post("/workspace-kol-relations", response_model=WorkspaceKOLRelationResponse, status_code=201)
async def create_workspace_kol_relation(
    data: WorkspaceKOLRelationCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await enforce_request_workspace_id(db, request, data.workspace_id)
    profile = await db.get(KOLProfile, data.kol_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="KOL profile not found")
    relation = WorkspaceKOLRelation(
        **data.model_copy(update={"workspace_id": workspace_id or data.workspace_id}).model_dump()
    )
    db.add(relation)
    await _flush_kol_write(db, conflict_detail="Workspace-KOL relation already exists")
    await db.refresh(relation)
    return relation


@router.patch("/workspace-kol-relations/{relation_id}", response_model=WorkspaceKOLRelationResponse)
async def update_workspace_kol_relation(
    relation_id: uuid.UUID,
    data: WorkspaceKOLRelationUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    relation = await db.get(WorkspaceKOLRelation, relation_id)
    if relation is None:
        raise HTTPException(status_code=404, detail="Workspace-KOL relation not found")
    await enforce_request_workspace_id(db, request, relation.workspace_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(relation, key, value)
    await _flush_kol_write(db, conflict_detail="Workspace-KOL relation already exists")
    await db.refresh(relation)
    return relation


@router.delete("/workspace-kol-relations/{relation_id}", status_code=204)
async def delete_workspace_kol_relation(
    relation_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    relation = await db.get(WorkspaceKOLRelation, relation_id)
    if relation is None:
        raise HTTPException(status_code=404, detail="Workspace-KOL relation not found")
    await enforce_request_workspace_id(db, request, relation.workspace_id)
    await db.delete(relation)
    await db.flush()


