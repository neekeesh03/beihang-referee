"""Make figures and tables of a PDF available to a reviewer (no model).

Text extraction drops figures and mangles tables, so a reviewing AI otherwise
never sees the evidence most claims rest on. This module (PyMuPDF):
- finds figure and table captions (Fig./Figure/Extended Data Fig./Table/TABLE),
- renders each page that carries a figure to a PNG so a multimodal assistant
  can open it,
- extracts tables as Markdown when the PDF has ruled tables, and otherwise
  returns the raw text that follows the caption.

It does not interpret figures. The user's own multimodal AI does the looking;
Referee tells it exactly where to look and keeps the captions with the image.
Optional dependency: pip install pymupdf
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

_FIG = re.compile(r"(?m)^\s*((?:Extended Data )?Fig(?:ure)?\.?\s*S?\d+[A-Za-z]?\s*[.:|\-]?\s*(?:\n\s*)?[^\n]{8,160})")
_TAB = re.compile(r"(?m)^\s*((?:Extended Data )?(?:TABLE|Table)\s+[IVXLC\d]+[A-Za-z]?\s*[.:|\-]?\s*(?:\n\s*)?[^\n]{0,140})")


def _out_dir(pdf_path: str, out_dir: str | None) -> Path:
    if out_dir:
        p = Path(out_dir)
    else:
        base = Path(os.environ.get("REFEREE_HOME") or (Path.home() / ".referee")) / "visuals"
        p = base / hashlib.sha256(str(Path(pdf_path).resolve()).encode()).hexdigest()[:12]
    p.mkdir(parents=True, exist_ok=True)
    return p


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def extract_visuals(pdf_path: str, out_dir: str | None = None, dpi: int = 100, max_pages: int = 12) -> dict[str, Any]:
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf  # older PyMuPDF
        except ImportError:
            return {"status": "unavailable", "note": "Install the optional dependency: pip install pymupdf"}
    doc = pymupdf.open(pdf_path)
    out = _out_dir(pdf_path, out_dir)
    figures: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    pages: dict[int, dict[str, Any]] = {}
    for pno, page in enumerate(doc, 1):
        text = page.get_text()
        caps = [_clean(m.group(1)) for m in _FIG.finditer(text)]
        tcaps = [(m.start(), _clean(m.group(1))) for m in _TAB.finditer(text)]
        for c in caps:
            figures.append({"page": pno, "caption": c[:300]})
        # ruled tables -> markdown
        found_md = []
        try:
            for tb in page.find_tables().tables:
                md = tb.to_markdown()
                if md and len(md) > 40:
                    found_md.append(md)
        except Exception:
            pass
        for i, (pos, cap) in enumerate(tcaps):
            following = text[pos:]
            nxt = _TAB.search(following, 1)
            raw = following[: nxt.start()] if nxt else following
            raw = raw.strip()[:2500]
            tables.append({"page": pno, "caption": cap[:300], "markdown": found_md[i] if i < len(found_md) else None,
                           "raw_text_after_caption": None if i < len(found_md) else raw})
        if not tcaps and found_md:
            for md in found_md:
                tables.append({"page": pno, "caption": None, "markdown": md, "raw_text_after_caption": None})
        if caps or found_md or tcaps:
            pages[pno] = {"page": pno, "figure_captions": caps, "table_captions": [c for _, c in tcaps], "png": None}
    rendered = 0
    for pno in sorted(pages):
        if not pages[pno]["figure_captions"]:
            continue
        if rendered >= max_pages:
            pages[pno]["note"] = f"not rendered (limit {max_pages} pages); raise max_pages"
            continue
        pix = doc[pno - 1].get_pixmap(dpi=dpi)
        path = out / f"page_{pno:03d}.png"
        pix.save(str(path))
        pages[pno]["png"] = str(path)
        rendered += 1
    result = {"status": "ok", "pdf": str(pdf_path), "pages_total": len(doc), "figure_captions": len(figures),
              "tables": len(tables), "pages_rendered": rendered, "figures": figures, "table_items": tables,
              "pages": [pages[p] for p in sorted(pages)],
              "how_to_use": "Open each PNG in your multimodal assistant and check the figure against its caption and the text that cites it: axes and units, n, error bars, the claim the figure is used for. Tables are given as text; verify numbers against the prose.",
              "note": "Ruled tables come out as Markdown; borderless tables fall back to raw text after the caption and may be jumbled. Vector figures are captured by rendering the whole page."}
    (out / "visuals.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return result
