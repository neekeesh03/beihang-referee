You are scoring two AI-written peer reviews of the same manuscript against what the real human reviewers raised. The reviews are labelled X and Y in random order; you do not know how they were produced, and you must not try to find out.

Read ONLY these files (no web, nothing else):
- Ground truth (the real reviewers' concerns, paraphrased): {TRUTH}
- Review X: {RX}
- Review Y: {RY}
- Manuscript, to check claims made by the reviews: {PAPER}

## 1. Recall against the real reviewers
For each ground-truth concern, and separately for X and Y, decide:
- `yes`: the review clearly raises the same point (same problem, even in different words);
- `partial`: it touches the point but misses its core, or mentions it only in passing without asking for anything;
- `no`: not raised.
Be strict and consistent between X and Y. Quote a few words from the review as evidence for every yes/partial.

## 2. Precision: the review's own requests
List every distinct request or concern in each review (major and minor). For each one not matched to a ground-truth concern, check it against the manuscript and classify:
- `valid_extra`: a real, specific problem the human reviewers did not raise;
- `trivial`: true but would not change belief in any claim;
- `wrong`: based on a misreading of the manuscript or contradicted by it (say where).

## 3. Outcome and judgment
- What overall recommendation does each review give, and is it consistent with the ground truth's assessment words?
- Rate each review 1 to 10 on: (a) usefulness to an editor deciding on the paper, (b) usefulness to the authors for revising, (c) reads like a careful, fair human expert (specific, proportionate, honest about uncertainty, not a checklist or boilerplate), (d) calibration: is the severity proportionate to the problems (not too harsh, not too soft)? Give one sentence of reason per rating.
- Which review is better overall, or are they tied? Why, in two sentences.
- For the review that did worse on recall, name the two or three most important real-reviewer concerns it missed and, if you can tell, the kind of reasoning step that would have found them (for example "did not compare against the simplest alternative", "did not ask what the measure actually measures").

## Output
Write {OUT} as JSON with this shape (and nothing else in the file):
{"paper": "{PID}",
 "truth": [{"id": 1, "concern": "...", "weight": "major|minor|unknown", "X": "yes|partial|no", "X_evidence": "...", "Y": "...", "Y_evidence": "..."}],
 "requests": {"X": [{"request": "...", "matched_truth_id": 3 or null, "class": "matched|valid_extra|trivial|wrong", "note": "..."}], "Y": [...]},
 "recommendation": {"X": "...", "Y": "...", "truth_assessment": "...", "X_consistent": true, "Y_consistent": true},
 "ratings": {"X": {"editor": 0, "authors": 0, "human_expert": 0, "calibration": 0, "reasons": {...}}, "Y": {...}},
 "better": "X|Y|tie", "why_better": "...",
 "missed_by_weaker": [{"truth_id": 0, "reasoning_step": "..."}]}

Your final message: recall counts (yes/partial/no) for X and Y, and which is better. Nothing else.
