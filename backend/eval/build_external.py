"""Build the EXTERNAL evaluation set from a public dataset Kavach's authors did not write.

    python backend/eval/build_external.py     # writes backend/eval/datasets/external.json

Source: Hugging Face "BothBosu/scam-dialogue" (Apache-2.0), 1,280 labelled phone dialogues
(label 1 = scam, 0 = genuine; types like SSN, refund, tech support, appointment, wrong number...).
It is US-centric, which is the point: it checks that Kavach generalises beyond the Indian scripts it was built with.
We take a fixed, balanced, stratified sample of 100 (seed 7) and strip the "caller:/receiver:" labels,
because live speech-to-text gives no speaker labels.
"""
import json
import random
import re
import urllib.request
from collections import defaultdict
from pathlib import Path

DATASET = "BothBosu/scam-dialogue"
OUT = Path(__file__).parent / "datasets" / "external.json"
N_PER_LABEL = 50
SEED = 7


def fetch_all() -> list[dict]:
    rows: list[dict] = []
    for offset in range(0, 1300, 100):
        url = f"https://datasets-server.huggingface.co/rows?dataset={DATASET}&config=default&split=train&offset={offset}&length=100"
        with urllib.request.urlopen(url, timeout=30) as r:
            page = json.load(r)
        rows.extend(x["row"] for x in page["rows"])
        if len(page["rows"]) < 100:
            break
    return rows


def to_turns(dialogue: str) -> list[str]:
    parts = re.split(r"\b(?:caller|receiver)\s*:\s*", dialogue, flags=re.I)
    turns = [p.strip() for p in parts if p.strip()]
    return turns[:14]  # long calls are trimmed; the decisive part is almost always early


def main() -> None:
    rows = fetch_all()
    by_label_type: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        by_label_type[("scam" if str(r["label"]) == "1" else "genuine", r["type"])].append(r)
    rng = random.Random(SEED)
    items = []
    for label in ("scam", "genuine"):
        groups = {t: v for (lbl, t), v in by_label_type.items() if lbl == label}
        for v in groups.values():
            rng.shuffle(v)
        picked: list[dict] = []
        while len(picked) < N_PER_LABEL and any(groups.values()):  # round-robin across types = stratified
            for t in sorted(groups):
                if groups[t] and len(picked) < N_PER_LABEL:
                    picked.append(groups[t].pop())
        for r in picked:
            items.append({
                "id": f"x{len(items):03d}",
                "label": label,
                "language": "en",
                "category": r["type"],
                "variant": "external",
                "in_playbooks": None,
                "title": f"{r['type']} ({label})",
                "turns": to_turns(r["dialogue"]),
                "source": "external-public",
            })
    meta = {
        "name": "External public set",
        "source": f"https://huggingface.co/datasets/{DATASET}",
        "license": "Apache-2.0",
        "rows_available": len(rows),
        "count": len(items),
        "seed": SEED,
        "note": "Balanced stratified sample. Speaker labels removed to match live speech-to-text.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"meta": meta, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
