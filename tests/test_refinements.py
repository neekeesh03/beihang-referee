"""Fixes from the blind-test round: dry-run gate, quote relevance, provenance, lint fragmentation, CLI."""
import json

import pytest

from referee import direction as d
from referee import director_cli

from tests.test_direction import CLAIMS, V1, good


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("REFEREE_HOME", str(tmp_path))


# a long manuscript: 30 filler paragraphs plus one methods paragraph about the statistical test
FILLER = "\n\n".join(f"Paragraph {i} describes the orchard survey of site {i} with apples, pears and rainfall notes." for i in range(30))
LONG = FILLER + "\n\nGroup differences in naming scores were compared with an unpaired signed-rank test across the two groups.\n\n" + FILLER
LCLAIMS = [{"claim_id": "C1", "centrality": "central", "text": "Naming scores differ between groups"}]


def stats_concern(anchor, **kw):
    c = good(title="Wrong test for independent groups", claim_ids=["C1"], anchors=[anchor],
             failure_mechanism="A signed-rank test is for paired data, but the naming comparison is between independent groups.",
             scientific_consequence="The reported group difference in naming may have the wrong p-value.",
             consequence_level="changes_interpretation", fix_type="reanalysis",
             minimum_resolution="Recompute the group comparison with a rank-sum test.",
             closure_criterion="The paper reports a rank-sum test result for the naming comparison.")
    c.update(kw)
    return c


def test_check_concerns_is_a_dry_run_and_writes_no_ledger(tmp_path):
    s = d.Session(V1)
    out = d.check_concerns(s, CLAIMS, [good(), good(anchors=["Participants were recruited from three hospitals in Berlin."])])
    assert out["dry_run"] and [r["passes"] for r in out["concerns"]] == [True, False]
    assert not list(tmp_path.glob("*ledger*")) and not list((tmp_path / "sessions").glob("*ledger*"))
    # the real submission still works afterwards
    assert d.submit_concerns(s, CLAIMS, [good()])["status"] == "final"


def test_on_point_quote_in_the_papers_own_words_is_rescued_by_retrieval():
    s = d.Session(LONG)
    ok, reasons, anchors = d._gate_one(s, stats_concern("compared with an unpaired signed-rank test"), {"C1": LCLAIMS[0]})
    assert ok, reasons
    assert anchors[0]["relevant"] is True


def test_irrelevant_quote_is_still_rejected_in_a_long_paper():
    s = d.Session(LONG)
    ok, reasons, _ = d._gate_one(s, stats_concern("Paragraph 7 describes the orchard survey of site 7"), {"C1": LCLAIMS[0]})
    assert not ok and any("does not appear to support" in r for r in reasons)


def test_shows_gloss_cannot_make_an_irrelevant_quote_relevant():
    s = d.Session(LONG)
    anchor = {"quote": "Paragraph 7 describes the orchard survey of site 7",
              "shows": "wrong signed-rank test for independent naming groups p-value"}
    ok, _, anchors = d._gate_one(s, stats_concern(anchor), {"C1": LCLAIMS[0]})
    assert not ok and anchors[0]["relevant"] is False


def test_verify_quote_and_find_passages_are_logged():
    s = d.Session(V1)
    d.verify_quote(s, "There was no randomized control group.")
    d.find_passages(s, "control group")
    tools = [e["tool"] for e in d.provenance(s.id)]
    assert "verify_quote" in tools and "find_passages" in tools


def test_fragmentation_ignores_the_papers_topic_words():
    gate = {"editorial_decision": {"recommendation": "MAJOR_REVISION"},
            "admitted": [{"concern_id": "MC-001", "title": "Soil nitrogen uptake measure"}], "downgraded": []}
    secs = ["## Summary\nSoil nitrogen uptake in maize.", "## Strengths\nThe soil nitrogen uptake tasks are careful.",
            "## Major\n1. Soil nitrogen uptake measure is ambiguous.", "## Minor\nSoil nitrogen uptake figure labels."]
    text = "I recommend major revision.\n" + "\n".join(secs)
    assert not [f for f in d.lint_review(text, gate)["findings"] if f["check"] == "fragmentation"]


def test_cli_runs_tools_and_prints_utf8_json(capsys):
    assert director_cli.main(["start_review", "--args", json.dumps({"text": V1 + "\nCafé naïve résumé."})]) == 0
    sid = json.loads(capsys.readouterr().out)["manuscript_id"]
    assert director_cli.main(["verify_quote", "--id", sid, "--args", json.dumps({"quote": "There was no randomized control group."})]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "verified"
    with pytest.raises(SystemExit):
        director_cli.main(["verify_quote", "--args", "{}"])  # session tool without --id


def test_numeric_quote_is_relevant_when_the_concern_cites_its_numbers():
    s = d.Session(LONG.replace("across the two groups.", "across the two groups (BF10 = 3.2, p = 0.41)."))
    c = stats_concern("BF10 = 3.2, p = 0.41",
                      failure_mechanism="A Bayes factor of 3.2 alongside p = 0.41 is inconsistent for a single test.")
    ok, reasons, anchors = d._gate_one(s, c, {"C1": LCLAIMS[0]})
    assert ok, reasons
    assert anchors[0]["relevance_basis"] in ("shared_numbers", "shared_terms", "retrieval")


def test_second_first_read_keeps_the_earlier_one():
    from referee import reading as R
    s = d.Session(V1)
    gist = "The paper claims intervention X causes a 20% improvement in Y. It compares one cohort before and after treatment."
    R.record_first_read(s, gist, "Some rise anyway.", "MAJOR_REVISION", "No comparison group for a causal claim.")
    R.record_first_read(s, gist, "Some rise anyway.", "MINOR_REVISION", "On reflection the claim may be narrower than I thought.")
    st = R.load(s.id)
    assert st["first_read"]["first_impression"] == "MINOR_REVISION" and st["earlier_first_reads"][0]["first_impression"] == "MAJOR_REVISION"


def test_reference_check_stays_offline_unless_asked():
    s = d.Session(V1)
    out = d.check_references(s)
    assert out["status"] == "skipped_offline" and "online=True" in out["note"]
