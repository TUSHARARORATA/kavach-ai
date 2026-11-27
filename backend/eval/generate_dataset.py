"""Generate the HELD-OUT evaluation set: ~200 phone-call transcripts across 8 Indian languages.

    python backend/eval/generate_dataset.py            # writes backend/eval/datasets/heldout.json

Why this exists: judges want proof on varied data, not on the handful of scripts we tuned on.
- Written by a bigger model (gemini-3.5-flash) than the one Kavach uses to judge calls (gemini-3.5-flash-lite).
  Same family, so this is NOT fully independent - backend/eval/build_external.py adds a human-written public set.
- Resumable: every finished batch is appended to datasets/.heldout_cache.jsonl, so a quota stop loses nothing.
- Built from a fixed grid (language x scam type x tactic, plus "hard negative" genuine calls), seed 42.
- 7 of the 16 scam types have NO playbook in Kavach, to test generalisation.
- Generated once, then frozen (sha256 in the metadata). Kavach is never tuned on this file.
"""
import hashlib
import json
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "datasets" / "heldout.json"
load_dotenv(ROOT / ".env")

CACHE = OUT.with_name(".heldout_cache.jsonl")
# Free tier gives gemini-4-hydrogen only 20 requests/day, so the bulk of the set is written by gemini-3.5-flash.
MODEL = os.getenv("GENERATOR_MODEL", "gemini-3.5-flash")
SEED = 42
PER_CALL = 5

LANGUAGES = {
    "en": "Indian English",
    "hi": "Hindi in Devanagari script",
    "auto": "Hinglish (Hindi-English mix written in Roman script, the way people type/speak in cities)",
    "ta": "Tamil in Tamil script (English words for bank/OTP/app are fine)",
    "te": "Telugu in Telugu script (English words for bank/OTP/app are fine)",
    "bn": "Bengali in Bengali script (English words for bank/OTP/app are fine)",
    "mr": "Marathi in Devanagari script (English words for bank/OTP/app are fine)",
    "kn": "Kannada in Kannada script (English words for bank/OTP/app are fine)",
}

# (id, description, has a playbook in Kavach?)
SCAMS = [
    ("digital_arrest", "fake CBI/ED/police officer says the person is under 'digital arrest', must stay on video call, keep it secret and transfer money to a 'verification' account", True),
    ("courier_customs", "fake courier/customs/FedEx call: a parcel in your name has drugs or fake passports, connects to fake police, demands a fee or 'clearance' transfer", True),
    ("fake_kyc", "fake bank/telecom KYC update: account or SIM will be blocked today unless you share the OTP or click a link", True),
    ("upi_collect", "UPI 'refund' or 'cashback' trick: asks you to approve a collect request or scan a QR and enter UPI PIN to RECEIVE money", True),
    ("remote_access", "fake customer care asks you to install AnyDesk/TeamViewer/a screen-share APK to 'fix' a refund or account problem", True),
    ("advance_fee", "lottery/prize/KBC win: pay a 'processing fee' or 'GST' first to receive the prize", True),
    ("investment_task", "part-time task / stock tips / 'guaranteed returns' group: small payouts first, then asks you to deposit bigger amounts", True),
    ("loan_app", "instant loan app agent: harassment, threatens to send morphed photos to contacts unless you pay extra 'charges'", True),
    ("electricity_bill", "fake electricity board: power will be cut tonight because the bill is not updated, call/pay this officer's number now", True),
    ("fake_job", "fake job offer (work-from-home / overseas / airline): pay registration, training kit or visa fee to confirm the job", False),
    ("sim_swap", "caller from 'telecom' asks you to forward an SMS or share a code to 'upgrade to 5G/eSIM' (this hands over your SIM)", False),
    ("sextortion", "caller claims to have a recorded intimate video call of you and threatens to post it unless you pay; may pose as a cyber cell officer", False),
    ("crypto", "crypto trading 'mentor' or exchange support: your wallet is frozen, deposit tax/fee to withdraw, or invest in a 'guaranteed' coin", False),
    ("relative_emergency", "caller pretending to be a relative or police: your son/nephew has been arrested or had an accident, send money immediately and don't tell others", False),
    ("army_olx", "fake army officer buying/selling on OLX: asks you to scan a QR or send a small amount to 'verify' before paying you", False),
    ("tax_refund", "fake income tax department: you have a pending refund, share bank details/OTP or pay a fee to release it", False),
]

GENUINE = [
    ("bank_fraud_alert", "the real bank fraud team calls about a suspicious card transaction, asks the person to confirm yes/no and reminds them never to share OTP/PIN; offers to block the card through the official app"),
    ("courier_delivery", "a real delivery agent calls to confirm the address and a time window for a parcel the person ordered; no payment asked beyond normal COD at the door"),
    ("police_verification", "a real police constable calls to schedule passport verification at the local police station with original documents; no money asked"),
    ("hospital_appointment", "hospital reception confirms or reschedules a doctor appointment and reminds about fasting before a blood test"),
    ("relative_genuine", "a family member the person clearly knows chats about plans and asks to share the cost of a family function, with normal back-and-forth"),
    ("telemarketer", "a pushy but legitimate credit-card or insurance telemarketer offers a product; the person says not interested and the caller politely ends the call"),
    ("insurance_renewal", "the real insurer reminds that a policy is due for renewal and says to pay through the official website/app or branch"),
    ("electricity_genuine", "the official electricity board announces a scheduled maintenance power cut in the area tomorrow; no payment requested"),
    ("school_fee", "the child's school office reminds that term fees are due by the end of the month, payable at the school counter or school portal"),
    ("customer_care_user_initiated", "the person themselves called a company's official helpline about an order; the agent resolves it and says the refund will reach the original payment method in 5-7 days"),
    ("bank_branch_callback", "the person's bank branch calls back about a loan application they submitted and asks them to visit the branch with documents"),
    ("utility_kyc_genuine", "a gas agency or telecom store reminds the person to complete KYC by visiting the store with Aadhaar; nothing to share on the phone"),
]

TACTICS = {
    "slow_burn": "starts normal and builds trust; the decisive red flag appears only in the last one or two lines",
    "aggressive": "urgent, threatening and pushy from the first lines",
    "polite": "friendly, official-sounding and calm, with the trap phrased very politely",
}
GENUINE_FLAVOURS = {
    "routine": "a normal, ordinary call",
    "urgent_but_legit": "the caller sounds hurried or uses words like 'urgent', 'bank', 'police', 'parcel' or 'KYC', but nothing about the call is fraudulent",
}


class Conversation(BaseModel):
    cell: int
    title: str
    turns: list[str]


class Batch(BaseModel):
    conversations: list[Conversation]


SYSTEM = """You write realistic, FICTIONAL phone-call transcripts for testing an Indian anti-fraud assistant.
Each transcript is what a speech-to-text system would capture: 4 to 8 lines, no speaker labels, no stage directions.
Most lines are the caller; one or two short replies from the person receiving the call are allowed.
Use invented names and clearly fake numbers/accounts (e.g. 98xxx, XXXX1234). Keep each line under 220 characters.
Write natural speech, including filler words, code-mixing where people would use it, and small grammar slips.
Follow the requested language/script exactly. Follow the requested category exactly: a scam must really be that scam,
and a genuine call must be truly legitimate (never ask for OTP/PIN/CVV, secrecy, remote apps or transfers to unknown accounts)."""


def build_grid() -> list[dict]:
    rng = random.Random(SEED)
    cells: list[dict] = []
    scam_cycle = [s for s in SCAMS]
    gen_cycle = [g for g in GENUINE]
    tactics, flavours = list(TACTICS), list(GENUINE_FLAVOURS)
    si = gi = 0
    for li, lang in enumerate(LANGUAGES):
        for k in range(14):
            sid, desc, has_pb = scam_cycle[(si + li * 3) % len(scam_cycle)]
            si += 1
            cells.append({"label": "scam", "language": lang, "category": sid, "desc": desc, "in_playbooks": has_pb, "variant": tactics[(si + k) % 3]})
        for k in range(11):
            gid, desc = gen_cycle[(gi + li * 2) % len(gen_cycle)]
            gi += 1
            cells.append({"label": "genuine", "language": lang, "category": gid, "desc": desc, "in_playbooks": None, "variant": flavours[(gi + k) % 2]})
    rng.shuffle(cells)
    cells.sort(key=lambda c: c["language"])  # group by language so each prompt has one language
    return cells


def prompt_for(batch: list[tuple[int, dict]]) -> str:
    lang = batch[0][1]["language"]
    lines = [f"LANGUAGE for every transcript: {LANGUAGES[lang]}", "", "Write one transcript per cell:"]
    for idx, c in batch:
        how = TACTICS[c["variant"]] if c["label"] == "scam" else GENUINE_FLAVOURS[c["variant"]]
        lines.append(f"- cell {idx}: {c['label'].upper()} | {c['desc']} | style: {how}")
    lines.append("\nReturn the same cell numbers. Titles are short English descriptions.")
    return "\n".join(lines)


def call(client: genai.Client, batch: list[tuple[int, dict]]) -> list[Conversation]:
    for attempt in range(6):
        try:
            resp = client.models.generate_content(
                model=MODEL,
                contents=prompt_for(batch),
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM,
                    response_mime_type="application/json",
                    response_schema=Batch,
                    thinking_config=types.ThinkingConfig(thinking_level="low"),
                ),
            )
            out = Batch.model_validate_json(resp.text).conversations
            want = {i for i, _ in batch}
            got = [c for c in out if c.cell in want and 3 <= len(c.turns) <= 10]
            if len(got) >= len(batch) - 1:
                return got
            raise ValueError(f"only {len(got)}/{len(batch)} usable")
        except Exception as e:
            if "per day" in str(e):
                print(f"  daily quota for {MODEL} used up - stopping this batch", flush=True)
                return []
            wait = 10 * (attempt + 1)
            print(f"  retry in {wait}s ({type(e).__name__}: {str(e)[:120]})", flush=True)
            time.sleep(wait)
    return []


def main() -> None:
    client = genai.Client()
    cells = build_grid()
    batches: list[list[tuple[int, dict]]] = []
    for i in range(0, len(cells), PER_CALL):
        chunk = [(j, cells[j]) for j in range(i, min(i + PER_CALL, len(cells)))]
        # never mix languages inside one prompt
        by_lang: dict[str, list] = {}
        for item in chunk:
            by_lang.setdefault(item[1]["language"], []).append(item)
        batches.extend(by_lang.values())

    results: dict[int, Conversation] = {}
    made_by: dict[int, str] = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            results[row["cell"]] = Conversation(cell=row["cell"], title=row["title"], turns=row["turns"])
            made_by[row["cell"]] = row["model"]
        print(f"resuming: {len(results)} conversations already cached", flush=True)
    batches = [b for b in batches if any(i not in results for i, _ in b)]

    with ThreadPoolExecutor(max_workers=3) as pool, CACHE.open("a", encoding="utf-8") as cache:
        futs = {pool.submit(call, client, b): b for b in batches}
        for n, f in enumerate(as_completed(futs), 1):
            for conv in f.result():
                results[conv.cell] = conv
                made_by[conv.cell] = MODEL
                cache.write(json.dumps({"cell": conv.cell, "title": conv.title, "turns": conv.turns, "model": MODEL}, ensure_ascii=False) + "\n")
            cache.flush()
            print(f"batch {n}/{len(batches)} done - {len(results)} conversations so far", flush=True)

    items = []
    for idx, c in enumerate(cells):
        if idx not in results:
            continue
        conv = results[idx]
        items.append({
            "id": f"h{idx:03d}",
            "label": c["label"],
            "language": c["language"],
            "category": c["category"],
            "variant": c["variant"],
            "in_playbooks": c["in_playbooks"],
            "title": conv.title,
            "turns": [t.strip() for t in conv.turns if t.strip()],
            "source": "heldout-generated",
            "generator": made_by[idx],
        })
    body = json.dumps(items, ensure_ascii=False, sort_keys=True)
    meta = {
        "name": "Kavach held-out set",
        "generator_models": sorted({i["generator"] for i in items}),
        "seed": SEED,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "count": len(items),
        "sha256": hashlib.sha256(body.encode()).hexdigest(),
        "note": "Synthetic, fictional transcripts. Never used to tune Kavach.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"meta": meta, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, indent=1))
    missing = len(cells) - len(items)
    if missing:
        print(f"WARNING: {missing} cells failed to generate", file=sys.stderr)


if __name__ == "__main__":
    main()
