"""Human-like reviewing: first read, margin notes, second read, and the overall judgment."""
import pytest

from referee import direction as d
from referee import reading as R
from referee.decision import reconcile_judgment

from tests.test_direction import CLAIMS, V1, good, other


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("REFEREE_HOME", str(tmp_path))


def judgment(**kw):
    j = {"core_finding": "partly", "advance": "incremental", "fixable_in_one_round": True,
         "recommendation": "MAJOR_REVISION",
         "reason": "The improvement is plausible but the design cannot separate it from time trends, which the authors can address.",
         "what_would_change_my_mind": "a comparison group or an interrupted time series analysis"}
    j.update(kw)
    return j


# ---------- working loop ----------

def test_first_read_rejects_a_thin_skim_and_records_a_real_one():
    s = d.Session(V1)
    bad = R.record_first_read(s, "It is about X.", "", "maybe", "")
    assert bad["status"] == "rejected" and len(bad["problems"]) == 4
    ok = R.record_first_read(s, "The paper claims intervention X causes a 20% improvement in Y. It compares one cohort before and after treatment.",
                             "A pre-post design should show some rise even without an effect.",
                             "MAJOR_REVISION", "There is no comparison group for a causal claim.", "A clean causal effect from one group.",
                             ["control group", "n per analysis"])
    assert ok["status"] == "recorded" and "hypothesis" in ok["next"]


def test_margin_notes_must_quote_the_paper():
    s = d.Session(V1)
    assert R.add_margin_note(s, "Participants were randomised across five sites.", "Where is this?", "doubt")["status"] == "rejected"
    assert R.add_margin_note(s, "There was no randomized control group.", "No counterfactual for a causal claim", "doubt", "C1", "down")["status"] == "recorded"
    assert R.add_margin_note(s, "There was no randomized control group.", "x", "doubt")["status"] == "rejected"  # too short a note
    assert R.add_margin_note(s, "There was no randomized control group.", "fine fine fine", "vibe")["status"] == "rejected"  # bad kind
    st = R.status(s.id)
    assert st["notes"] == 1 and st["trust_by_claim"] == {"C1": {"up": 0, "down": 1}}


def test_misreading_needs_the_text_that_answers_it():
    s = d.Session(V1)
    n = R.add_margin_note(s, "Mean Y increased from 50 to 60 units", "What was the sample for this mean?", "question")["note_id"]
    assert R.resolve_note(s, n, "my_misreading", "The sample size is given right there.")["status"] == "rejected"
    assert R.resolve_note(s, n, "my_misreading", "The sample size is given right there.", "a quote that is not in the paper at all")["status"] == "rejected"
    out = R.resolve_note(s, n, "my_misreading", "The sample size is given right there.", "after treatment (n=80)")
    assert out["status"] == "resolved" and out["open_notes"] == 0


def test_gate_surfaces_open_notes_questions_strengths_and_anchoring():
    s = d.Session(V1)
    R.record_first_read(s, "The paper claims intervention X causes a 20% improvement in Y. It compares one cohort before and after treatment.",
                        "Some rise even without an effect.", "REJECT_IN_CURRENT_FORM", "A causal claim from a single uncontrolled group.")
    R.add_margin_note(s, "There was no randomized control group.", "No counterfactual for a causal claim", "doubt")
    q = R.add_margin_note(s, "Outcome Y was measured after treatment", "How long after treatment?", "question")["note_id"]
    R.resolve_note(s, q, "question_for_authors", "The Methods never give the timing.")
    out = d.submit_concerns(s, CLAIMS, [good()])
    wr = out["working_record"]
    assert len(wr["open_notes"]) == 1 and wr["questions_for_authors"][0]["note_id"] == q
    assert any("never resolved" in w for w in wr["warnings"]) and any("strengths" in w for w in wr["warnings"])
    assert wr["anchoring_check"]["first_impression"] == "REJECT_IN_CURRENT_FORM"
    assert "harsher" in wr["anchoring_check"]["note"]


def test_gate_without_a_working_record_warns_but_still_works():
    out = d.submit_concerns(d.Session(V1), CLAIMS, [good()])
    assert out["status"] == "final" and out["editorial_decision"]["recommendation"] == "MAJOR_REVISION"
    assert any("first read" in w for w in out["working_record"]["warnings"])
    assert out["editorial_decision"]["human_judgment"]["status"] == "not_given"


# ---------- overall judgment ----------

def test_agreeing_judgment_keeps_the_decision():
    out = d.submit_concerns(d.Session(V1), CLAIMS, [good()], overall_judgment=judgment())
    ed = out["editorial_decision"]
    assert ed["recommendation"] == ed["evidence_recommendation"] == "MAJOR_REVISION"
    assert ed["human_judgment"]["moved"] is False


def test_invalid_judgment_is_reported_not_used():
    out = d.submit_concerns(d.Session(V1), CLAIMS, [good()], overall_judgment={"recommendation": "ACCEPT"})
    hj = out["editorial_decision"]["human_judgment"]
    assert hj["status"] == "invalid" and hj["final_recommendation"] == "MAJOR_REVISION" and len(hj["problems"]) >= 4


def test_central_concern_cannot_be_talked_down_to_minor():
    out = d.submit_concerns(d.Session(V1), CLAIMS, [good()],
                            overall_judgment=judgment(core_finding="credible", recommendation="MINOR_REVISION"))
    ed = out["editorial_decision"]
    assert ed["recommendation"] == "MAJOR_REVISION"
    assert ed["human_judgment"]["note_to_editor"] and "Kept MAJOR_REVISION" in ed["human_judgment"]["why"]


def test_unfixable_and_not_credible_can_move_major_to_reject():
    out = d.submit_concerns(d.Session(V1), CLAIMS, [good()],
                            overall_judgment=judgment(core_finding="not_credible", fixable_in_one_round=False, recommendation="REJECT_IN_CURRENT_FORM"))
    ed = out["editorial_decision"]
    assert ed["evidence_recommendation"] == "MAJOR_REVISION" and ed["recommendation"] == "REJECT_IN_CURRENT_FORM"
    assert ed["human_judgment"]["moved"] is True


def test_fixable_reject_softens_to_major():
    ev = {"recommendation": "REJECT_IN_CURRENT_FORM", "drivers": [{"fix": "new_data"}], "basis": "A central claim is undermined", "verification_level": "independent"}
    out = reconcile_judgment(ev, judgment(recommendation="MAJOR_REVISION"))
    assert out["final_recommendation"] == "MAJOR_REVISION"
    assert reconcile_judgment(ev, judgment(core_finding="not_credible", recommendation="MAJOR_REVISION"))["final_recommendation"] == "REJECT_IN_CURRENT_FORM"


def test_count_escalated_major_can_soften_but_only_one_level():
    ev = {"recommendation": "MAJOR_REVISION", "drivers": [{"fix": "wording"}, {"fix": "reanalysis"}],
          "basis": "Three or more consequential concerns together. Driving: ...", "verification_level": "independent"}
    out = reconcile_judgment(ev, judgment(core_finding="credible", recommendation="ACCEPT"))
    assert out["final_recommendation"] == "MINOR_REVISION" and out["note_to_editor"]  # moved one level, flagged the big gap
    ev_new = {**ev, "drivers": [{"fix": "new_data"}]}
    assert reconcile_judgment(ev_new, judgment(core_finding="credible", recommendation="MINOR_REVISION"))["final_recommendation"] == "MAJOR_REVISION"


def test_minimal_advance_is_labelled_significance_not_soundness():
    ev = {"recommendation": "MINOR_REVISION", "drivers": [{"fix": "wording"}], "basis": "Verified concerns exist", "verification_level": "independent"}
    out = reconcile_judgment(ev, judgment(core_finding="credible", advance="minimal", recommendation="MAJOR_REVISION"))
    assert out["final_recommendation"] == "MAJOR_REVISION" and "significance" in out["why"]
    # a credible, non-trivial paper cannot be pushed up on impression alone
    assert reconcile_judgment(ev, judgment(core_finding="credible", recommendation="MAJOR_REVISION"))["final_recommendation"] == "MINOR_REVISION"


def test_confidence_drops_with_self_only_verification_and_disagreement():
    ev = {"recommendation": "MAJOR_REVISION", "drivers": [{"fix": "reanalysis"}], "basis": "A verified concern", "verification_level": "self_only"}
    assert reconcile_judgment(ev, judgment())["confidence_in_recommendation"] == "moderate"
    assert reconcile_judgment(ev, judgment(core_finding="credible", recommendation="MINOR_REVISION"))["confidence_in_recommendation"] == "low"
    ev["verification_level"] = "independent"
    assert reconcile_judgment(ev, judgment())["confidence_in_recommendation"] == "high"


def test_ledger_records_both_decisions():
    s = d.Session(V1)
    d.submit_concerns(s, CLAIMS, [good(), other(0)], overall_judgment=judgment())
    ledger, _, _ = d._read_ledger(s.id)
    assert ledger["evidence_recommendation"] == "MAJOR_REVISION" and ledger["human_judgment"]["status"] == "given"


def test_discovery_playbook_has_reasoning_but_no_decision_or_voice():
    rules = d.playbook()["rules"]
    assert "boring explanation" in rules["reasoning"].lower()
    assert not {"voice", "decision", "stopping"} & set(rules)
    names = [w["name"] for w in d.playbook()["workflow"]]
    assert names[0].startswith("First read") and any("Second read" in n for n in names) and any("overall judgment" in n for n in names)
