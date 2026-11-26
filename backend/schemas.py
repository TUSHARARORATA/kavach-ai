"""Data shapes shared by the whole backend.

These Pydantic models do double duty:
1. They validate data going in/out of our API.
2. They are handed to Gemini as `response_schema`, which forces Gemini to answer
   in exactly this JSON shape (Gemini "structured output"). That is what makes the
   agent reliable: we never have to parse free text.

NOTE: models used as Gemini response schemas intentionally have no default values,
because the Gemini schema format does not support them.
"""
from typing import Literal

from pydantic import BaseModel, Field

RiskLevel = Literal["safe", "caution", "danger"]


class RedFlag(BaseModel):
    quote: str = Field(description="Exact words from the transcript that are suspicious")
    why: str = Field(description="One short plain-words reason this is a scam signal")


class Analysis(BaseModel):
    """Gemini's verdict on a (partial) conversation."""

    risk_score: int = Field(description="0 (safe) to 100 (certain scam)")
    risk_level: RiskLevel
    scam_type: str = Field(description="e.g. 'Digital arrest', 'Fake KYC', 'UPI collect', or 'None'")
    summary: str = Field(description="One or two plain-words sentences for the user")
    red_flags: list[RedFlag]
    intervention: str = Field(
        description="What Kavach says aloud to the user. Empty string unless risk_level is danger"
    )
    claims_to_verify: list[str] = Field(
        description="Factual claims the caller made that can be checked with web search (max 2)"
    )
    next_steps: list[str] = Field(description="2-4 short, concrete actions the user should take now")


class ImageVerdict(BaseModel):
    """Gemini's verdict on a screenshot / photo / pasted message."""

    content_kind: str = Field(
        description="e.g. 'UPI collect request', 'QR code', 'SMS', 'WhatsApp chat', 'Email', 'Other'"
    )
    extracted_text: str = Field(description="Key text visible in the image, max 600 characters")
    risk_score: int
    risk_level: RiskLevel
    scam_type: str
    summary: str
    red_flags: list[RedFlag]
    next_steps: list[str]


class ClaimCheck(BaseModel):
    claim: str
    verdict: Literal["scam_pattern", "legitimate", "unclear"]
    explanation: str
    sources: list[dict]


class Complaint(BaseModel):
    """A complaint pre-filled for the National Cyber Crime Portal / 1930 helpline."""

    title: str = Field(description="One-line subject of the complaint")
    incident_category: str = Field(description="e.g. 'Digital arrest / impersonation of officials'")
    summary: str = Field(description="Factual 4-6 sentence narrative, first person, in English")
    timeline: list[str] = Field(description="Chronological bullet events from the call")
    suspect_identifiers: list[str] = Field(
        description="Phone numbers, UPI IDs, account numbers, names/designations claimed, app names mentioned"
    )
    money_status: str = Field(description="'No money lost', or the amount/mode if the user reported a loss")
    evidence_to_attach: list[str] = Field(description="Evidence the user should attach")
    immediate_actions: list[str] = Field(description="Ordered actions: call 1930, freeze account, etc.")


class ComplaintRequest(BaseModel):
    transcript: list[str]
    scam_type: str = "Unknown"
    red_flags: list[str] = []
    victim_name: str = ""
    victim_phone: str = ""
    money_lost: str = "No"  # free text e.g. "Yes - Rs 50,000 via UPI"
    language: str = "en"


class TextCheckRequest(BaseModel):
    text: str = Field(max_length=6000)
    language: str = "auto"
