Turn the public peer reviews of one manuscript into a fixed ground-truth list of distinct reviewer concerns. This list will later be used to score AI-written reviews, so it must be faithful to what the reviewers actually asked and written BEFORE any AI review is seen.

Read ONLY: {REVIEWS} (the eLife assessment and the public reviews, HTML-ish text). Do not read any other file and do not use the web.

Write {OUT}:
- First line: `# {PID} ground truth`, then one line with the eLife assessment's significance and strength-of-evidence words (for example "important / solid"), quoted from the assessment.
- Then a Markdown table with columns `| # | Reviewer concern (paraphrased) | Raised by | Weight |`.
  - One row per DISTINCT concern. Merge the same point raised by several reviewers into one row and list all of them under Raised by (R1, R2, R3).
  - Paraphrase in one line (at most about 20 words), specific enough that a scorer can decide whether another review raised the same point.
  - Weight: `major` if the reviewer treats it as bearing on the conclusions or asks for new analyses or evidence; `minor` for presentation, typos, figure tweaks, small clarifications.
  - Do not include praise, summaries or the authors' response.

Your final message: the number of concerns (major / minor) and the assessment words. Nothing else.
