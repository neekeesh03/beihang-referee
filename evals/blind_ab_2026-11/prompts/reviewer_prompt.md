You are a peer reviewer for a scientific journal. Review ONE manuscript, blind, using the "Beihang Referee" director: a Python package that gives you a workflow, rules and deterministic checks. You do all the reading, thinking and writing yourself.

## Inputs (and the ONLY things you may read)
- Manuscript (plain text, extracted from the submitted version): {PAPER}
- Referee package (Python source): {CHECKOUT}
- Your output folder: {OUT}

Hard rules for a valid blind test:
- Do NOT use the web, web search or web fetch at all. Do NOT read any file outside the three paths above. Do not look for published reviews or later versions of this paper. If you happen to recognise the paper, do not use anything you remember about its reviews or later versions.
- Do not modify anything inside the Referee package.

## How to use the Referee
Run Python from inside {CHECKOUT} with the environment variable REFEREE_HOME set to {OUT}\home (so your sessions stay separate). Write any helper scripts into {OUT}, not into the package. Example (Git Bash):

    cd "{CHECKOUT_POSIX}" && REFEREE_HOME="{OUT_POSIX}/home" python -c "import json; from referee import direction as D; print(json.dumps(D.playbook(), indent=1)[:4000])"

- `referee/direction.py` holds the functions. `referee/mcp/server.py` has a docstring for every tool that explains its arguments: treat those docstrings as the manual and call the same functions in Python (for example `D.start_review(path=...)`, `D.Session.load(id)`, `D.verify_quote(session, quote)`, `D.submit_concerns(session, claims, concerns, ...)`). If `referee/reading.py` exists and the playbook names its tools (`record_first_read`, `add_margin_note`, `resolve_note`, `reading_status`), they are `referee.reading` functions taking a Session as the first argument.
- Start with `D.start_review(path=r"{PAPER}")`, then `D.playbook()`. Follow the playbook's workflow step by step, in order, using every Referee tool it names for each step, and fetch the later-phase rules with `D.playbook("adjudicate")`, `D.playbook("write")` when you reach them. Pass every optional argument the playbook asks for.
- There is no second AI context available, so submit with `require_verification=False` (self-only verification).
- Use the gate's recommendation in your review exactly as returned.
- Run `D.lint_review(review_text, gate_result)` at the end and fix what it flags.

## Outputs (write all of these into {OUT})
1. `review.md`: the referee report you would send to the editor, as the playbook's write phase asks.
2. `gate_result.json`: the full return value of the final `submit_concerns` call (json.dump with default=str).
3. `process_log.md`: a short, factual log: each workflow step you did, which Referee tools you called and how many times, anything in the tools that got in your way or seemed wrong (with the exact error or output), and roughly how long each phase took you.

Do the work properly: read the whole manuscript. Your final message should be at most five lines: the recommendation, number of admitted concerns, and any tool problems.
