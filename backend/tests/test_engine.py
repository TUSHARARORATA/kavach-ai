import pytest

from engine import SessionEngine
from hub import GuardianHub
from tests.fakes import FakeGemini, FakeGuardianSocket, danger, safe

SCAM_LINE = "This is CBI. You are under digital arrest, stay on the video call and do not tell anyone."


async def make(gemini, code="ABC234"):
    events = []

    async def emit(e):
        events.append(e)

    hub = GuardianHub()
    guardian = FakeGuardianSocket()
    await hub.add_guardian(code, guardian)
    return SessionEngine(gemini, hub, emit, language="en", guardian_code=code, user_name="Asha"), events, guardian


def kinds(events):
    return [e["type"] for e in events]


async def test_scam_triggers_intervention_and_guardian_alert():
    engine, events, guardian = await make(FakeGemini(danger()))
    await engine.feed(SCAM_LINE)
    await engine.drain()
    assert "heuristic" in kinds(events)
    assert "intervene" in kinds(events)
    alert = [e for e in events if e["type"] == "guardian_alert"][0]
    assert alert["delivered"] == 1
    sent = [m for m in guardian.sent if m["type"] == "alert"][0]
    assert sent["user_name"] == "Asha" and sent["scam_type"] == "Digital arrest"


async def test_claims_are_fact_checked_with_search_grounding():
    engine, events, _ = await make(FakeGemini(danger()))
    await engine.feed(SCAM_LINE)
    await engine.drain()
    check = [e for e in events if e["type"] == "verification"][0]["check"]
    assert check["verdict"] == "scam_pattern" and check["sources"]


async def test_safe_call_never_intervenes_or_alerts():
    engine, events, guardian = await make(FakeGemini(safe()))
    await engine.feed("Hi, your order will arrive today between 4 and 6.")
    await engine.drain()
    assert "intervene" not in kinds(events) and "guardian_alert" not in kinds(events)
    assert guardian.sent == []


async def test_instant_warning_comes_first_then_gemini_confirms_once():
    engine, events, _ = await make(FakeGemini(danger(90)))
    await engine.feed(SCAM_LINE)
    await engine.drain()
    interventions = [e for e in events if e["type"] == "intervene"]
    assert [e["source"] for e in interventions] == ["instant", "gemini"]
    assert events.index(interventions[0]) < [i for i, e in enumerate(events) if e["type"] == "analysis"][0]
    assert kinds(events).count("guardian_alert") == 2  # instant alert + one detailed update from Gemini
    await engine.feed("Transfer the money now.")
    await engine.drain()
    assert kinds(events).count("intervene") == 2  # no repeat spam for the same danger
    assert kinds(events).count("guardian_alert") == 2  # no extra pushes for the same call


async def test_instant_warning_still_alerts_guardian_when_gemini_fails():
    engine, events, guardian = await make(FakeGemini(fail=True))
    await engine.feed(SCAM_LINE)
    await engine.drain()
    assert events[0]["type"] != "analysis"
    assert any(m["type"] == "alert" for m in guardian.sent)


async def test_gemini_failure_falls_back_to_offline_rules_but_still_protects():
    engine, events, guardian = await make(FakeGemini(fail=True))
    await engine.feed(SCAM_LINE)
    await engine.drain()
    assert any(e["type"] == "error" and e["degraded"] for e in events)
    analysis = [e for e in events if e["type"] == "analysis"][0]
    assert analysis["source"] == "offline-rules"
    assert "intervene" in kinds(events)  # still warns the user
    assert any(m["type"] == "alert" for m in guardian.sent)


async def test_no_guardian_code_reports_zero_delivered():
    gem = FakeGemini(danger())
    events = []

    async def emit(e):
        events.append(e)

    engine = SessionEngine(gem, GuardianHub(), emit, language="en", guardian_code=None)
    await engine.feed(SCAM_LINE)
    await engine.drain()
    assert [e for e in events if e["type"] == "guardian_alert"][0]["delivered"] == 0


async def test_reset_clears_state():
    engine, events, _ = await make(FakeGemini(danger()))
    await engine.feed(SCAM_LINE)
    await engine.drain()
    await engine.reset()
    assert engine.utterances == [] and engine.alerted is False
