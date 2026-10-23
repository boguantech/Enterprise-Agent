"""Plain-text extraction for Word documents.

Legacy ``.doc`` used to call Windows COM (``pythoncom``), which cannot work in
the Linux content image. ``.docx`` only read paragraphs and silently dropped
table cells, so documents whose body lived in tables produced empty text.
"""
from __future__ import annotations

import io

import pytest
from docx import Document
from fastapi import HTTPException

from app.api import ai


def _docx_with_table() -> bytes:
    document = Document()
    document.add_paragraph("正文第一段")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "产品"
    table.cell(0, 1).text = "卖点"
    table.cell(1, 0).text = "澄心麦片"
    table.cell(1, 1).text = "35g 独立包装"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_extraction_includes_table_text():
    text = ai._extract_docx_text(_docx_with_table())

    assert "正文第一段" in text
    assert "澄心麦片 | 35g 独立包装" in text


def test_legacy_doc_without_converter_reports_a_stable_chinese_reason(monkeypatch):
    monkeypatch.setattr(ai.shutil, "which", lambda _name: None)

    with pytest.raises(HTTPException) as exc:
        ai._extract_legacy_doc_text(b"\xd0\xcf\x11\xe0stub")

    assert "旧版 Word" in str(exc.value.detail)


def test_legacy_format_error_is_not_masked_as_a_generic_parse_failure():
    detail = ai._localized_extract_error_detail("Failed to parse x.doc: Legacy Word .doc files are not supported")

    assert detail == "文件格式暂不支持，请转换为 PDF、DOCX、PPTX、XLSX、CSV 或 TXT 后重试。"
