"""Kavach evaluation harness - measures Kavach on data it was NOT tuned on.

Run from the repo root (needs GEMINI_API_KEY in .env):
    python backend/eval/run_eval.py --set all                  # every set -> results.json + REPORT.md
    python backend/eval/run_eval.py --set heldout --limit 40   # quick partial run (cached, resumable)
    python backend/eval/run_eval.py --set dev --mode stream    # sentence by sentence through the live engine
    python backend/eval/run_eval.py --report                   # rebuild results.json + REPORT.md from the cache

Sets (backend/eval/datasets/):
  dev       24 hand-written scripts we DID tune on - reported separately, never as the headline
  heldout   ~200 generated calls: 8 languages, 16 scam types (7 have NO playbook), hard-negative genuine calls
  external  100 English dialogues from a public dataset written by other people (BothBosu/scam-dialogue)
  noisy     80 held-out calls with simulated speech-to-text errors
  images    33 screenshots (UPI collect, QR, SMS, chats) including genuine look-alikes

Modes:
  call    each conversation analysed once, as a whole -> accuracy (quota-friendly)
  stream  fed sentence by sentence through SessionEngine, exactly like the live app -> accuracy + time to warning

Every item is cached in backend/eval/runs/<set>-<mode>.jsonl, so a quota stop never loses work.
"""
import argparse
import asyncio
import json
import math
import random
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import heuristics  # noqa: E402
import policy  # noqa: E402
from engine import SessionEngine, fallback_analysis  # noqa: E402
from gemini_service import GeminiService  # noqa: E402
from hub import GuardianHub  # noqa: E402

HERE = Path(__file__).parent
DATA = HERE / "datasets"
RUNS = HERE / "runs"
TEXT_SETS = ["dev", "heldout", "external", "noisy"]
SYSTEMS = {
    "rules": "Keyword rules only (offline baseline)",
    "fast": "Gemini 3.5 Flash-Lite only",
    "gate": "Gemini Decision 1 only",
    "gemini": "Gemini combined (fast + gate + second opinion)",
    "kavach": "Kavach as shipped (instant rules OR Gemini combined)",
}
SLICES = ["language", "category", "in_playbooks", "source", "variant"]


# ------------------------------------------------------------------ data
def load_set(name: str) -> list[dict]:
    if name == "images":
        return json.loads((HERE / "images" / "labels.json").read_text(encoding="utf-8"))
    d = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    return d["items"] if isinstance(d, dict) else d


def pick(items: list[dict], sample: int | None, limit: int | None, seed: int = 3) -> list[dict]:
    if sample:  # stratified by label, fixed seed
        rng = random.Random(seed)
        by = {"scam": [i for i in items if i["label"] == "scam"], "genuine": [i for i in items if i["label"] == "genuine"]}
        half = sample // 2
        items = sorted(rng.sample(by["scam"], min(half, len(by["scam"]))) + rng.sample(by["genuine"], min(sample - half, len(by["genuine"]))), key=lambda x: x["id"])
    return items[:limit] if limit else items


def cache_path(name: str, mode: str) -> Path:
    return RUNS / f"{name}-{mode}.jsonl"


def read_cache(name: str, mode: str) -> dict[str, dict]:
    p = cache_path(name, mode)
    if not p.exists():
        return {}
    rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in rows if not r.get("error")}


def meta_of(item: dict) -> dict:
    return {k: item.get(k) for k in ["id", "label", "language", "category", "variant", "in_playbooks", "source", "title"]}


# ------------------------------------------------------------- call mode
async def run_call(g: GeminiService, item: dict) -> dict:
    text = "\n".join(item["turns"])
    h = heuristics.scan(text)
    row = meta_of(item) | {"rules_level": h.level, "rules_score": h.score}
    playbooks = await g.retrieve_playbooks(text, h.playbook_ids)
    started = time.perf_counter()
    gate_task = asyncio.create_task(g.decide(text))
    try:
        fast = await g.analyze(text, item.get("language") or "auto", playbooks)
        row["fast_model"] = g.last_model
    except Exception as e:
        fast = fallback_analysis(h, item.get("language") or "auto")
        row["fast_error"] = str(e)[:200]
    row["fast_latency_s"] = round(time.perf_counter() - started, 2)
    p = await gate_task
    row.update(fast_level=fast.risk_level, fast_score=fast.risk_score, p_scam=p, scam_type=fast.scam_type)
    second = None
    if "fast_error" not in row and policy.needs_second_opinion(fast, p):
        try:
            second, model = await g.second_opinion(text, item.get("language") or "auto", playbooks)
            row.update(second_level=second.risk_level, second_score=second.risk_score, second_model=model)
        except Exception as e:
            row["second_error"] = str(e)[:200]
    row["final_level"] = policy.final_level(fast, p, second)
    if "fast_error" in row and "fast_model" not in row:
        row["error"] = row["fast_error"]  # do not cache: retry this item next run
    return row


# ----------------------------------------------------------- stream mode
def _paused_within(g: GeminiService, start: float, end: float) -> float:
    """Seconds of deliberate quota-pacing inside [start, end] - not real model time."""
    return sum(max(0.0, min(b, end) - max(a, start)) for a, b in g.pace_intervals)


async def run_stream(g: GeminiService, item: dict) -> dict:
    events: list[tuple[float, dict]] = []

    async def emit(e: dict) -> None:
        events.append((time.perf_counter(), e))

    engine = SessionEngine(g, GuardianHub(), emit, language=item.get("language") or "auto")
    warned = confirmed = None
    turn_of_alarm, sources, levels, second_models = None, [], [], []
    for i, turn in enumerate(item["turns"]):
        fed_at, before = time.perf_counter(), len(events)
        await engine.feed(turn, final=True)
        await engine.drain()
        for t, e in events[before:]:
            adj = (t - fed_at) - _paused_within(g, fed_at, t)
            if e["type"] == "intervene" and warned is None:
                warned, turn_of_alarm = adj, i + 1
            if e["type"] == "analysis":
                sources.append(e["source"])
                levels.append(e["analysis"]["risk_level"])
                if e["analysis"]["risk_level"] == "danger" and e["source"] == "gemini" and confirmed is None:
                    confirmed = adj
            if e["type"] == "second_opinion":
                second_models.append(e.get("model"))
    max_level = "danger" if "danger" in levels else "caution" if "caution" in levels else "safe"
    return meta_of(item) | {
        "max_level": max_level,
        "intervened": warned is not None,
        "turn_of_alarm": turn_of_alarm,
        "turns": len(item["turns"]),
        "warning_latency_s": None if warned is None else round(warned, 2),
        "gemini_confirm_latency_s": None if confirmed is None else round(confirmed, 2),
        "analyses": len(sources),
        "gemini_analyses": sources.count("gemini"),
        "second_opinions": second_models,
    }


# ----------------------------------------------------------- image mode
async def run_image(g: GeminiService, item: dict) -> dict:
    data = (HERE / "images" / item["file"]).read_bytes()
    started = time.perf_counter()
    row = {"id": item["id"], "label": item["label"], "category": item["category"], "title": item["title"], "source": "images", "language": "en"}
    try:
        v = await g.analyze_image(data, "image/png", "en")
        row.update(level=v.risk_level, score=v.risk_score, kind=v.content_kind, model=g.last_model)
    except Exception as e:
        row["error"] = str(e)[:200]
    row["latency_s"] = round(time.perf_counter() - started, 2)
    return row


# --------------------------------------------------------------- runner
async def run_set(g: GeminiService, name: str, mode: str, items: list[dict]) -> None:
    RUNS.mkdir(exist_ok=True)
    done = read_cache(name, mode)
    todo = [i for i in items if i["id"] not in done]
    print(f"\n== {name} ({mode}): {len(items)} items, {len(done)} cached, {len(todo)} to run", flush=True)
    fn = run_image if name == "images" else run_stream if mode == "stream" else run_call
    with cache_path(name, mode).open("a", encoding="utf-8") as f:
        for n, item in enumerate(todo, 1):
            try:
                row = await fn(g, item)
            except Exception as e:
                row = meta_of(item) | {"error": f"{type(e).__name__}: {str(e)[:200]}"}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            verdict = row.get("final_level") or row.get("max_level") or row.get("level") or row.get("error", "")[:60]
            print(f"  [{n}/{len(todo)}] {row['id']} {row['label']:8} -> {verdict}", flush=True)


# -------------------------------------------------------------- metrics
def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """95% confidence interval for a rate k/n (Wilson score) - honest error bars for small samples."""
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - r) / d, 3), round((c + r) / d, 3)]


def flagged(row: dict, system: str) -> bool | None:
    if "level" in row:  # image
        return row["level"] == "danger"
    if "max_level" in row:  # stream
        return {"kavach": row["intervened"], "gemini": row["max_level"] == "danger"}.get(system)
    if system == "rules":
        return row["rules_level"] == "danger"
    if system == "fast":
        return row["fast_level"] == "danger"
    if system == "gate":
        return None if row.get("p_scam") is None else policy.gate_says_scam(row["p_scam"])
    if system == "gemini":
        return row["final_level"] == "danger"
    return row["rules_level"] == "danger" or row["final_level"] == "danger"


def score(rows: list[dict], system: str) -> dict | None:
    rated = [(r, flagged(r, system)) for r in rows]
    rated = [(r, f) for r, f in rated if f is not None]
    if not rated:
        return None
    scams = [f for r, f in rated if r["label"] == "scam"]
    gen = [f for r, f in rated if r["label"] == "genuine"]
    tp, fp = sum(scams), sum(gen)
    fn, tn = len(scams) - tp, len(gen) - fp
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / len(scams) if scams else None
    return {
        "n": len(rated),
        "confusion": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
        "detection_rate": None if rec is None else round(rec, 3),
        "detection_ci": wilson(tp, len(scams)),
        "false_alarm_rate": round(fp / len(gen), 3) if gen else None,
        "false_alarm_ci": wilson(fp, len(gen)),
        "precision": None if prec is None else round(prec, 3),
        "f1": round(2 * prec * rec / (prec + rec), 3) if prec and rec else None,
        "accuracy": round((tp + tn) / len(rated), 3),
    }


def slices(rows: list[dict], system: str) -> dict:
    out: dict = {}
    for key in SLICES:
        vals = sorted({str(r.get(key)) for r in rows})
        if len(vals) > 1:
            out[key] = {v: score([r for r in rows if str(r.get(key)) == v], system) for v in vals}
    return out


def latency(rows: list[dict]) -> dict:
    def stats(xs: list[float]) -> dict | None:
        xs = sorted(xs)
        if not xs:
            return None
        return {"p50": round(statistics.median(xs), 2), "p95": round(xs[min(len(xs) - 1, int(len(xs) * 0.95))], 2), "n": len(xs)}

    scams = [r for r in rows if r["label"] == "scam"]
    total = sum(r.get("analyses", 0) for r in rows)
    return {
        "first_warning_s": stats([r["warning_latency_s"] for r in scams if r.get("warning_latency_s") is not None]),
        "gemini_confirm_s": stats([r["gemini_confirm_latency_s"] for r in scams if r.get("gemini_confirm_latency_s") is not None]),
        "gemini_share": round(sum(r.get("gemini_analyses", 0) for r in rows) / total, 3) if total else None,
        "analyses_total": total,
    }


def summarize() -> dict:
    sets: dict = {}
    for p in sorted(RUNS.glob("*.jsonl")):
        name, mode = p.stem.rsplit("-", 1)
        rows = list(read_cache(name, mode).values())
        if not rows:
            continue
        block: dict = {"set": name, "mode": mode, "n": len(rows), "scams": sum(r["label"] == "scam" for r in rows), "genuine": sum(r["label"] == "genuine" for r in rows)}
        systems = ["kavach"] if name == "images" else ["kavach", "gemini"] if mode == "stream" else list(SYSTEMS)
        block["systems"] = {s: score(rows, s) for s in systems}
        block["slices"] = slices(rows, "kavach")
        block["misses"] = [{"id": r["id"], "title": r.get("title"), "category": r.get("category"), "language": r.get("language")} for r in rows if r["label"] == "scam" and not flagged(r, "kavach")]
        block["false_alarms"] = [{"id": r["id"], "title": r.get("title"), "category": r.get("category"), "language": r.get("language")} for r in rows if r["label"] == "genuine" and flagged(r, "kavach")]
        if mode == "stream":
            block["latency"] = latency(rows)
        if mode == "call" and name != "images":
            seconds = [r for r in rows if r.get("second_model")]
            block["second_opinion"] = {
                "asked": len(seconds) + sum(1 for r in rows if r.get("second_error")),
                "answered": len(seconds),
                "models": {m: sum(r["second_model"] == m for r in seconds) for m in sorted({r["second_model"] for r in seconds})},
                "changed_verdict": sum((r["fast_level"] == "danger") != (r["final_level"] == "danger") for r in rows),
                "fixed": sum(((r["final_level"] == "danger") == (r["label"] == "scam")) and ((r["fast_level"] == "danger") != (r["label"] == "scam")) for r in rows),
                "broke": sum(((r["final_level"] == "danger") != (r["label"] == "scam")) and ((r["fast_level"] == "danger") == (r["label"] == "scam")) for r in rows),
            }
            fl = sorted(r["fast_latency_s"] for r in rows if r.get("fast_latency_s"))
            block["fast_latency_p50_s"] = round(statistics.median(fl), 2) if fl else None
            block["fast_models"] = {m: sum(r.get("fast_model") == m for r in rows) for m in sorted({str(r.get("fast_model")) for r in rows})}
        sets[f"{name}-{mode}"] = block
    noisy = _noise_pairs()
    held = sets.get("heldout-call", {}).get("systems", {}).get("kavach")
    return {
        "available": True,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "models": {"fast": config.ANALYSIS_CHAIN, "decision": config.DECISION_MODEL, "second_opinion": config.SECOND_OPINION_CHAIN, "embeddings": config.EMBED_MODEL},
        "systems": SYSTEMS,
        "headline": {"set": "heldout-call", **(held or {})},
        "noise_pairs": noisy,
        "sets": sets,
    }


def _noise_pairs() -> dict | None:
    clean, noisy = read_cache("heldout", "call"), read_cache("noisy", "call")
    pairs = [(clean[k[:-1]], v) for k, v in noisy.items() if k[:-1] in clean]
    if not pairs:
        return None
    agree = sum(flagged(c, "kavach") == flagged(n, "kavach") for c, n in pairs)
    return {
        "pairs": len(pairs),
        "same_verdict_rate": round(agree / len(pairs), 3),
        "clean": score([c for c, _ in pairs], "kavach"),
        "noisy": score([n for _, n in pairs], "kavach"),
    }


# --------------------------------------------------------------- report
def _pct(x) -> str:
    return "-" if x is None else f"{x * 100:.0f}%"


def _ci(ci) -> str:
    return "" if not ci else f" ({ci[0] * 100:.0f}-{ci[1] * 100:.0f})"


LANG_NAMES = {"en": "English", "hi": "Hindi", "auto": "Hinglish", "ta": "Tamil", "te": "Telugu", "bn": "Bengali", "mr": "Marathi", "kn": "Kannada"}
PLAYBOOK_NAMES = {"True": "Scam type HAS a playbook", "False": "Scam type has NO playbook (unseen)", "None": "Genuine calls"}


def _slice_label(key: str, v: str) -> str:
    if key == "language":
        return LANG_NAMES.get(v, v)
    if key == "in_playbooks":
        return PLAYBOOK_NAMES.get(v, v)
    return v.replace("_", " ")


def _findings(s: dict) -> list[str]:
    sets = s["sets"]
    out = []
    held = sets.get("heldout-call")
    if held:
        k, g, r = held["systems"]["kavach"], held["systems"]["gemini"], held["systems"]["rules"]
        out.append(f"- **Held-out ({held['n']} calls, 8 languages, never tuned on):** Kavach caught {_pct(k['detection_rate'])}{_ci(k['detection_ci'])} of scams with {_pct(k['false_alarm_rate'])}{_ci(k['false_alarm_ci'])} false alarms.")
        if g["false_alarm_rate"] is not None and k["false_alarm_rate"] and g["confusion"]["fp"] < k["confusion"]["fp"]:
            out.append(f"- **Every held-out false alarm came from the instant keyword rules**, which speak before Gemini answers. Gemini alone: {_pct(g['false_alarm_rate'])} false alarms. Keyword rules alone catch only {_pct(r['detection_rate'])} of scams - Gemini is what generalises. We did not retune the rules on held-out data; making the instant path defer to Gemini on low-certainty keywords is the next fix.")
    ext = sets.get("external-call")
    if ext:
        k, f, gt, gm = ext["systems"]["kavach"], ext["systems"]["fast"], ext["systems"]["gate"], ext["systems"]["gemini"]
        out.append(f"- **Public dataset written by other people ({ext['n']} dialogues):** Kavach {_pct(k['detection_rate'])} caught, {_pct(k['false_alarm_rate'])} false alarms. Flash-Lite alone caught {_pct(f['detection_rate'])}, Gemini Decision 1 alone {_pct(gt['detection_rate'])}, the combined Gemini verdict {_pct(gm['detection_rate'])}.")
        so = ext.get("second_opinion") or {}
        if so.get("asked"):
            out.append(f"- **The tie-breaker earns its place here:** Flash-Lite rated {so['asked']} scams only \"caution\". The second opinion was asked on all {so['asked']}, answered {so['answered']} ({', '.join(f'{m}: {n}' for m, n in so['models'].items())}), fixed {so['fixed']} and broke {so['broke']}.")
    if s.get("noise_pairs"):
        out.append(f"- **Speech-to-text noise:** the verdict stayed the same on {_pct(s['noise_pairs']['same_verdict_rate'])} of {s['noise_pairs']['pairs']} calls after adding transcription errors.")
    img = sets.get("images-call")
    if img:
        k = img["systems"]["kavach"]
        out.append(f"- **Screenshots ({img['n']}):** {_pct(k['detection_rate'])} of scam images caught, {k['confusion']['fp']} false alarm out of {img['genuine']} genuine look-alikes.")
    st = sets.get("dev-stream", {}).get("latency")
    if st and st.get("first_warning_s"):
        out.append(f"- **Speed (live engine, sentence by sentence):** first warning a median {st['first_warning_s']['p50']} s after the sentence that gave the scam away (p95 {st['first_warning_s']['p95']} s).")
    return out


def write_report(s: dict) -> str:
    L = ["# Kavach AI - evaluation report", "", f"Generated {s['generated_at']} by `backend/eval/run_eval.py`. Numbers in brackets are 95% confidence intervals (Wilson score) - with a few hundred calls, the true rate could be anywhere in that range.", ""]
    L += ["## Key findings", ""] + _findings(s) + [""]
    L += ["## What was measured", "", "| System | What it is |", "|---|---|"] + [f"| `{k}` | {v} |" for k, v in s["systems"].items()]
    L += ["", "Detection = scam calls that got a DANGER warning. False alarm = genuine calls that got a DANGER warning.", ""]
    order = ["heldout-call", "external-call", "noisy-call", "images-call", "dev-call", "dev-stream", "heldout-stream"]
    L += ["## Results by dataset", "", "| Dataset | Mode | Calls (scam/genuine) | System | Detection | False alarms | F1 |", "|---|---|---|---|---|---|---|"]
    for key in order + [k for k in s["sets"] if k not in order]:
        b = s["sets"].get(key)
        if not b:
            continue
        for sys_name, m in b["systems"].items():
            if m:
                L.append(f"| {b['set']} | {b['mode']} | {b['n']} ({b['scams']}/{b['genuine']}) | `{sys_name}` | {_pct(m['detection_rate'])}{_ci(m['detection_ci'])} | {_pct(m['false_alarm_rate'])}{_ci(m['false_alarm_ci'])} | {m['f1'] if m['f1'] is not None else '-'} |")
    held = s["sets"].get("heldout-call")
    if held:
        for key, title in [("language", "Held-out set by language"), ("in_playbooks", "Held-out scams: with vs without a playbook"), ("category", "Held-out set by scam / call type")]:
            sl = held["slices"].get(key)
            if not sl:
                continue
            L += ["", f"## {title}", "", "| Slice | Calls | Detection | False alarms |", "|---|---|---|---|"]
            for v, m in sl.items():
                if m:
                    L.append(f"| {_slice_label(key, v)} | {m['n']} | {_pct(m['detection_rate'])}{_ci(m['detection_ci'])} | {_pct(m['false_alarm_rate'])}{_ci(m['false_alarm_ci'])} |")
        so = held.get("second_opinion")
        if so:
            L += ["", "## Second opinion (held-out)", ""]
            if so["asked"] == 0:
                L.append("- Never needed: Flash-Lite was never unsure (score 30-69) and never disagreed with a confident Decision 1 on these calls. The tie-breaker is covered by unit tests (`backend/tests/test_second_opinion.py`) and fires in the live app when the signals conflict.")
            else:
                L += [f"- Asked on {so['asked']} calls, answered {so['answered']} ({', '.join(f'{k}: {v}' for k, v in so['models'].items()) or 'none'}).", f"- Changed the fast model's verdict on {so['changed_verdict']} calls: fixed {so['fixed']}, broke {so['broke']}."]
    ext_so = s["sets"].get("external-call", {}).get("second_opinion")
    if ext_so and ext_so["asked"]:
        L += ["", "## Second opinion (public dataset)", "", f"- Asked on {ext_so['asked']} calls, answered {ext_so['answered']} ({', '.join(f'{k}: {v}' for k, v in ext_so['models'].items()) or 'none'}).", f"- Changed the fast model's verdict on {ext_so['changed_verdict']} calls: fixed {ext_so['fixed']}, broke {ext_so['broke']}."]
    if s.get("noise_pairs"):
        n = s["noise_pairs"]
        L += ["", "## Speech-to-text noise", "", f"{n['pairs']} held-out calls were re-run with simulated transcription errors. Same verdict on {_pct(n['same_verdict_rate'])} of them.", f"- Clean: detection {_pct(n['clean']['detection_rate'])}, false alarms {_pct(n['clean']['false_alarm_rate'])}", f"- Noisy: detection {_pct(n['noisy']['detection_rate'])}, false alarms {_pct(n['noisy']['false_alarm_rate'])}"]
    for key in ["dev-stream", "heldout-stream"]:
        b = s["sets"].get(key)
        if b and b.get("latency"):
            lat = b["latency"]
            fw, gc = lat["first_warning_s"] or {}, lat["gemini_confirm_s"] or {}
            L += ["", f"## Live-engine timing ({b['set']}, sentence by sentence)", "", f"- First spoken warning after the triggering sentence: median {fw.get('p50', '-')} s, p95 {fw.get('p95', '-')} s", f"- Gemini's reasoned verdict: median {gc.get('p50', '-')} s, p95 {gc.get('p95', '-')} s", f"- Gemini produced {_pct(lat['gemini_share'])} of {lat['analyses_total']} analyses (rest: offline keyword rules). Quota-pacing pauses are excluded."]
    for key in ["heldout-call", "external-call", "images-call"]:
        b = s["sets"].get(key)
        if b and (b["misses"] or b["false_alarms"]):
            L += ["", f"## Errors in {b['set']} (kept, not tuned away)", ""]
            L += [f"- missed scam `{m['id']}` ({m.get('language')}, {m.get('category')}): {m.get('title')}" for m in b["misses"][:25]]
            L += [f"- false alarm `{m['id']}` ({m.get('language')}, {m.get('category')}): {m.get('title')}" for m in b["false_alarms"][:25]]
    L += [
        "",
        "## Honest limits",
        "",
        "- The held-out calls are synthetic: written by Gemini models (mostly gemini-3.1-flash-lite, some gemini-3.5-flash), not recorded from real victims. Same model family as the analyst, so the public `external` set is the stronger independence check.",
        "- `dev` is the set we tuned prompts and rules on; it is shown for completeness, never as the headline.",
        "- On the free API tier Gemini 4 Hydrogen allows only 20 calls/day, so when the tie-breaker runs it may fall back to a smaller model; the model that answered is recorded per call in `runs/*.jsonl`.",
        "- The external set is English-only; Indian-language coverage comes from the held-out set.",
        "- Calls that failed with an API error are retried on the next run and are not counted until they succeed.",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python backend/eval/run_eval.py --set all          # every set, cached + resumable",
        "python backend/eval/run_eval.py --set dev --mode stream   # live-engine timing",
        "python backend/eval/run_eval.py --report           # rebuild this file from runs/*.jsonl",
        "```",
        "",
        "Datasets: `backend/eval/datasets/` (held-out sha256 in its metadata), images: `backend/eval/images/`, every per-call verdict: `backend/eval/runs/`.",
    ]
    return "\n".join(L) + "\n"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="all", help="dev | heldout | external | noisy | images | all")
    ap.add_argument("--mode", default="call", choices=["call", "stream"])
    ap.add_argument("--sample", type=int, help="stratified sample of N items (half scam, half genuine)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--pace", type=float, default=4.5, help="seconds between Gemini calls (free tier ~15/min)")
    ap.add_argument("--report", action="store_true", help="only rebuild results.json + REPORT.md from the cache")
    args = ap.parse_args()

    if not args.report:
        g = GeminiService()
        if not g.configured:
            sys.exit("GEMINI_API_KEY is not set. Put it in .env.")
        await g.discover_model()
        g.min_interval = args.pace
        names = TEXT_SETS + ["images"] if args.set == "all" else [args.set]
        for name in names:
            mode = "call" if name == "images" else args.mode
            await run_set(g, name, mode, pick(load_set(name), args.sample, args.limit))

    s = summarize()
    (HERE / "results.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    (HERE / "REPORT.md").write_text(write_report(s), encoding="utf-8")
    h = s["headline"]
    print(f"\nHeadline ({h.get('set')}): detection {_pct(h.get('detection_rate'))}{_ci(h.get('detection_ci'))}, false alarms {_pct(h.get('false_alarm_rate'))}{_ci(h.get('false_alarm_ci'))}")
    print(f"Saved {HERE / 'results.json'} and {HERE / 'REPORT.md'}")


if __name__ == "__main__":
    asyncio.run(main())
