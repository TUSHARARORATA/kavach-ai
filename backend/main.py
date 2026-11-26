"""Backend for the Gemini sprint app.

Run locally:  uvicorn main:app --reload --port 8080
On Cloud Run the PORT env var is set for us (see Dockerfile).
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from pydantic import BaseModel

# Load GEMINI_API_KEY from the .env file in the repo root (local development only).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

app = FastAPI(title="Gemini Sprint App")

# Allow the Next.js dev server (port 3000) to call this API while developing.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _key() -> str | None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    # The .env.example placeholder does not count as a real key.
    return None if not key or key == "your_api_key_here" else key


def get_client() -> genai.Client:
    key = _key()
    if not key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not set")
    return genai.Client(api_key=key)


class ChatRequest(BaseModel):
    prompt: str


@app.get("/api/health")
def health():
    return {"status": "ok", "model": MODEL, "key_configured": _key() is not None}


@app.post("/api/chat")
def chat(req: ChatRequest):
    """Simple one-shot call to Gemini. Replace with your agent logic tomorrow."""
    response = get_client().models.generate_content(model=MODEL, contents=req.prompt)
    return {"reply": response.text}


# --- Ideas to enable tomorrow -------------------------------------------------
# Google Search grounding (fewer hallucinations):
#   config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
# Structured output (JSON schema):
#   config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=MyPydanticModel)
# -------------------------------------------------------------------------------

# If the frontend was built (Docker/Cloud Run), serve it from the same service.
# Defined last so the /api routes above take priority.
_static = Path(__file__).resolve().parent / "static"
if _static.exists():
    app.mount("/", StaticFiles(directory=_static, html=True), name="static")
