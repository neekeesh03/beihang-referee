"""epp_to_text.py EPP_JSON OUT_DIR -> manuscript.txt (article only) and reviews.txt (peer review, kept apart)."""
import json, os, sys

def text(node):
    if node is None: return ""
    if isinstance(node, str): return node
    if isinstance(node, list): return "".join(text(x) for x in node)
    if isinstance(node, dict):
        t = node.get("type")
        if t == "Heading":
            return "\n\n" + "#" * int(node.get("depth", 2)) + " " + text(node.get("content")) + "\n\n"
        if t in ("Paragraph",):
            return text(node.get("content")) + "\n\n"
        if t == "Figure" or t == "Table":
            lab = text(node.get("label")); cap = text(node.get("caption"))
            return f"\n[{t} {lab}] {cap}\n\n"
        if t == "Cite": return text(node.get("content")) or ""
        if t in ("List",):
            return "".join("- " + text(i.get("content") if isinstance(i, dict) else i).strip() + "\n" for i in node.get("items", [])) + "\n"
        for k in ("content", "caption", "items", "rows", "cells"):
            if k in node: return text(node[k])
        return ""
    return ""

d = json.load(open(sys.argv[1], encoding="utf-8")); a = d["article"]; art = a["article"]
os.makedirs(sys.argv[2], exist_ok=True)
ms = f"# {art.get('title')}\n\n## Abstract\n\n{text(art.get('abstract'))}\n{text(art.get('content'))}"
open(os.path.join(sys.argv[2], "manuscript.txt"), "w", encoding="utf-8").write(ms)
pr = a.get("peerReview") or {}
parts = []
ev = pr.get("evaluationSummary")
if ev: parts.append("## eLife assessment\n\n" + text(ev.get("text") if isinstance(ev, dict) else ev))
for r in pr.get("reviews") or []:
    parts.append("## Review\n\n" + (r.get("text") if isinstance(r.get("text"), str) else text(r.get("text"))))
ar = pr.get("authorResponse")
open(os.path.join(sys.argv[2], "reviews.txt"), "w", encoding="utf-8").write("\n\n".join(parts))
print("manuscript words", len(ms.split()), "| reviews", len(pr.get("reviews") or []), "| posted", a.get("preprintPosted"), "| published", a.get("published"))
