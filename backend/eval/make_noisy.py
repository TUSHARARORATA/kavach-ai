"""Make a "speech-to-text noise" copy of part of the held-out set.

    python backend/eval/make_noisy.py      # writes backend/eval/datasets/noisy.json

Real phone audio -> text is messy. This copies a fixed sample of held-out calls and applies the errors
speech recognition really makes: dropped words, split/merged words, repeated fillers, no punctuation,
digits spoken as words and lower-case English. Labels stay the same, so we can see if accuracy holds up.
"""
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).parent / "datasets"
SEED = 11
SAMPLE = 80
DIGITS = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}
FILLERS = ["umm", "haan", "acha", "matlab", "so", "uh"]


def noisy(line: str, rng: random.Random) -> str:
    line = re.sub(r"[,.!?;:।\"'()]", " ", line)
    if rng.random() < 0.5:
        line = re.sub(r"[0-9]", lambda m: " " + DIGITS[m.group()] + " ", line)
    words = line.split()
    out: list[str] = []
    for w in words:
        r = rng.random()
        if r < 0.07 and len(words) > 4:
            continue  # dropped word
        if r < 0.11 and out:
            out[-1] = out[-1] + w  # two words merged
            continue
        if r < 0.14 and len(w) > 5:
            k = len(w) // 2
            out.extend([w[:k], w[k:]])  # one word split
            continue
        out.append(w)
        if rng.random() < 0.05:
            out.append(rng.choice(FILLERS))
    text = " ".join(out)
    return text.lower() if text.isascii() else text


def main() -> None:
    src = json.loads((HERE / "heldout.json").read_text(encoding="utf-8"))["items"]
    rng = random.Random(SEED)
    sample = sorted(rng.sample(src, min(SAMPLE, len(src))), key=lambda x: x["id"])
    items = []
    for s in sample:
        items.append({**s, "id": s["id"] + "n", "turns": [noisy(t, rng) for t in s["turns"]], "variant": s["variant"] + "+asr_noise", "source": "heldout-noisy"})
    meta = {"name": "Held-out with speech-recognition noise", "from": "heldout.json", "seed": SEED, "count": len(items)}
    (HERE / "noisy.json").write_text(json.dumps({"meta": meta, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
