"""A stand-in for GeminiService so tests run offline and instantly."""
from schemas import Analysis, ClaimCheck, RedFlag


class FakeGemini:
    model = "fake-model"
    configured = True

    def __init__(
        self,
        analysis: Analysis | None = None,
        fail: bool = False,
        p_scam: float | None = None,
        second: Analysis | None = None,
        second_fails: bool = False,
    ):
        self.analysis, self.fail = analysis, fail
        self.p_scam, self.second, self.second_fails = p_scam, second, second_fails
        self.analyze_calls = 0
        self.second_calls = 0

    async def decide(self, transcript):
        return self.p_scam

    async def second_opinion(self, transcript, language, playbooks):
        self.second_calls += 1
        if self.second_fails or self.second is None:
            raise RuntimeError("quota")
        return self.second.model_copy(deep=True), "gemini-4-hydrogen"

    async def retrieve_playbooks(self, text, hint_ids=None, k=3):
        from gemini_service import PLAYBOOK_BY_ID

        return [PLAYBOOK_BY_ID["digital_arrest"]]

    async def analyze(self, transcript, language, playbooks, previous_score=None):
        self.analyze_calls += 1
        if self.fail:
            raise TimeoutError("boom")
        return self.analysis

    async def verify_claim(self, claim, language):
        return ClaimCheck(claim=claim, verdict="scam_pattern", explanation="No agency arrests over video call.", sources=[{"title": "I4C", "uri": "https://i4c.mha.gov.in"}])


def danger(score=92):
    return Analysis(
        risk_score=score, risk_level="danger", scam_type="Digital arrest", summary="Caller is a fake officer.",
        red_flags=[RedFlag(quote="digital arrest", why="Does not exist")],
        intervention="Stop. No agency arrests anyone over a video call. Hang up and call 1930.",
        claims_to_verify=["CBI arrests people over video call"], next_steps=["Hang up", "Call 1930"],
    )


def safe():
    return Analysis(
        risk_score=5, risk_level="safe", scam_type="None", summary="Normal call.", red_flags=[],
        intervention="", claims_to_verify=[], next_steps=["No action needed"],
    )


def caution(score=50):
    return Analysis(
        risk_score=score, risk_level="caution", scam_type="Unclear", summary="Some warning signs.", red_flags=[],
        intervention="", claims_to_verify=[], next_steps=["Verify the caller"],
    )


class FakeGuardianSocket:
    def __init__(self):
        self.sent = []

    async def send_json(self, data):
        self.sent.append(data)
