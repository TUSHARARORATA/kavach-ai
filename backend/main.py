"""Kavach AI backend (FastAPI).

Run locally:   uvicorn main:app --reload --port 8080
On Cloud Run:  the Dockerfile starts it and Cloud Run provides $PORT.
"""
import asyncio
import json
import logging
import random
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import config
import heuristics
from engine import SessionEngine, _public_playbook
from gemini_service import PLAYBOOKS, GeminiService
from hub import GuardianHub, new_code
from schemas import ComplaintRequest, TextCheckRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("kavach")

MAX_IMAGE_BYTES = 6 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/heic", "image/heif"}

gemini = GeminiService()
hub = GuardianHub()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if gemini.configured:
        await gemini.discover_model()
    else:
        log.warning("GEMINI_API_KEY not set - app will run in offline-rules mode")
    yield


app = FastAPI(title="Kavach AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------------------- rate limiting
_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request, limit: int = 40, window: int = 60) -> None:
    """Very small per-IP limiter so a public URL cannot burn through the API key."""
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
    now = time.monotonic()
    q = _hits[ip]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests - please slow down")
    q.append(now)


def need_gemini() -> None:
    if not gemini.configured:
        raise HTTPException(status_code=503, detail="Gemini is not configured on the server (GEMINI_API_KEY missing)")


# ----------------------------------------------------------------------- basics
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "gemini_configured": gemini.configured,
        "model": gemini.model,
        "tts_model": gemini.tts_model,
        "embed_model": config.EMBED_MODEL,
        "mode": "gemini" if gemini.configured else "offline-rules",
    }


@app.get("/api/selftest")
async def selftest(request: Request):
    """Proves the Gemini connection works and shows latency. Open this after deploying."""
    rate_limit(request, limit=10)
    need_gemini()
    try:
        return {"ok": True, "model": gemini.model, **await gemini.ping()}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Gemini call failed: {type(e).__name__}: {e}")


@app.get("/api/playbooks")
def playbooks():
    return [_public_playbook(p) | {"how_it_works": p["how_it_works"], "red_flags": p["red_flags"]} for p in PLAYBOOKS]


@app.get("/api/eval-results")
def eval_results():
    path = Path(__file__).parent / "eval" / "results.json"
    if not path.exists():
        return {"available": False}
    return {"available": True, **json.loads(path.read_text())}


_live_eval_lock = asyncio.Lock()
HELDOUT_PATH = Path(__file__).parent / "eval" / "datasets" / "heldout.json"


@app.post("/api/eval/live")
async def live_eval(request: Request, n: int = 8):
    """Run Kavach right now on N random held-out calls it was never tuned on (half scam, half genuine)."""
    rate_limit(request, limit=3)
    need_gemini()
    if _live_eval_lock.locked():
        raise HTTPException(status_code=429, detail="A live evaluation is already running - try again in a few seconds")
    from eval.run_eval import flagged, run_call  # noqa: PLC0415 - eval code is only needed here

    items = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))["items"]
    n = max(2, min(n, 12))
    rng = random.Random()
    pool = {lbl: [i for i in items if i["label"] == lbl] for lbl in ("scam", "genuine")}
    chosen = rng.sample(pool["scam"], n // 2) + rng.sample(pool["genuine"], n - n // 2)
    rng.shuffle(chosen)
    started = time.perf_counter()
    sem = asyncio.Semaphore(4)

    async def one(item: dict) -> dict:
        async with sem:
            try:
                row = await run_call(gemini, item)
            except Exception as e:
                row = {k: item.get(k) for k in ("id", "label", "language", "category", "title")} | {"error": str(e)[:120]}
            flag = None if row.get("error") else flagged(row, "kavach")
            return {
                **{k: row.get(k) for k in ("id", "label", "language", "category", "in_playbooks", "title", "fast_level", "p_scam", "second_model", "final_level", "rules_level", "error")},
                "flagged": flag,
                "correct": None if flag is None else flag == (row["label"] == "scam"),
                "first_line": (item["turns"] or [""])[0][:160],
            }

    async with _live_eval_lock:
        results = await asyncio.gather(*[one(i) for i in chosen])
    scored = [r for r in results if r["correct"] is not None]
    return {
        "n": len(results),
        "scored": len(scored),
        "correct": sum(r["correct"] for r in scored),
        "elapsed_s": round(time.perf_counter() - started, 1),
        "items": results,
    }


@app.post("/api/guardian/new")
def guardian_new(request: Request):
    rate_limit(request, limit=20)
    return {"code": new_code()}


# ---------------------------------------------------------------- one-shot checks
@app.post("/api/analyze-text")
async def analyze_text(req: TextCheckRequest, request: Request):
    """Check a pasted SMS / WhatsApp / email text."""
    rate_limit(request)
    h = heuristics.scan(req.text)
    if not gemini.configured:
        from engine import fallback_analysis

        return {"source": "offline-rules", "analysis": fallback_analysis(h, req.language).model_dump()}
    try:
        analysis = await gemini.analyze_text(req.text, req.language)
    except Exception as e:
        log.exception("analyze-text failed")
        raise HTTPException(status_code=502, detail=f"Gemini call failed: {type(e).__name__}")
    return {"source": "gemini", "analysis": analysis.model_dump()}


@app.post("/api/analyze-image")
async def analyze_image(request: Request, file: UploadFile = File(...), language: str = Form("auto")):
    """Check a screenshot / photo (UPI collect request, QR code, SMS, WhatsApp...) with Gemini vision."""
    rate_limit(request, limit=20)
    need_gemini()
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Please upload a PNG, JPG or WEBP image")
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large (max 6 MB)")
    try:
        verdict = await gemini.analyze_image(data, mime, language)
    except Exception as e:
        log.exception("analyze-image failed")
        raise HTTPException(status_code=502, detail=f"Gemini call failed: {type(e).__name__}")
    return verdict.model_dump()


@app.post("/api/complaint")
async def complaint(req: ComplaintRequest, request: Request):
    """Draft a complaint ready for cybercrime.gov.in / 1930."""
    rate_limit(request, limit=15)
    need_gemini()
    if not req.transcript:
        raise HTTPException(status_code=400, detail="No conversation to report yet")
    try:
        c = await gemini.draft_complaint(
            req.transcript[-60:], req.scam_type, req.red_flags, req.victim_name, req.victim_phone, req.money_lost
        )
    except Exception as e:
        log.exception("complaint failed")
        raise HTTPException(status_code=502, detail=f"Gemini call failed: {type(e).__name__}")
    return c.model_dump()


class TTSRequest(BaseModel):
    text: str = Field(max_length=500)


@app.post("/api/tts")
async def tts(req: TTSRequest, request: Request):
    """Gemini text-to-speech. The browser falls back to its own voice if this fails."""
    rate_limit(request, limit=30)
    need_gemini()
    if not gemini.tts_model:
        raise HTTPException(status_code=503, detail="Gemini speech not available for this key; browser voice is used")
    try:
        wav = await gemini.synthesize_speech(req.text)
    except Exception as e:
        log.warning("tts failed: %s", e)
        raise HTTPException(status_code=502, detail="Gemini speech is unavailable")
    return Response(content=wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------- websockets
@app.websocket("/ws/session")
async def ws_session(ws: WebSocket):
    """The protected user's live channel: transcript in, risk events out. Audio is never sent or stored."""
    await ws.accept()
    engine: SessionEngine | None = None
    code: str | None = None
    try:
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type")
            if kind == "start":
                if engine:
                    engine.close()  # a new call replaces the old one: stop its background work
                if code:
                    hub.remove_watcher(code, ws)
                code = (msg.get("guardian_code") or "").upper()[:8] or None
                engine = SessionEngine(
                    gemini, hub, ws.send_json,
                    language=str(msg.get("language", "auto"))[:10],
                    guardian_code=code,
                    user_name=str(msg.get("user_name", ""))[:40],
                )
                await ws.send_json({"type": "ready", "mode": "gemini" if gemini.configured else "offline-rules", "model": gemini.model})
                if code:
                    await hub.add_watcher(code, ws)
            elif engine is None:
                await ws.send_json({"type": "error", "message": "send a 'start' message first"})
            elif kind == "transcript":
                if len(engine.utterances) < 300:
                    await engine.feed(str(msg.get("text", "")), bool(msg.get("final", True)))
            elif kind == "set_guardian":
                if code:
                    hub.remove_watcher(code, ws)
                code = (msg.get("guardian_code") or "").upper()[:8] or None
                engine.guardian_code = code
                if code:
                    await hub.add_watcher(code, ws)
            elif kind == "alert_guardian":
                await engine.alert_guardian(auto=False)
            elif kind == "reset":
                await engine.reset()
                await ws.send_json({"type": "reset_done"})
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("session socket error")
    finally:
        if engine:
            engine.close()
        if code:
            hub.remove_watcher(code, ws)


@app.websocket("/ws/guardian/{code}")
async def ws_guardian(ws: WebSocket, code: str):
    """The family member's phone: waits for alerts."""
    await ws.accept()
    code = code.upper()[:8]
    await hub.add_guardian(code, ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive pings from the phone
    except WebSocketDisconnect:
        pass
    finally:
        await hub.remove_guardian(code, ws)


# ----------------------------------------------------------- built frontend (prod)
_static = Path(__file__).resolve().parent / "static"
if _static.exists():
    app.mount("/", StaticFiles(directory=_static, html=True), name="static")
