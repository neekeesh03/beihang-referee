"""Demo 2: a revision round refuses to close a concern with unrelated text.

Run from the repository root:  python examples/demo_revision.py
The first review freezes its concerns in a hash-checked ledger. The revised
manuscript is then judged against that ledger: a concern closes only with a
quote from CHANGED text that addresses its closure criterion.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run straight from a checkout, installed or not

os.environ.setdefault("REFEREE_HOME", tempfile.mkdtemp())

from referee import direction as D

here = Path(__file__).resolve().parent
v1 = (here / "demo_manuscript.md").read_text(encoding="utf-8")
v2 = v1.replace("Intervention X causes a 20% improvement in outcome Y.",
                "Intervention X is associated with a 20% improvement in outcome Y; we cannot rule out time trends.")
v2 += "\n## Acknowledgments\nWe thank the clinic staff for their help during data collection.\n"

claims = [{"claim_id": "C1", "centrality": "central", "text": "Intervention X causes a 20% improvement in outcome Y"}]
concern = dict(
    title="No counterfactual", claim_ids=["C1"], anchors=["There was no randomized control group."],
    failure_mechanism="A single-group pre-post design cannot separate the effect from time trends.",
    scientific_consequence="The causal conclusion cannot be supported.", consequence_level="invalidates", fix_type="wording",
    minimum_resolution="Reframe the conclusion as an association.",
    closure_criterion="The conclusion no longer states a causal effect, or a valid comparison group is reported.",
    confidence=0.85, steelman="The effect may be large.", survives_steelman=True,
    steelman_survival="A large effect still cannot be separated from time trends.",
)

s1 = D.Session(v1)
s1.save()
first = D.submit_concerns(s1, claims, [concern])
print(f"Round 1: {first['editorial_decision']['recommendation']}; concern MC-001 frozen in the ledger "
      f"(hash {first['ledger_sha256'][:12]}...)\n")

s2 = D.Session(v2)
s2.save()


def try_close(label, quote):
    r = D.revision_round(s2, s1.id, {"MC-001": {"status": "VERIFIED_CLOSED", "evidence_quote": quote}})
    row = r["ledger_status"][0]
    print(f"{label}\n  quote: \"{quote}\"\n  -> {row['status']}")
    for p in row["problems"]:
        print(f"     because: {p}")
    print(f"  recommendation now: {r['editorial_decision']['recommendation']}\n")


try_close("Attempt 1: authors point to text that is real but unrelated",
          "We thank the clinic staff for their help during data collection.")
try_close("Attempt 2: authors point to the changed conclusion",
          "is associated with a 20% improvement in outcome Y")
