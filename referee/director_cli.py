"""Call any director tool from a shell, without MCP and without writing Python.

    python -m referee.director_cli TOOL [--id MANUSCRIPT_ID] [--args FILE.json | --args -]

Arguments are a JSON object (from a file, or stdin with `-`) whose keys are the tool's parameters. Output is
UTF-8 JSON on stdout, so it works on consoles with a non-UTF-8 code page (for example GBK on Windows).

Examples:
    python -m referee.director_cli start_review --args '{"path": "paper.pdf"}'     (inline JSON also works)
    python -m referee.director_cli playbook --args '{"stage": "adjudicate"}'
    python -m referee.director_cli add_margin_note --id 1a2b3c --args note.json
    python -m referee.director_cli check_concerns --id 1a2b3c --args concerns.json
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import direction as D
from . import reading as R

# tools that take a Session as their first argument
SESSION_TOOLS = {
    "verify_quote": D.verify_quote, "find_passages": D.find_passages, "check_numbers": D.check_numbers,
    "check_references": D.check_references, "check_writing": D.check_writing_tool, "trace_claim": D.trace_claim,
    "check_concerns": D.check_concerns, "submit_concerns": D.submit_concerns,
    "record_first_read": R.record_first_read, "add_margin_note": R.add_margin_note, "resolve_note": R.resolve_note,
}
PLAIN_TOOLS = {
    "playbook": D.playbook, "start_review": D.start_review, "lint_review": D.lint_review,
    "inspect_code": D.inspect_code, "provenance": D.provenance, "reading_status": R.status,
}


def _load_args(spec: str | None) -> dict[str, Any]:
    if not spec:
        return {}
    if spec == "-":
        return json.loads(sys.stdin.read() or "{}")
    if spec.lstrip().startswith("{"):
        return json.loads(spec)
    with open(spec, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(prog="python -m referee.director_cli", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool", choices=sorted(SESSION_TOOLS) + sorted(PLAIN_TOOLS))
    ap.add_argument("--id", dest="manuscript_id", help="manuscript id from start_review (for session tools, and reading_status/provenance)")
    ap.add_argument("--args", help="JSON object of tool arguments: a file path, '-' for stdin, or inline JSON")
    ns = ap.parse_args(argv)
    kwargs = _load_args(ns.args)
    if ns.tool in SESSION_TOOLS:
        if not ns.manuscript_id:
            ap.error(f"{ns.tool} needs --id MANUSCRIPT_ID")
        out = SESSION_TOOLS[ns.tool](D.Session.load(ns.manuscript_id), **kwargs)
    elif ns.tool in ("reading_status", "provenance"):
        if not ns.manuscript_id:
            ap.error(f"{ns.tool} needs --id MANUSCRIPT_ID")
        out = PLAIN_TOOLS[ns.tool](ns.manuscript_id)
    else:
        out = PLAIN_TOOLS[ns.tool](**kwargs)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1, default=str)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
