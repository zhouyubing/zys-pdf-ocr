"""
PDF OCR Skill Scripts Package
"""

import re as _re
from pathlib import Path as _Path

from .pdf_ocr_processor import PDFOCRProcessor

__all__ = ['PDFOCRProcessor']


def _skill_version() -> str:
    """版本号单一来源：读 SKILL.md frontmatter 的 version 字段"""
    try:
        p = _Path(__file__).resolve().parent.parent / "SKILL.md"
        m = _re.search(r"^version:\s*(\S+)", p.read_text(encoding="utf-8"), _re.M)
        return m.group(1).strip() if m else "unknown"
    except Exception:
        return "unknown"


__version__ = _skill_version()
