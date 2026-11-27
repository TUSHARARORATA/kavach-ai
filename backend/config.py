"""Settings: API key + which Gemini models to use."""
import os
import re
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

PLACEHOLDER = "your_api_key_here"

# Models tried IN ORDER for every live call. If one is slow or returns 503/504 (high demand),
# the next one is used automatically. Measured on this key: the -lite Flash models answer in ~2 s,
# while gemini-4-hydrogen took 80-120 s and some 3.x Flash models returned 503/504 during the test.
# Set GEMINI_MODEL=<model id> to put your own model first.
ANALYSIS_CHAIN = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
PER_CALL_TIMEOUT_S = 6.0
FALLBACK_MODEL = ANALYSIS_CHAIN[0]


def api_key() -> str | None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return None if not key or key == PLACEHOLDER else key


def chain_for(available: list[str]) -> list[str]:
    """Build the failover chain, keeping only models this API key can actually use."""
    explicit = os.getenv("GEMINI_MODEL", "").strip()
    wanted = ([explicit] if explicit and explicit != "auto" else []) + ANALYSIS_CHAIN
    names = [n.removeprefix("models/") for n in available]
    chain = [m for m in dict.fromkeys(wanted) if not names or m in names]
    return chain or [FALLBACK_MODEL]


TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
DECISION_MODEL = os.getenv("GEMINI_DECISION_MODEL", "gemini-decision-1")
# Tie-breaker when the fast analyst is unsure. Free tier allows hydrogen 20 calls/day, so it falls back down the list.
SECOND_OPINION_CHAIN = ["gemini-4-hydrogen", "gemini-3.5-flash", "gemini-3.1-flash-lite"]
SECOND_OPINION_TIMEOUT_S = 40.0
TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore")
