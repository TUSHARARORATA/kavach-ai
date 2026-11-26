"""Settings: API key + which Gemini models to use."""
import os
import re
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

PLACEHOLDER = "your_api_key_here"

# If GEMINI_MODEL is not set we look at what the API key can access and take the first match,
# in this order (fast + smart models first). Override anytime with GEMINI_MODEL=<id>.
MODEL_PREFERENCE = [
    r"^gemini-4.*hydrogen",
    r"^gemini-4.*flash",
    r"^gemini-3.*flash(?!.*(image|tts|live|lite))",
    r"^gemini-2\.5-flash$",
    r"^gemini-2\.0-flash$",
]
FALLBACK_MODEL = "gemini-2.5-flash"


def api_key() -> str | None:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return None if not key or key == PLACEHOLDER else key


def pick_model(available: list[str]) -> str:
    """Choose the best model id from the list the API returned."""
    override = os.getenv("GEMINI_MODEL", "").strip()
    if override and override != "auto":
        return override
    names = [n.removeprefix("models/") for n in available]
    for pattern in MODEL_PREFERENCE:
        rx = re.compile(pattern, re.IGNORECASE)
        for n in names:
            if rx.search(n) and "preview-tts" not in n and "image" not in n:
                return n
    return FALLBACK_MODEL


TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore")
