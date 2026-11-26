# Kavach AI (कवच) - a live guardian against phone fraud

Gemini 4 Sprint · Finance track. Kavach listens during a scam call, warns the user in their own
language, alerts a family member's phone, fact-checks the caller's claims with Google Search and
drafts a 1930 / cybercrime.gov.in complaint.

**Live demo (Cloud Run, asia-south1):** https://kavach-ai-3ea7mvx7oq-el.a.run.app
(health: `/api/health`, Gemini connectivity proof: `/api/selftest`)

## Architecture (one Cloud Run service)

```
Browser (Next.js, static export)           Cloud Run: FastAPI
 mic -> SpeechRecognition (text only) --WS--> SessionEngine
 Gemini voice playback  <--------------------   1 instant keyword rules        (offline safety net)
 risk gauge / transcript / complaint            2 RAG: Gemini embeddings over scam playbooks
Guardian phone (/guardian) <--WS-- hub          3 Gemini structured analysis (JSON schema)
                                                4 Google Search grounding on caller claims
 Message / screenshot checker --HTTP-->         5 Gemini vision (screenshots, QR, UPI requests)
                                                6 Gemini text-to-speech intervention
                                                7 Gemini structured complaint drafter
```

Audio never leaves the device and nothing is stored: only recognised text is sent to the server and
it lives in memory for the length of the call.

## Run locally
```bash
cp .env.example .env                       # paste GEMINI_API_KEY (https://aistudio.google.com/apikey)
uv venv --python 3.12 .venv && source .venv/bin/activate
uv pip install -r backend/requirements.txt -r backend/requirements-dev.txt
python -m pytest -q                        # 25 tests, no API key needed
cd backend && uvicorn main:app --reload --port 8080      # terminal 1
cd frontend && npm install && npm run dev                # terminal 2 -> http://localhost:3000
```
Open `http://localhost:8080/api/selftest` to prove the Gemini connection and see its latency.

## Evaluate (the numbers for the pitch)
```bash
python backend/eval/run_eval.py            # real Gemini on 12 scam + 12 genuine scripted calls
python backend/eval/run_eval.py --offline  # keyword-rules baseline for comparison
```
Writes `backend/eval/results.json`, which the app shows as the "Measured results" card.

## Deploy to Cloud Run
```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
./scripts/deploy.sh                        # builds the Dockerfile and deploys to asia-south1 (Mumbai)
```

## Rebuild the frontend into the backend (local full-stack check)
```bash
cd frontend && npm run build && cd .. && cp -R frontend/out/. backend/static/
```

## Tests
- `python -m pytest -q` - detector, engine (fake Gemini), guardian hub, API/offline mode.
- `python tools/e2e_smoke.py` - two real browsers (user + guardian phone) through the demo call.

## Known limits (be upfront with judges)
- Speech-to-text uses the browser engine (Chrome/Edge/Safari), not Gemini Live native audio.
- Guardian alerts use WebSockets (page must be open on the guardian's phone). Production = Firebase Cloud Messaging.
- Guardian pairing is in memory, so the service runs with `--max-instances 1`. Production = Firestore.
- Evaluated on scripted/synthetic calls only. Not a replacement for 1930 or your bank.
