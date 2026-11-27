<div align="center">

# Kavach AI (कवच)

**A live guardian that stops scam phone calls while they are still happening.**

Gemini Sprint · Finance track · built with Gemini · runs on Google Cloud Run

[**Open the live app**](https://kavach-ai-3ea7mvx7oq-el.a.run.app) ·
[**Watch the 2½-min demo**](https://github.com/TUSHARARORATA/kavach-ai/releases/download/v1.0/kavach-ai-demo.mp4) ·
[**Pitch deck**](docs/Kavach-AI-Pitch.pptx) ·
[**Evaluation report**](backend/eval/REPORT.md)

<a href="https://github.com/TUSHARARORATA/kavach-ai/releases/download/v1.0/kavach-ai-demo.mp4">
  <img src="docs/img/video-poster.jpg" alt="Demo video: Kavach interrupts a Hindi 'digital arrest' scam call and rings the family's phone" width="820">
</a>

<sub>▶ Click the picture to play the demo video (also in <a href="docs/demo/kavach-ai-demo.mp4"><code>docs/demo/kavach-ai-demo.mp4</code></a>). Everything in it is the deployed app, not a mock-up.</sub>

</div>

---

## Contents

1. [The problem](#1-the-problem)
2. [What Kavach does](#2-what-kavach-does)
3. [Try it in 60 seconds](#3-try-it-in-60-seconds)
4. [How it works](#4-how-it-works)
5. [How Gemini is used](#5-how-gemini-is-used)
6. [Does it work beyond the demo? (evaluation)](#6-does-it-work-beyond-the-demo-evaluation)
7. [Privacy and human control](#7-privacy-and-human-control)
8. [Run it yourself](#8-run-it-yourself)
9. [Project layout](#9-project-layout)
10. [Honest limits and next steps](#10-honest-limits-and-next-steps)

---

## 1. The problem

| | |
|---|---|
| **24 lakh** | financial-fraud complaints in India in 2025 |
| **₹22,495 crore** | reported lost in 2025, up from ₹551 crore in 2021 |
| **1,23,672** | "digital arrest" scams in 2024, ₹1,935.51 crore lost |

<sub>Sources: PIB, Ministry of Home Affairs, 11 Feb 2026 (PRID 2226441); Rajya Sabha Unstarred Question 1505, 12 Mar 2025.</sub>

Fake police, fake bank staff and fake couriers keep the victim on the line, scared and alone, until they pay.
Every existing warning (SMS alerts, news, the 1930 helpline) arrives **after** the call, when the money is already gone.

## 2. What Kavach does

Kavach sits in the call with you and steps in the moment a scam begins.

<img src="docs/img/live-shield.gif" alt="Live shield: one Hindi sentence in, risk jumps to 75, Kavach warns in Hindi and the guardian phone shows an alarm" width="820">

| | Feature | What you see |
|---|---|---|
| 🛡️ | **Live shield** | Every sentence of the call is scored. When risk turns red, Kavach speaks a calm warning **in the caller's language** ("No agency arrests anyone over a video call. Hang up and dial 1930.") |
| 📱 | **Family alarm** | A family member's phone, paired with a 6-letter code, rings a full-screen alarm with the red-flag quote and what to do |
| 🔍 | **Why it is a scam** | The exact red-flag quotes, the caller's claims, and the matching official I4C / RBI / NPCI advisory |
| 🖼️ | **Screenshot check** | Drop a fake warrant, UPI collect request, QR code or SMS; Gemini reads it and explains the trick |
| 📝 | **1930 complaint** | If money was lost, a ready-to-file complaint for the 1930 helpline / cybercrime.gov.in, in seconds |
| 📊 | **Run live eval** | A button that tests Kavach right now on 8 random held-out calls, so judges don't have to trust our numbers |

<table>
<tr>
<td width="50%"><img src="docs/img/screenshot-check.jpg" alt="Screenshot check: fake CBI arrest warrant flagged with red-flag quotes"><br><sub>Screenshot check: a fake CBI warrant, verdict in about 3 s</sub></td>
<td width="50%"><img src="docs/img/complaint.jpg" alt="Drafted 1930 complaint"><br><sub>1930 complaint, drafted and ready to file</sub></td>
</tr>
<tr>
<td><img src="docs/img/live-eval.jpg" alt="Live eval: 8 out of 8 correct"><br><sub>"Run live eval" on the deployed app: 8/8 correct in 4.7 s</sub></td>
<td align="center"><img src="docs/img/guardian-alarm.jpg" alt="Guardian phone alarm" height="300"> &nbsp; <img src="docs/img/mobile-install.jpg" alt="Install on iPhone" height="300"><br><sub>Guardian alarm · installing on iPhone</sub></td>
</tr>
</table>

## 3. Try it in 60 seconds

1. Open **https://kavach-ai-3ea7mvx7oq-el.a.run.app** on a laptop.
2. On your phone, open **Guardian View** (or scan the pairing QR) and tap **Start watching**.
3. On the laptop press **60s Scam Demo** (or **Play call demo** in *Live Shield*). A Hindi "digital arrest" call plays; watch the risk gauge, the spoken warning, and your phone's alarm.
4. Try **Screenshot Check → Fake CBI arrest warrant**, then **1930 Complaint → Generate complaint**.
5. Scroll to *Measured on data Kavach was never tuned on* and press **Run live eval**.

**Install it like an app** (it is a Progressive Web App):

| Device | How |
|---|---|
| Android (Chrome) | Tap **Install app** in the header, or ⋮ menu → *Install app* |
| iPhone / iPad (Safari, Chrome) | Tap **Install app** for the steps: Share → *Add to Home Screen* |
| Desktop (Chrome / Edge) | Tap **Install app**, or the install icon in the address bar |

Uninstalled it and want it back? Tap **Install app** again. If Chrome holds back its dialog (it does right after an uninstall), the button shows the menu steps instead.

## 4. How it works

```mermaid
flowchart LR
    subgraph Phone["User's browser (Next.js PWA)"]
        MIC["Mic → speech-to-text<br/>(text only, audio stays on device)"]
        UI["Risk gauge · transcript<br/>warning voice · complaint"]
    end
    subgraph Run["Google Cloud Run (FastAPI, asia-south1)"]
        RULES["1 · Instant keyword rules<br/>(ms, works offline)"]
        RAG["2 · Gemini embeddings<br/>RAG over scam playbooks"]
        FAST["3 · Gemini 3.5 Flash-Lite<br/>structured analysis"]
        GATE["3 · Gemini Decision 1<br/>calibrated P(scam)"]
        SECOND["4 · Gemini 4 Hydrogen<br/>second opinion if they disagree"]
        ACT["5 · Intervene + act<br/>Gemini TTS · guardian alert · claims"]
    end
    GUARD["Family phone<br/>(/guardian)"]
    MIC -- WebSocket --> RULES --> RAG --> FAST
    RULES -.parallel.-> GATE
    FAST --> SECOND
    GATE --> SECOND
    SECOND --> ACT
    ACT -- WebSocket --> UI
    ACT -- WebSocket --> GUARD
```

For every sentence the caller says:

1. **Instant rules** (English, Hindi, Hinglish) react in milliseconds, so the user is never waiting, and they keep protecting the user if the network or API quota drops.
2. **Retrieval:** Gemini embeddings find the matching official scam playbooks (I4C, RBI, NPCI), so warnings cite the truth instead of guessing.
3. **Two independent Gemini signals run in parallel:** Flash-Lite writes a structured analysis (risk, red-flag quotes, claims, steps) and Gemini Decision 1 returns a calibrated scam probability in about 0.4 s.
4. **Tie-breaker:** only when the two disagree, or the analyst is unsure, Gemini 4 Hydrogen gives a second opinion and a majority vote decides ([`backend/policy.py`](backend/policy.py)). A warning that both Gemini signals call a false alarm is held back.
5. **Intervene and act:** a spoken warning in the caller's language, an alarm on the family phone, and a ready complaint.

## 5. How Gemini is used

| Gemini capability | Model | Where in the code | What it does |
|---|---|---|---|
| Structured output (JSON schema) | `gemini-3.5-flash-lite` (falls back to 3.1 Flash-Lite, 3.5 Flash) | `gemini_service.analyze()` | Risk score, red-flag quotes, caller claims, next steps, per sentence |
| Decisions API | `gemini-decision-1` | `gemini_service.decide()` | Calibrated scam probability, a second independent signal |
| Second opinion (thinking) | `gemini-4-hydrogen` (falls back to 3.5 Flash, 3.1 Flash-Lite) | `gemini_service.second_opinion()` | Breaks ties when the two signals disagree |
| Embeddings (RAG) | `gemini-embedding-001` | `gemini_service.retrieve_playbooks()` | Matches the call to official scam playbooks |
| Vision | Flash-Lite chain | `gemini_service.analyze_image()` | Reads screenshots, QR codes, UPI collect requests |
| Text-to-speech | Gemini TTS (browser voice as fallback) | `/api/tts` | Speaks the warning in the caller's language |
| Google Search grounding | Flash-Lite chain | `gemini_service.verify_claim()` | Fact-checks caller claims. **Needs a paid key**: the free tier refuses Search grounding, and the app degrades gracefully |
| Structured drafting | Flash-Lite chain | `gemini_service.draft_complaint()` | The 1930 / cybercrime.gov.in complaint |

Every model call has a fallback chain, a timeout, and per-day quota tracking, so one exhausted model never silences the shield.

## 6. Does it work beyond the demo? (evaluation)

Judges asked for proof on varied data, not a handful of hand-picked calls. So Kavach is scored on **five datasets**, four of which it was **never tuned on**:

| Dataset | Size | What it tests |
|---|---|---|
| **Held-out calls** | 200 (112 scam / 88 genuine) | 8 languages (Hindi, Hinglish, English, Bengali, Marathi, Tamil, Telugu, Kannada), 16 scam types (**7 with no playbook at all**), genuine calls designed to sound scary. Frozen by sha256 before scoring |
| **Public dataset** | 100 (50 / 50) | [BothBosu/scam-dialogue](https://huggingface.co/datasets/BothBosu/scam-dialogue) on Hugging Face, written by other people |
| **Speech-noise copies** | 80 | Held-out calls with simulated speech-to-text errors |
| **Screenshots** | 33 (19 / 14) | UPI collect, QR, SMS, fake warrants + genuine look-alikes |
| Dev scripts | 24 | The set we tuned on, shown only for honesty |

### Results (Kavach as shipped; 95% confidence intervals in brackets)

| Dataset | Scams caught | False alarms |
|---|---|---|
| Held-out calls (200) | **100%** (97–100) | **3%** (1–10) |
| Public dataset (100) | **100%** (93–100) | **0%** (0–7) |
| Speech-noise copies (80) | **100%** (91–100) | 5% (1–16); same verdict as the clean copy on 100% of pairs |
| Screenshots (33) | **100%** (83–100) | 7% (1 of 14) |

**Why the layers matter** (scams caught, by component):

| Component | Held-out | Public dataset |
|---|---|---|
| Keyword rules only | 15% | 10% |
| Gemini 3.5 Flash-Lite only | 100% | 88% |
| Gemini Decision 1 only | 100% | 100% |
| Gemini combined | 100% | 98% |
| **Kavach (rules + Gemini)** | **100%** | **100%** |

- On the public dataset the second opinion was asked 6 times, answered 5, **fixed 5 verdicts and broke 0**.
- **Every held-out false alarm came from the instant keyword rules, not Gemini** (Gemini alone: 0%). We did not retune the rules on held-out data; letting Gemini clear rule-only alarms is the next fix.
- Speed: first warning a median **2.09 s** after the sentence that gave the scam away (p95 4.52 s, live-engine streaming test).

Per-language, per-scam-type and playbook-vs-unseen breakdowns, every miss and every false alarm are in [**`backend/eval/REPORT.md`**](backend/eval/REPORT.md). Every per-call verdict is saved in [`backend/eval/runs/`](backend/eval/runs/).

**Check it yourself:** press **Run live eval** in the app, or

```bash
curl -X POST "https://kavach-ai-3ea7mvx7oq-el.a.run.app/api/eval/live?n=8"
```

## 7. Privacy and human control

- **Audio never leaves the device.** Only the recognised text is sent, and it lives in memory for the length of the call. Nothing is written to disk.
- Screenshots are processed in memory and never stored.
- No login, no contacts, no call-log access.
- **The human decides.** Kavach advises; the user chooses to hang up. The family alarm is opt-in by a pairing code. The complaint is a draft the user reviews and files.

## 8. Run it yourself

**Needs:** Python 3.12, Node 20+, a Gemini API key from [AI Studio](https://aistudio.google.com/apikey).

```bash
cp .env.example .env                      # paste GEMINI_API_KEY (never commit .env)
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
python -m pytest -q                       # 32 tests, no API key needed (Gemini is faked)

cd backend && uvicorn main:app --reload --port 8080     # terminal 1: API
cd frontend && npm install && npm run dev               # terminal 2: http://localhost:3000
```

`http://localhost:8080/api/selftest` proves the Gemini connection and shows its latency.

**Full-stack check (one server, like production):**

```bash
cd frontend && npm run build && cd .. && cp -R frontend/out/. backend/static/
cd backend && uvicorn main:app --port 8080              # http://localhost:8080
python tools/e2e_smoke.py http://localhost:8080         # two real browsers: user + guardian phone
```

**Re-run the evaluation:**

```bash
python backend/eval/run_eval.py --set all     # every dataset; cached and resumable
python backend/eval/run_eval.py --report      # rebuild REPORT.md from runs/*.jsonl
```

**Deploy to Cloud Run:**

```bash
gcloud auth login && gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
./scripts/deploy.sh                           # builds the Dockerfile, deploys to asia-south1 (Mumbai)
```

The key is passed through a temporary env file, so it never appears in shell history.

**Rebuild the demo video and deck** (optional):

```bash
python3.12 -m venv demo/.venv && demo/.venv/bin/pip install -r demo/requirements.txt
demo/.venv/bin/python -m playwright install chromium
demo/.venv/bin/python demo/capture.py         # records the live app (laptop + phone)
demo/.venv/bin/python demo/tts.py             # voice-over (Kokoro, runs locally)
demo/.venv/bin/python demo/build.py           # -> docs/demo/kavach-ai-demo.mp4
demo/.venv/bin/python docs/make_deck.py       # -> docs/Kavach-AI-Pitch.pptx (numbers from results.json)
```

## 9. Project layout

```
backend/                FastAPI app served by Cloud Run
  main.py               HTTP + WebSocket routes, live-eval endpoint, rate limits
  engine.py             per-call pipeline: rules → RAG → Gemini (+ gate, second opinion) → act
  policy.py             when to ask for a second opinion, majority vote, hold rule
  gemini_service.py     every Gemini call, with model fallback chains and timeouts
  heuristics.py         instant offline keyword rules
  hub.py                guardian pairing and alerts
  playbooks.json        official I4C / RBI / NPCI scam playbooks
  eval/                 datasets, run_eval.py, REPORT.md, results.json, per-call runs
  tests/                32 unit tests (Gemini faked)
frontend/               Next.js static-export PWA (Tailwind)
demo/                   video pipeline: capture.py, tts.py, build.py, script.json
docs/                   pitch deck, demo video, screenshots
scripts/deploy.sh       one-command Cloud Run deploy
tools/e2e_smoke.py      end-to-end browser test (user + guardian)
```

## 10. Honest limits and next steps

**Limits today**

- The held-out calls are synthetic (written by Gemini models), not recorded from real victims. Because that is the same model family as the analyst, we added the public dataset written by other people as the stronger independence check.
- The public dataset is English-only; Indian-language coverage comes from the held-out set.
- On the free API tier, Gemini 4 Hydrogen allows 20 calls a day (the tie-breaker then falls back to a smaller model, recorded per call), and Google Search grounding is refused.
- A web app cannot read native phone calls; it listens through the speakerphone. Speech-to-text is the browser's engine.
- Guardian pairing lives in memory, so the service runs as a single instance (`--max-instances 1`). Production would use Firestore and push notifications.
- Kavach is not a replacement for the 1930 helpline or your bank.

**Next**

- Android dialer integration for true in-call protection.
- Bank / UPI partner hook: pause a transfer while a call is flagged.
- Let Gemini clear rule-only false alarms.
- Real-call evaluation with consenting volunteers.
