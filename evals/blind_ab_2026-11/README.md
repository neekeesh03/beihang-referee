# Blind A/B test: the earlier version vs the human-reviewer version (Nov–Dec 2026)

**Question.** Does the human-reviewer variant (first read, margin notes, second read, overall judgment; branch `human-reviewer`) find more of what real referees raised than the earlier version (`main`), on the same papers, with the same model?

## Design
- **Papers.**
  - P1 Paper2Agent (arXiv 2509.06917v1; 28 Nature referee concerns).
  - P2 eLife letter-shape preprint (108983v1; 12 concerns).
  - P3 eLife "biomedical researchers and preprints" (113169v1, posted 10 Sep 2026; 22 concerns).
  - P4 eLife smooth-pursuit learning (113359v1, posted 22 Sep 2026; 11 concerns).

  P1 and P2 are the earlier blind-test papers, used as a **development set**. P3 and P4 were posted after the reviewing model's training cutoff and were used only to measure, never to choose changes. Their per-concern misses were not read before the round-2 check.
- **Ground truth.**
  - P1 and P2: the paraphrased concern lists from the earlier blind tests.
  - P3 and P4: a separate agent turned the public eLife reviews into a fixed concern list (`truth/`) before any review was scored.
- **Reviews.** Each paper was reviewed once per version by a fresh AI agent (Claude Opus 5.5). The agent had no web access and saw only the manuscript text and a copy of the package. Old blind-test answers, examples and README were removed from that copy. The instructions are identical for both versions (`prompts/reviewer_prompt.md`). Verification was self-only in all runs.
- **Scoring.** A separate agent saw only the two reviews (labels X/Y, randomised per paper; keys in `key*_DO_NOT_SHOW_SCORER.json`), the ground truth and the manuscript. It scored recall per concern (yes / partial / no), classified every extra request (valid extra / trivial / wrong, checked against the manuscript), and rated each review 1–10 on usefulness to the editor, usefulness to the authors, human-expert quality and calibration (`prompts/scorer_prompt.md`).
- Recall below counts a partial match as half.

## Round 1: the earlier version vs the first human-reviewer version

| Paper | the earlier version recall | new recall | Human-expert rating the earlier version / new | Judged better |
| --- | --- | --- | --- | --- |
| P1 (dev) | 50.0% | 46.4% | 7 / 8 | the earlier version |
| P2 (dev) | 50.0% | 62.5% | 7 / 8 | new |
| P3 (fresh) | 52.3% | 47.7% | 7 / 8 | the earlier version |
| P4 (fresh) | 54.5% | 50.0% | 8 / 7 | the earlier version |
| **All 73 concerns** | **51.4%** | **50.0%** | | |

**No recall gain.** The new version read as more human on three of four papers but raised fewer requests (P1: 15 vs 19). It pushed a central generality concern to a minor comment. The P1 and P2 misses pointed at three things:
- discovery was too cautious ("doubt yourself" and "keep only what matters" were dropping points instead of turning them into questions);
- scope claims resting on hand-picked cases;
- framing claims not checked against what was measured (and against the paper's own nulls).

## Changes made from the development papers only
- `core/HUMAN_REASONING.md`:
  - "be generous while finding, strict while admitting";
  - self-doubt rephrases a point and never drops it;
  - scope claims on a chosen sample (the denominator, validation/test overlap, an equal-information baseline);
  - hold the framing to what was measured;
  - check Discussion speculation against the paper's own nulls;
  - ask about novelty as a question when no literature was retrieved.
- Tool fixes from the reviewers' logs (`friction_notes.md`):
  - a dry run of the gate (`check_concerns`);
  - quote relevance judged on the quote itself, not on the reviewer's gloss, with a retrieval second chance and a numbers match;
  - provenance logging for `verify_quote`, `find_passages`, `lint_review` and `check_concerns`;
  - no fragmentation false alarm from the paper's topic words;
  - `record_first_read` argument order fixed, and earlier first reads kept on record;
  - a UTF-8 command-line runner (`python -m referee.director_cli`);
  - `check_references` is offline unless `online=True`.
- Benchmark leak removed: `core/NATURE_STYLE_REPORT.md` had used Paper2Agent's own numbers as its examples.

## Round 2: refined version vs the earlier version, fresh papers only (new scorer, new random labels)

| Paper | the earlier version recall | refined recall | Valid extra problems the earlier version / refined | Wrong claims | Judged better |
| --- | --- | --- | --- | --- | --- |
| P3 | 52.3% | 52.3% | 4 / 6 | 0 / 0 | refined |
| P4 | 50.0% | 50.0% | 4 / 6 | 0 / 0 | the earlier version |

## What this shows, honestly
- **Recall of real-referee concerns is unchanged.** The refined version ties the earlier version on both fresh papers and closed the first version's small deficit. About half of what the human referees raised is found, by either version.
- **The refined version finds more verified problems the referees did not raise** (6 vs 4 on each fresh paper).
- **No review, by either version, made a claim the scorer found wrong** against the manuscript (0 of 10 reviews). Every recommendation was a major revision, consistent with eLife's "incomplete" evidence assessments for P2, P3 and P4.
- **The human-like changes do not improve recall.** They make the review read more like a referee and leave a working record (first impression, margin notes, questions, an overall judgment with a note to the editor).

## Limits
- One run per paper per version, one reviewing model. A second scoring of the same the earlier version review moved P4 by half a concern, so differences of about one concern are noise.
- P1 is **not blind** for either version: `core/COVERAGE_CHECKLIST.md` was built from its referee reports, and the report-style examples quoted its numbers (now removed).
- Ground truth is what these referees wrote, not everything that is wrong with the papers. The eLife text extraction omits figures and tables for both versions.
- The scorer is also an AI agent. A human-scored subset would make this stronger.
- One refined-version run called the online reference check (it sent title words to Europe PMC, found nothing, and nothing was used); that check is now off by default.
