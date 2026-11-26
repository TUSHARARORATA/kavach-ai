"""Evaluation harness: how good is Kavach on scripted scam and genuine calls?

Run from the repo root (needs GEMINI_API_KEY in .env):
    python backend/eval/run_eval.py              # real Gemini  -> writes backend/eval/results.json
    python backend/eval/run_eval.py --offline    # keyword rules only (baseline) -> results_offline.json

Each script is fed sentence by sentence through the SAME SessionEngine the live app uses.
Metrics (matching the pitch slide):
  detection_rate       scam scripts where Kavach reached DANGER and intervened
  false_alarm_rate     genuine scripts where Kavach reached DANGER (target < 5%)
  caution_on_genuine   genuine scripts that reached at least "caution"
  time to first warning  seconds from the sentence that triggered the alarm to the spoken intervention
"""
import argparse
import asyncio
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import SessionEngine  # noqa: E402
from gemini_service import GeminiService  # noqa: E402
from hub import GuardianHub  # noqa: E402

HERE = Path(__file__).parent


def _paused_within(gemini: GeminiService, start: float, end: float) -> float:
    """Seconds of deliberate quota-pacing that fell inside [start, end] (not real model time)."""
    total = 0.0
    for a, b in gemini.pace_intervals:
        overlap = min(b, end) - max(a, start)
        if overlap > 0:
            total += overlap
    return total


async def run_script(gemini: GeminiService, script: dict) -> dict:
    events: list[tuple[float, dict]] = []

    async def emit(e: dict) -> None:
        events.append((time.perf_counter(), e))

    engine = SessionEngine(gemini, GuardianHub(), emit, language=script["language"])
    warned_after: float | None = None  # first spoken warning (instant keyword rules or Gemini)
    gemini_confirmed_after: float | None = None  # first Gemini analysis at DANGER
    sources: list[str] = []
    max_level = "safe"
    turn_of_alarm = None
    for i, turn in enumerate(script["turns"]):
        fed_at = time.perf_counter()
        before = len(events)
        await engine.feed(turn, final=True)
        await engine.drain()
        for t, e in events[before:]:
            # latency = real time from the sentence to the event, minus our own quota-pacing pauses
            adj = (t - fed_at) - _paused_within(gemini, fed_at, t)
            if e["type"] == "intervene" and warned_after is None:
                warned_after = adj
                turn_of_alarm = i + 1
            if e["type"] == "analysis":
                sources.append(e["source"])
                lvl = e["analysis"]["risk_level"]
                if lvl == "danger" and gemini_confirmed_after is None and e["source"] == "gemini":
                    gemini_confirmed_after = adj
                if lvl == "danger" or (lvl == "caution" and max_level == "safe"):
                    max_level = lvl
    return {
        "id": script["id"],
        "title": script["title"],
        "label": script["label"],
        "max_level": max_level,
        "intervened": warned_after is not None,
        "turn_of_alarm": turn_of_alarm,
        "turns": len(script["turns"]),
        "warning_latency_s": round(warned_after, 2) if warned_after is not None else None,
        "gemini_confirm_latency_s": round(gemini_confirmed_after, 2) if gemini_confirmed_after is not None else None,
        "analyses": len(sources),
        "gemini_analyses": sources.count("gemini"),
    }


def pct(x: float) -> float:
    return round(x, 3)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="keyword rules only (no Gemini)")
    args = ap.parse_args()

    gemini = GeminiService()
    if args.offline:
        gemini.client = None
        mode = "offline-rules"
    else:
        if not gemini.configured:
            sys.exit("GEMINI_API_KEY is not set. Put it in .env or use --offline.")
        await gemini.discover_model()
        mode = "gemini"
    scripts = json.loads((HERE / "scripts.json").read_text(encoding="utf-8"))
    # Free-tier quota is ~15 requests/min per model, so run one script at a time and pace the calls.
    if not args.offline:
        gemini.min_interval = 4.5
    sem = asyncio.Semaphore(1)

    async def guarded(s: dict) -> dict:
        async with sem:
            r = await run_script(gemini, s)
            print(f"{r['id']} {r['label']:8} -> {r['max_level']:8} warn={r['warning_latency_s']}s gemini_confirm={r['gemini_confirm_latency_s']}s gemini={r['gemini_analyses']}/{r['analyses']}  {r['title']}", flush=True)
            return r

    results = await asyncio.gather(*[guarded(s) for s in scripts])
    scams = [r for r in results if r["label"] == "scam"]
    genuine = [r for r in results if r["label"] == "genuine"]
    lat = sorted(r["warning_latency_s"] for r in scams if r["warning_latency_s"] is not None)
    glat = sorted(r["gemini_confirm_latency_s"] for r in scams if r["gemini_confirm_latency_s"] is not None)
    total_analyses = sum(r["analyses"] for r in results)
    gemini_analyses = sum(r["gemini_analyses"] for r in results)
    summary = {
        "mode": mode,
        "gemini_share": pct(gemini_analyses / total_analyses) if total_analyses else 0.0,
        "analyses_total": total_analyses,
        "analyses_from_gemini": gemini_analyses,
        "model": gemini.model if mode == "gemini" else "keyword rules",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "scam_count": len(scams),
        "genuine_count": len(genuine),
        "detection_rate": pct(sum(r["intervened"] for r in scams) / len(scams)),
        "false_alarm_rate": pct(sum(r["intervened"] for r in genuine) / len(genuine)),
        "caution_on_genuine_rate": pct(sum(r["max_level"] != "safe" for r in genuine) / len(genuine)),
        "first_warning_p50_s": round(statistics.median(lat), 1) if lat else None,
        "first_warning_p95_s": round(lat[min(len(lat) - 1, int(len(lat) * 0.95))], 1) if lat else None,
        "within_5s_rate": pct(sum(1 for x in lat if x <= 5) / len(scams)),
        "gemini_confirm_p50_s": round(statistics.median(glat), 1) if glat else None,
        "gemini_confirm_within_10s_rate": pct(sum(1 for x in glat if x <= 10) / len(scams)),
        "scripts": results,
    }
    out = HERE / ("results_offline.json" if args.offline else "results.json")
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\n" + json.dumps({k: v for k, v in summary.items() if k != "scripts"}, indent=2))
    print(f"\nSaved {out}")
    missed = [r["title"] for r in scams if not r["intervened"]]
    false_alarms = [r["title"] for r in genuine if r["intervened"]]
    if missed:
        print("MISSED SCAMS:", missed)
    if false_alarms:
        print("FALSE ALARMS:", false_alarms)


if __name__ == "__main__":
    asyncio.run(main())
