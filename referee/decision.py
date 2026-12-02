"""Graded editorial recommendation (accept / minor / major / reject).

Inputs per verified concern: does it touch a CENTRAL claim, how consequential is
it (reviewer-stated consequence_level), and what does the cheapest sufficient
fix cost (reviewer-stated fix_type: wording | reanalysis | new_data).

Design rules (revised after independent validation):
- The reviewer's structured judgments (consequence_level, fix_type) are used when
  given. Keyword reading of free text is only a FALLBACK, and it understands
  negation ("no new data are needed" is not a new-data request).
- The NUMBER of concerns never escalates a recommendation on its own. Only
  consequential concerns (central, or consequence >= changes_interpretation)
  count toward the "several decisive concerns" rule.
- The stated basis names the actual drivers, so the explanation cannot
  contradict the concerns that produced it.
"""
from __future__ import annotations

import re
from typing import Any

NEW_DATA = ("collect", "new experiment", "additional experiment", "replicat", "recruit", "new cohort",
            "independent dataset", "independent cohort", "prospective", "validation cohort", "new data",
            "additional data", "randomi", "external validation", "run new", "perform new", "matched control",
            "held-out", "held out", "new queries", "additional queries", "new benchmark", "control experiment", "equal-access")
REANALYSIS = ("reanaly", "re-analy", "recompute", "recalculat", "sensitivity analys", "robustness",
              "adjust for", "control for", "stratif", "bootstrap", "additional analys", "new analys",
              "multiple-comparison", "multiple comparison", "refit", "re-fit", "report effect size", "compare the saved",
              "quantify", "quantif", "agreement", "paired", "confidence interval", "interval", "inter-rater", "kappa", "ablat")
_NEGATORS = re.compile(r"(?:\bno\b|\bnot\b|n't\b|\bwithout\b|\bnever\b|\bneither\b|\bnor\b|\binstead of\b|\brather than\b|\bavoid\w*\b|\bunnecessary\b|\bnone\b)[^.;:]{0,45}$", re.I)

LEVELS = {"ACCEPT": 0, "MINOR_REVISION": 1, "MAJOR_REVISION": 2, "REJECT_IN_CURRENT_FORM": 3}
LEVELS_EXPLICIT = {"invalidates": 4.0, "changes_interpretation": 3.0, "weakens": 2.0, "minor": 1.0}
FIX_TYPES = ("wording", "reanalysis", "new_data")


def _has_affirmed(text: str, keys: tuple[str, ...]) -> bool:
    """True if any keyword occurs and is not negated by a preceding 'no/not/without/instead of...'."""
    low = text.lower()
    for k in keys:
        start = 0
        while True:
            i = low.find(k, start)
            if i == -1:
                break
            if not _NEGATORS.search(low[max(0, i - 60):i]):
                return True
            start = i + len(k)
    return False


def classify_fix(minimum_resolution: str, fix_type: str | None = None) -> str:
    """wording | reanalysis | new_data. The reviewer's explicit fix_type wins; keywords are a negation-aware fallback."""
    if fix_type and str(fix_type).lower() in FIX_TYPES:
        return str(fix_type).lower()
    t = minimum_resolution or ""
    if _has_affirmed(t, NEW_DATA):
        return "new_data"
    if _has_affirmed(t, REANALYSIS):
        return "reanalysis"
    return "wording"


def consequence_weight(c: dict[str, Any]) -> float:
    lvl = str(c.get("consequence_level") or "").lower()
    if lvl in LEVELS_EXPLICIT:
        return LEVELS_EXPLICIT[lvl]
    text = (str(c.get("scientific_consequence") or "") + " " + str(c.get("failure_mechanism") or "")).lower()
    if any(x in text for x in ("invalidat", "cannot support", "not identifiable", "cannot identify", "uninterpretable",
                               "principal conclusion", "central conclusion is unsupported", "main conclusion is unsupported")):
        return 4.0
    if any(x in text for x in ("major reinterpret", "reframe", "materially changes", "central interpretation", "primary result")):
        return 3.0
    if any(x in text for x in ("substantial", "important limitation", "material bias", "serious limitation", "weakens")):
        return 2.0
    return 1.0


def _central(c: dict[str, Any], centrality: dict[str, str]) -> bool:
    return any(centrality.get(str(cid)) == "central" for cid in (c.get("claim_ids") or []))


def priority_of(central: bool, weight: float) -> str:
    """P0 decisive, P1 important, P2 improvement."""
    if central and weight >= 3:
        return "P0"
    if central or weight >= 3:
        return "P1"
    return "P2"


def editorial_recommendation(claims: list[dict[str, Any]], admitted: list[dict[str, Any]],
                             automated_flags: int = 0, verification_level: str | None = None) -> dict[str, Any]:
    centrality = {str(c.get("claim_id")): str(c.get("centrality") or "supporting") for c in claims if isinstance(c, dict)}
    rows = []
    for c in admitted:
        w = consequence_weight(c)
        central = _central(c, centrality)
        rows.append({
            "concern_id": c.get("concern_id"), "title": c.get("title"), "central": central, "weight": w,
            "fix": classify_fix(str(c.get("minimum_resolution") or ""), c.get("fix_type")),
            "priority": priority_of(central, w),
        })

    def level_of(r: dict[str, Any]) -> str:
        if r["central"] and r["weight"] >= 4 and r["fix"] == "new_data":
            return "REJECT_IN_CURRENT_FORM"
        if r["central"] and (r["weight"] >= 4 or r["fix"] in ("reanalysis", "new_data") or r["weight"] >= 3):
            return "MAJOR_REVISION"
        return "MINOR_REVISION"

    levels = [level_of(r) for r in rows]
    rec = max(levels, key=lambda x: LEVELS[x]) if levels else "ACCEPT"
    consequential = [r for r in rows if r["priority"] in ("P0", "P1")]
    escalated = False
    if len(consequential) >= 3 and LEVELS[rec] < LEVELS["MAJOR_REVISION"]:
        rec, escalated = "MAJOR_REVISION", True  # several decisive concerns together; minor/supporting ones never escalate
    if automated_flags and rec == "ACCEPT":
        rec = "MINOR_REVISION"

    drivers = [r for r, lv in zip(rows, levels) if LEVELS[lv] == LEVELS[rec]] if not escalated else consequential
    drv = "; ".join(f"{d['concern_id']} ({'central claim' if d['central'] else 'supporting claim'}, "
                    f"{'new data' if d['fix'] == 'new_data' else d['fix']}, priority {d['priority']})" for d in drivers[:5])
    if rec == "ACCEPT":
        basis = ("No concern passed the verification gate. Remaining comments are suggestions. This is not proof the paper is flawless: "
                 "nothing consequential could be verified against the text.")
    elif rec == "MINOR_REVISION":
        basis = (f"Verified concerns exist but none puts a central claim at risk beyond what rewording, reporting or a check on existing data can settle. Driving: {drv}."
                 if rows else "Only automated numerical inconsistencies were found; correct or explain them.")
    elif rec == "MAJOR_REVISION":
        basis = ("Three or more consequential concerns together" if escalated else "A verified concern on a central claim needs a reanalysis, new evidence or a material reframing") + f". Driving: {drv}."
    else:
        basis = f"A central claim is undermined and only new data can restore it. Driving: {drv}."
    if verification_level == "self_only":
        basis += " Verification level: self-only (no independent verifier); treat as provisional."

    if rec in ("MAJOR_REVISION", "REJECT_IN_CURRENT_FORM"):
        remaining = [r for r in rows if r not in drivers]
        after = "MINOR_REVISION" if remaining or automated_flags else "ACCEPT"
    elif rec == "MINOR_REVISION":
        after = "ACCEPT"
    else:
        after = None
    return {
        "recommendation": rec,
        "basis": basis,
        "drivers": [{k: r[k] for k in ("concern_id", "title", "central", "fix", "priority")} for r in drivers],
        "priorities": {r["concern_id"]: r["priority"] for r in rows},
        "would_become_if_drivers_closed": after,
        "automated_numerical_flags": automated_flags,
        "verification_level": verification_level,
        "rules": ("REJECT_IN_CURRENT_FORM: central claim invalidated and the fix needs new data. "
                  "MAJOR_REVISION: a central-claim concern needing reanalysis, new data or a material reframing, or three or more CONSEQUENTIAL concerns (central or changes-interpretation and above). "
                  "MINOR_REVISION: concerns fixable by wording, reporting or checks on existing data, or only numerical slips. "
                  "ACCEPT: nothing verified. The count of minor or supporting concerns never escalates the outcome."),
    }


def consolidate_and_cap(claims: list[dict[str, Any]], admitted: list[dict[str, Any]], hard_max: int,
                        per_central_claim: int = 3) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Pipeline-side counterpart of the director's budget: merge near-duplicates (same claim, similar mechanism),
    rank by priority, then cap at min(hard_max, per_central_claim * number of central claims). Returns (kept, dropped);
    dropped items carry a reason so nothing disappears silently."""
    centrality = {str(c.get("claim_id")): str(c.get("centrality") or "supporting") for c in claims if isinstance(c, dict)}
    n_central = sum(1 for v in centrality.values() if v == "central")

    def stems(c: dict[str, Any]) -> set[str]:
        return {w[:6] for w in re.findall(r"[a-z]{4,}", (str(c.get("failure_mechanism") or "") + " " + str(c.get("title") or "")).lower())}

    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for c in sorted(admitted, key=lambda x: ({"P0": 0, "P1": 1, "P2": 2}[priority_of(_central(x, centrality), consequence_weight(x))])):
        dup = None
        for k in kept:
            if set(k.get("claim_ids") or []) & set(c.get("claim_ids") or []):
                a, b = stems(c), stems(k)
                if a and b and len(a & b) / len(a | b) >= 0.55:
                    dup = k
                    break
        if dup is not None:
            dropped.append({**c, "status": "merged_into_other", "admission_errors": [f"near-duplicate of \"{dup.get('title')}\"; consolidated"]})
        else:
            kept.append(c)
    cap = min(hard_max, per_central_claim * max(1, n_central))
    for c in kept[cap:]:
        dropped.append({**c, "status": "over_budget", "admission_errors": [f"over the budget of {cap} major concerns for {n_central or 1} central claim(s); reported as a should-fix"]})
    return kept[:cap], dropped


# ---------- the human part of deciding ----------

CORE_FINDING = ("credible", "partly", "not_credible")
ADVANCE = ("substantial", "incremental", "minimal")
_ORDER = ["ACCEPT", "MINOR_REVISION", "MAJOR_REVISION", "REJECT_IN_CURRENT_FORM"]


def check_overall_judgment(j: dict[str, Any] | None) -> list[str]:
    """Validate the reviewer's overall judgment. Returns a list of problems (empty if fine)."""
    if not isinstance(j, dict):
        return ["overall_judgment must be an object"]
    p = []
    if str(j.get("core_finding") or "").lower() not in CORE_FINDING:
        p.append(f"core_finding must be one of {', '.join(CORE_FINDING)}: do you believe the main result is real?")
    if str(j.get("advance") or "").lower() not in ADVANCE:
        p.append(f"advance must be one of {', '.join(ADVANCE)}: if it is true, how much does it change what the field knows or does?")
    if not isinstance(j.get("fixable_in_one_round"), bool):
        p.append("fixable_in_one_round must be true or false: could the authors fix the decisive problems in one revision with what they have or can reasonably get?")
    if str(j.get("recommendation") or "").upper() not in _ORDER:
        p.append(f"recommendation must be one of {', '.join(_ORDER)}: your own overall call")
    if len(str(j.get("reason") or "").split()) < 10:
        p.append("reason: at least one full sentence weighing the whole paper, not a list of concerns")
    if len(str(j.get("what_would_change_my_mind") or "").split()) < 5:
        p.append("what_would_change_my_mind: name the result or analysis that would move your call")
    return p


def reconcile_judgment(evidence: dict[str, Any], judgment: dict[str, Any] | None, open_questions: int = 0) -> dict[str, Any]:
    """Weigh the reviewer's overall judgment against the rule-based decision, the way an experienced referee does.

    The rules (editorial_recommendation) say what the VERIFIED concerns require. A person also weighs things rules
    cannot count: whether the main result is believable overall, how much it matters, and whether the authors can
    realistically fix it in one round. The judgment may move the decision by at most ONE level, only through the
    transitions below, and every move is stated with its reason. A larger or disallowed disagreement is not hidden:
    it becomes a note to the editor.

    Allowed moves:
      REJECT -> MAJOR   the decisive problems are fixable in one round and the core finding is at least partly credible
      MAJOR  -> MINOR   MAJOR came only from several concerns adding up, none needs new data, all fixable in one round,
                        and the core finding is credible
      MINOR  -> ACCEPT  the core finding is credible and every driver is a wording fix
      ACCEPT -> MINOR   always allowed with a reason (for example unresolved questions)
      MINOR  -> MAJOR   the reviewer does not find the core finding credible, or judges the advance minimal
                        (stated as significance, not soundness)
      MAJOR  -> REJECT  not fixable in one round, and the core finding is not credible or the advance is minimal
    """
    ev = evidence["recommendation"]
    out: dict[str, Any] = {"evidence_recommendation": ev}
    if judgment is None:
        out.update({"status": "not_given", "final_recommendation": ev,
                    "instruction": ("No overall_judgment was given, so the decision is the rule result alone. A human referee also "
                                    "asks: is the main result believable, how much does it matter, can the authors fix it in one round? "
                                    "Pass overall_judgment to submit_concerns to include that.")})
        return out
    problems = check_overall_judgment(judgment)
    if problems:
        out.update({"status": "invalid", "final_recommendation": ev, "problems": problems})
        return out
    core = str(judgment["core_finding"]).lower()
    adv = str(judgment["advance"]).lower()
    fixable = bool(judgment["fixable_in_one_round"])
    mine = str(judgment["recommendation"]).upper()
    drivers = evidence.get("drivers") or []
    any_new_data = any(d.get("fix") == "new_data" for d in drivers)
    all_wording = all(d.get("fix") == "wording" for d in drivers)
    escalated_only = str(evidence.get("basis", "")).startswith("Three or more consequential concerns together")
    i_ev, i_me = _ORDER.index(ev), _ORDER.index(mine)
    out.update({"status": "given", "reviewer_recommendation": mine, "core_finding": core, "advance": adv,
                "fixable_in_one_round": fixable, "reason": judgment["reason"],
                "what_would_change_my_mind": judgment["what_would_change_my_mind"]})

    final, why, editor_note = ev, "", None
    if i_me == i_ev:
        why = "Your overall judgment and the verified evidence agree."
    else:
        step = _ORDER[i_ev + (1 if i_me > i_ev else -1)]
        allowed, blocked_because = False, ""
        if (ev, step) == ("REJECT_IN_CURRENT_FORM", "MAJOR_REVISION"):
            allowed = fixable and core != "not_credible"
            blocked_because = "a reject can be softened only if the problems are fixable in one round and the core finding is at least partly credible"
        elif (ev, step) == ("MAJOR_REVISION", "MINOR_REVISION"):
            allowed = escalated_only and not any_new_data and fixable and core == "credible"
            blocked_because = ("a major revision driven by a central-claim concern that needs reanalysis or new data stays major; "
                               "only a major that came from several concerns adding up can be softened")
        elif (ev, step) == ("MINOR_REVISION", "ACCEPT"):
            allowed = core == "credible" and all_wording
            blocked_because = "accept needs a credible core finding and only wording-level fixes"
        elif (ev, step) == ("ACCEPT", "MINOR_REVISION"):
            allowed = True
        elif (ev, step) == ("MINOR_REVISION", "MAJOR_REVISION"):
            allowed = core != "credible" or adv == "minimal"
            blocked_because = "a stricter call than the verified concerns needs either doubt about the core finding or a minimal advance"
        elif (ev, step) == ("MAJOR_REVISION", "REJECT_IN_CURRENT_FORM"):
            allowed = (not fixable) and (core == "not_credible" or adv == "minimal")
            blocked_because = "reject needs problems that cannot be fixed in one round and either a non-credible core finding or a minimal advance"
        if allowed:
            final = step
            basis = "significance (minimal advance), not soundness" if (i_me > i_ev and adv == "minimal" and core == "credible") else "your overall judgment"
            why = f"Moved one level from {ev} to {final} on {basis}: {judgment['reason']}"
            if abs(i_me - i_ev) > 1:
                editor_note = (f"You lean {mine}, two or more levels from the verified evidence ({ev}). The decision moved only one level. "
                               "Re-examine whether a decisive concern is missing from the submitted list, or whether your impression outruns the evidence.")
        else:
            why = f"Kept {ev}: {blocked_because}."
            editor_note = (f"You lean {mine}; the verified evidence supports {ev}. Say this to the editor in one or two sentences "
                           "(confidential comments), with your reason, rather than changing the recommendation.")
    level = evidence.get("verification_level")
    if level == "self_only" or editor_note or open_questions >= 3:
        confidence = "low" if (level == "self_only" and (editor_note or open_questions >= 3)) else "moderate"
    else:
        confidence = "high"
    out.update({"final_recommendation": final, "moved": final != ev, "why": why, "note_to_editor": editor_note,
                "confidence_in_recommendation": confidence,
                "say_in_report": ("State the recommendation, the one or two things it rests on, and what would change it: "
                                  + judgment["what_would_change_my_mind"])})
    return out
