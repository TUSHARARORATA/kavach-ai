"""Quick check that your GEMINI_API_KEY works:  python backend/test_gemini.py"""
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
print(f"Model: {model}")
print(client.models.generate_content(model=model, contents="Say 'Gemini is working!' in one line.").text)
