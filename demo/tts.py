"""Voice-over for the demo video, generated offline with Kokoro (open-weights text-to-speech).

    demo/.venv/bin/python demo/tts.py

Numbers in script.json like {heldout_det} are filled from backend/eval/results.json, so the voice
always says exactly what the evaluation measured.
"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

HERE = Path(__file__).parent
WORK = HERE / "work"
VOICE = "af_heart"
SPEED = 1.08
SR = 24000


def numbers() -> dict:
    r = json.loads((HERE.parent / "backend" / "eval" / "results.json").read_text())
    held = r["sets"]["heldout-call"]
    ext = r["sets"]["external-call"]
    return {
        "heldout_n": held["n"],
        "heldout_det": round(held["systems"]["kavach"]["detection_rate"] * 100),
        "heldout_fa": round(held["systems"]["kavach"]["false_alarm_rate"] * 100),
        "external_n": ext["n"],
        "external_det": round(ext["systems"]["kavach"]["detection_rate"] * 100),
    }


def main() -> None:
    nums = numbers()
    lines = {k: v.format(**nums) for k, v in json.loads((HERE / "script.json").read_text()).items()}
    (WORK / "voice").mkdir(parents=True, exist_ok=True)
    (WORK / "lines.json").write_text(json.dumps(lines, indent=1, ensure_ascii=False))
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    durations = {}
    for key, text in lines.items():
        audio = np.concatenate([chunk[2].numpy() for chunk in pipe(text, voice=VOICE, speed=SPEED)])
        idx = np.where(np.abs(audio) > 0.01)[0]
        audio = audio[max(idx[0] - 240, 0) : idx[-1] + 2400]
        sf.write(WORK / "voice" / f"{key}.wav", audio, SR)
        durations[key] = round(len(audio) / SR, 3)
        print(key, durations[key])
    (WORK / "durations.json").write_text(json.dumps(durations, indent=1))
    words = sum(len(t.split()) for t in lines.values())
    total = sum(durations.values())
    print("TOTAL speech", round(total, 1), "s,", words, "words,", round(words / total * 60), "wpm")


if __name__ == "__main__":
    main()
