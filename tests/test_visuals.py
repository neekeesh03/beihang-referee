import pytest

pymupdf = pytest.importorskip("pymupdf")

from referee.verification.visuals import extract_visuals  # noqa: E402


def make_pdf(path):
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 100), "Introduction text on page one without any figure.")
    p2 = doc.new_page()
    p2.draw_rect(pymupdf.Rect(100, 100, 300, 250), fill=(0.8, 0.2, 0.2))
    p2.insert_text((72, 300), "Figure 2: Accuracy of the method on three datasets (mean and SD, n = 15).")
    p2.insert_text((72, 340), "Table 1. Reaction times by group")
    for i, row in enumerate(["Group   Mean   SD", "Control  512   40", "Treated  471   38"]):
        p2.insert_text((72, 360 + 16 * i), row)
    p3 = doc.new_page()
    p3.insert_text((72, 100), "Extended Data Fig. 3 | Supplementary control analysis for the lag estimate.")
    doc.save(str(path))


def test_captions_pages_and_tables_are_found_and_pages_rendered(tmp_path):
    pdf = tmp_path / "p.pdf"
    make_pdf(pdf)
    r = extract_visuals(str(pdf), str(tmp_path / "out"))
    assert r["status"] == "ok" and r["pages_total"] == 3
    caps = [f["caption"] for f in r["figures"]]
    assert any(c.startswith("Figure 2: Accuracy") for c in caps) and any("Extended Data Fig. 3" in c for c in caps)
    assert r["tables"] == 1 and "Table 1. Reaction times" in r["table_items"][0]["caption"]
    t = r["table_items"][0]
    assert (t["markdown"] or t["raw_text_after_caption"]) and "Control" in ((t["markdown"] or "") + (t["raw_text_after_caption"] or ""))
    pngs = [p["png"] for p in r["pages"] if p["png"]]
    assert len(pngs) == 2 and all(__import__("os").path.getsize(x) > 1000 for x in pngs)
    assert (tmp_path / "out" / "visuals.json").exists()


def test_page_limit_is_reported_not_silent(tmp_path):
    pdf = tmp_path / "p.pdf"
    make_pdf(pdf)
    r = extract_visuals(str(pdf), str(tmp_path / "o2"), max_pages=1)
    assert r["pages_rendered"] == 1 and any("not rendered" in p.get("note", "") for p in r["pages"])
