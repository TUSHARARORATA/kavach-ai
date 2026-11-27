import policy
from tests.fakes import FakeGemini, caution, danger, safe
from tests.test_engine import kinds, make

NEUTRAL_LINE = "Sir, I am calling about your account, please confirm a few details with me."


async def run(gemini):
    engine, events, guardian = await make(gemini)
    await engine.feed(NEUTRAL_LINE)
    await engine.drain()
    return events, guardian


async def test_unsure_fast_model_is_escalated_by_second_opinion():
    gemini = FakeGemini(caution(55), p_scam=0.9, second=danger(88))
    events, guardian = await run(gemini)
    assert gemini.second_calls == 1
    upgraded = [e for e in events if e["type"] == "analysis" and e["stage"] == "second_opinion"]
    assert upgraded and upgraded[0]["analysis"]["risk_level"] == "danger"
    assert "intervene" in kinds(events)
    assert any(m["type"] == "alert" for m in guardian.sent)


async def test_false_alarm_is_held_when_gate_and_second_opinion_say_genuine():
    gemini = FakeGemini(danger(80), p_scam=0.05, second=safe())
    events, guardian = await run(gemini)
    fast = [e for e in events if e["type"] == "analysis"][0]
    assert fast["held"] is True and fast["analysis"]["risk_level"] == "caution"
    assert [e for e in events if e["type"] == "second_opinion"][0]["final_level"] == "caution"
    assert "intervene" not in kinds(events)
    assert not guardian.sent or all(m["type"] != "alert" for m in guardian.sent)


async def test_held_warning_is_released_if_second_opinion_is_unavailable():
    gemini = FakeGemini(danger(80), p_scam=0.05, second_fails=True)
    events, _ = await run(gemini)
    assert "intervene" in kinds(events)


async def test_confident_gate_disagreement_triggers_second_opinion():
    gemini = FakeGemini(safe(), p_scam=0.95, second=danger(90))
    events, _ = await run(gemini)
    assert gemini.second_calls == 1 and "intervene" in kinds(events)


async def test_agreement_does_not_spend_a_second_opinion():
    gemini = FakeGemini(safe(), p_scam=0.3, second=danger(90))
    events, _ = await run(gemini)
    assert gemini.second_calls == 0 and "intervene" not in kinds(events)


def test_policy_majority_vote():
    assert policy.final_level(caution(50), 0.9, danger()) == "danger"
    assert policy.final_level(danger(), 0.05, safe()) == "caution"
    assert policy.final_level(safe(), 0.95, safe()) == "safe"
    assert policy.final_level(danger(), None, None) == "danger"
    assert policy.needs_second_opinion(caution(40), None)
    assert not policy.needs_second_opinion(danger(), 0.97)
