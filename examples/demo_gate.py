"""Demo 1: the admission gate refuses an invented quote.

Run from the repository root:  python examples/demo_gate.py
No API key, no model. Two concerns are submitted about the demo manuscript:
one is grounded in the text, one quotes a sentence that is not in the paper.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run straight from a checkout, installed or not

os.environ.setdefault("REFEREE_HOME", tempfile.mkdtemp())  # keep the demo's ledger out of your home folder

from referee import direction as D

here = Path(__file__).resolve().parent
text = (here / "demo_manuscript.md").read_text(encoding="utf-8")
session = D.Session(text)
session.save()

claims = [{"claim_id": "C1", "centrality": "central", "text": "Intervention X causes a 20% improvement in outcome Y"}]
common = dict(
    claim_ids=["C1"], consequence_level="invalidates", fix_type="wording", confidence=0.85,
    steelman="The authors could argue the effect is large.", survives_steelman=True,
    steelman_survival="A large effect still cannot be separated from time trends.",
    closure_criterion="The conclusion no longer states a causal effect, or a valid comparison group is reported.",
)
grounded = dict(common, title="No counterfactual",
                anchors=["There was no randomized control group."],
                failure_mechanism="A single-group pre-post design cannot separate the effect from time trends.",
                scientific_consequence="The causal conclusion cannot be supported.",
                minimum_resolution="Reframe the conclusion as an association.")
invented = dict(common, title="Recruitment bias",
                anchors=["Participants were recruited from three hospitals in Berlin."],
                failure_mechanism="Hospital recruitment may select unusual patients.",
                scientific_consequence="Results may not generalise.",
                minimum_resolution="Report how participants were recruited.")

print("Manuscript:", "examples/demo_manuscript.md", f"({len(text)} characters)\n")
result = D.submit_concerns(session, claims, [grounded, invented])

for c in result["admitted"]:
    print(f"ADMITTED      {c['concern_id']}  {c['title']}   (priority {c['priority']})")
    print(f"              quote verified: \"{c['anchors_resolved'][0]['quote']}\"")
for c in result["downgraded"]:
    print(f"NOT ADMITTED  {c['title']}")
    for why in c["downgraded_because"]:
        print(f"              reason: {why}")

dec = result["editorial_decision"]
print(f"\nRecommendation: {dec['recommendation']}")
print(f"Basis: {dec['basis']}")
