"""Export the backend's deterministic data for the browser-only (GitHub Pages) copy.

    python tools/export_pages_data.py

One source of truth: the keyword rules, playbooks and saved evaluation results are read from
backend/ and written as JSON for the frontend. No Gemini call is made and no key is needed.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
import heuristics  # noqa: E402

OUT = ROOT / "frontend" / "src" / "lib" / "local"
PUBLIC = ROOT / "frontend" / "public" / "data"

# Python's \b and \d know every script; JavaScript's only know ASCII. Rewrite them so both engines agree.
WORD = r"[\p{L}\p{N}_]"
JS_B = rf"(?:(?<={WORD})(?!{WORD})|(?<!{WORD})(?={WORD}))"


def to_js(pattern: str) -> str:
    pattern = re.sub(r"\[([^\]]*)\\d([^\]]*)\]", r"[\1\\p{Nd}\2]", pattern)
    return pattern.replace(r"\b", JS_B).replace(r"\d", r"\p{Nd}")


def dump(path: Path, data: object, indent: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf-8")


rules = [{"id": i, "pattern": to_js(p), "weight": w, "label": label, "playbooks": list(pb)} for i, p, w, label, pb in heuristics._RULES]
dump(OUT / "rules.json", {"rules": rules, "interventions": heuristics.OFFLINE_INTERVENTIONS}, 1)
dump(OUT / "playbooks.json", json.loads((ROOT / "backend/playbooks.json").read_text(encoding="utf-8")), 1)

# Saved results of the full version, plus the held-out calls with the Gemini verdicts recorded for them.
dump(PUBLIC / "eval-results.json", json.loads((ROOT / "backend/eval/results.json").read_text(encoding="utf-8")))
items = json.loads((ROOT / "backend/eval/datasets/heldout.json").read_text(encoding="utf-8"))["items"]
runs = {r["id"]: r for r in map(json.loads, (ROOT / "backend/eval/runs/heldout-call.jsonl").read_text(encoding="utf-8").splitlines())}
KEEP = ("fast_level", "p_scam", "second_model", "final_level", "rules_level", "rules_score")
dump(
    PUBLIC / "heldout-recorded.json",
    [
        {k: i.get(k) for k in ("id", "label", "language", "category", "in_playbooks", "title", "turns")} | {"recorded": {k: runs[i["id"]].get(k) for k in KEEP}}
        for i in items
    ],
)
print(f"{len(rules)} rules, {len(items)} held-out calls exported")
