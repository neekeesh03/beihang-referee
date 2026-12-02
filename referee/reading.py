"""How a human referee works through a paper: first read, margin notes, second read.

A person does not review in one pass. They skim first and form an impression,
then read closely and scribble in the margin ("n?", "where is the control?",
"nice"), then go back over every scribble: some turn out to be their own
misreading, some become questions for the authors, and some become real
concerns. This module keeps that working record for the director workflow.

Everything is deterministic and model-free. Notes must quote the manuscript
exactly (checked with verify_quote), a note can only be dismissed as a
misreading with a quote that answers it, and anything still open when the
concerns are submitted is surfaced so it cannot silently vanish.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

NOTE_KINDS = ("doubt", "question", "check", "lost", "strength")
RESOLUTIONS = ("confirmed", "my_misreading", "question_for_authors", "not_material")
LEVELS = ("ACCEPT", "MINOR_REVISION", "MAJOR_REVISION", "REJECT_IN_CURRENT_FORM")


def _path(session_id: str) -> Path:
    from .direction import _home
    return _home() / f"{session_id}.reading.json"


def load(session_id: str) -> dict[str, Any]:
    p = _path(session_id)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"first_read": None, "notes": []}


def _save(session_id: str, state: dict[str, Any]) -> None:
    _path(session_id).write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def record_first_read(session, gist: str, expectation: str, first_impression: str, impression_reason: str,
                      surprise: str = "", check_first: list[str] | None = None) -> dict[str, Any]:
    """The skim: abstract, figures and captions, conclusion. Records a first impression as a hypothesis to test."""
    from .direction import log_event
    problems = []
    if len((gist or "").split()) < 12:
        problems.append("gist: say in two plain sentences what the paper claims and how it tries to show it")
    if not (expectation or "").strip():
        problems.append("expectation: what result would you expect from this design before reading the results?")
    imp = str(first_impression or "").upper()
    if imp not in LEVELS:
        problems.append(f"first_impression must be one of {', '.join(LEVELS)}")
    if len((impression_reason or "").split()) < 6:
        problems.append("impression_reason: one sentence on why you lean that way")
    if problems:
        return {"status": "rejected", "problems": problems}
    state = load(session.id)
    if state.get("first_read"):  # never overwrite silently: keep the earlier impression on record
        state.setdefault("earlier_first_reads", []).append(state["first_read"])
    state["first_read"] = {"gist": gist.strip(), "expectation": expectation.strip(), "surprise": (surprise or "").strip(),
                           "first_impression": imp, "impression_reason": impression_reason.strip(),
                           "check_first": [str(x) for x in (check_first or [])][:8], "t": _now()}
    _save(session.id, state)
    log_event(session.id, "record_first_read", first_impression=imp)
    return {"status": "recorded", "first_read": state["first_read"],
            "next": ("Now read closely, start to finish. Check the places in check_first first. Every time something makes you "
                     "pause (a doubt, a question, a number to check, a place you got lost, or something done well), call "
                     "add_margin_note with the exact text. Your first impression is a hypothesis: look for evidence against it.")}


def add_margin_note(session, quote: str, note: str, kind: str = "doubt", claim_id: str | None = None,
                    trust_shift: str | None = None) -> dict[str, Any]:
    from .direction import log_event, verify_quote
    kind = (kind or "doubt").lower()
    if kind not in NOTE_KINDS:
        return {"status": "rejected", "problems": [f"kind must be one of {', '.join(NOTE_KINDS)}"]}
    if trust_shift not in (None, "", "up", "down"):
        return {"status": "rejected", "problems": ["trust_shift must be 'up', 'down' or empty"]}
    if len((note or "").split()) < 3:
        return {"status": "rejected", "problems": ["note: write what you noticed, as you would in the margin"]}
    v = verify_quote(session, quote or "", _log=False)
    if v["status"] != "verified":
        return {"status": "rejected", "problems": ["quote not found in the manuscript; copy the exact text you are reacting to"], "quote_check": v}
    state = load(session.id)
    nid = f"N{len(state['notes']) + 1:03d}"
    rec = {"note_id": nid, "kind": kind, "quote": quote.strip(), "note": note.strip(), "claim_id": claim_id,
           "trust_shift": trust_shift or None, "status": "resolved" if kind == "strength" else "open",
           "resolution": "strength" if kind == "strength" else None, "t": _now()}
    state["notes"].append(rec)
    _save(session.id, state)
    log_event(session.id, "add_margin_note", note_id=nid, kind=kind)
    return {"status": "recorded", "note_id": nid, "open_notes": sum(n["status"] == "open" for n in state["notes"])}


def resolve_note(session, note_id: str, resolution: str, explanation: str, answer_quote: str | None = None) -> dict[str, Any]:
    """Second read. confirmed -> becomes (or supports) a concern; my_misreading -> needs the quote that answers it;
    question_for_authors -> goes into the report as a question; not_material -> true but would not change belief in a claim."""
    from .direction import log_event, verify_quote
    resolution = (resolution or "").lower()
    if resolution not in RESOLUTIONS:
        return {"status": "rejected", "problems": [f"resolution must be one of {', '.join(RESOLUTIONS)}"]}
    state = load(session.id)
    n = next((x for x in state["notes"] if x["note_id"] == note_id), None)
    if n is None:
        return {"status": "rejected", "problems": [f"unknown note {note_id}"]}
    if len((explanation or "").split()) < 4:
        return {"status": "rejected", "problems": ["explanation: say what the second read showed"]}
    if resolution == "my_misreading":
        if not answer_quote:
            return {"status": "rejected", "problems": ["a misreading is dismissed only with the exact text that answers it (answer_quote)"]}
        v = verify_quote(session, answer_quote, _log=False)
        if v["status"] != "verified":
            return {"status": "rejected", "problems": ["answer_quote not found in the manuscript"], "quote_check": v}
    n.update({"status": "resolved", "resolution": resolution, "explanation": explanation.strip(),
              "answer_quote": (answer_quote or "").strip() or None, "resolved_t": _now()})
    _save(session.id, state)
    log_event(session.id, "resolve_note", note_id=note_id, resolution=resolution)
    return {"status": "resolved", "note": n, "open_notes": sum(x["status"] == "open" for x in state["notes"])}


def status(session_id: str) -> dict[str, Any]:
    state = load(session_id)
    notes = state["notes"]
    by = lambda r: [n for n in notes if n.get("resolution") == r]  # noqa: E731
    shifts: dict[str, dict[str, int]] = {}
    for n in notes:
        if n.get("claim_id") and n.get("trust_shift"):
            d = shifts.setdefault(n["claim_id"], {"up": 0, "down": 0})
            d[n["trust_shift"]] += 1
    return {
        "first_read_done": state["first_read"] is not None,
        "first_impression": (state["first_read"] or {}).get("first_impression"),
        "notes": len(notes),
        "open": [{"note_id": n["note_id"], "kind": n["kind"], "note": n["note"]} for n in notes if n["status"] == "open"],
        "confirmed": [n["note_id"] for n in by("confirmed")],
        "misreadings": [n["note_id"] for n in by("my_misreading")],
        "questions_for_authors": [{"note_id": n["note_id"], "quote": n["quote"], "question": n["note"], "why_open": n.get("explanation")} for n in by("question_for_authors")],
        "not_material": [n["note_id"] for n in by("not_material")],
        "strengths": [{"note_id": n["note_id"], "quote": n["quote"], "note": n["note"]} for n in notes if n["kind"] == "strength"],
        "trust_by_claim": shifts,
    }


def reading_summary_for_gate(session_id: str, final_recommendation: str) -> dict[str, Any]:
    """What submit_concerns reports about the working record: open notes, questions, strengths, and an anchoring check."""
    st = status(session_id)
    out: dict[str, Any] = {k: st[k] for k in ("notes", "questions_for_authors", "strengths", "misreadings", "trust_by_claim")}
    warnings = []
    if not st["first_read_done"]:
        warnings.append("No first read was recorded. A human referee skims first and forms an impression to test; call record_first_read next time.")
    if st["notes"] == 0:
        warnings.append("No margin notes. The concerns have no working record behind them; a close read normally leaves several.")
    if st["open"]:
        warnings.append(f"{len(st['open'])} margin note(s) were never resolved on a second read. Resolve each with resolve_note; "
                        "anything you still cannot settle goes in the report as a question to the authors.")
    if st["notes"] and not st["strengths"]:
        warnings.append("No strengths were noted while reading. Name what the authors did well, specifically, before writing.")
    out["open_notes"] = st["open"]
    first = st["first_impression"]
    if first:
        gap = LEVELS.index(final_recommendation) - LEVELS.index(first) if final_recommendation in LEVELS else 0
        if gap == 0:
            anchoring = ("Your first impression and the evidence-based decision agree. Check that you actually looked for evidence "
                         "against the first impression; agreement is fine, an untested impression is not.")
        elif gap < 0:
            anchoring = (f"Your first impression ({first}) was harsher than what the verified evidence supports ({final_recommendation}). "
                         "Do not let the first impression set the tone of the report.")
        else:
            anchoring = (f"The close read changed your view: first impression {first}, evidence-based decision {final_recommendation}. "
                         "Say briefly in the report what changed it; editors find that useful.")
        out["anchoring_check"] = {"first_impression": first, "final": final_recommendation, "note": anchoring}
    out["warnings"] = warnings
    return out
