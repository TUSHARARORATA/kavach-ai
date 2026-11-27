"""How Kavach turns three Gemini signals into one verdict.

1. Fast analyst  (gemini-3.5-flash-lite) - reads the call, explains red flags, writes the warning. ~1 s.
2. Decision gate (gemini-decision-1)     - a calibrated probability "this is a scam". ~0.4 s, runs in parallel.
3. Second opinion (gemini-4-hydrogen)    - re-reads the whole call, but ONLY when 1 is unsure or 1 and 2 disagree.

The rule was fixed before looking at the held-out results (see backend/eval/REPORT.md):
- No conflict -> trust the fast analyst.
- Conflict    -> majority vote of the three on "danger or not".
"""
from schemas import Analysis

CAUTION_MIN, DANGER_MIN = 30, 70
GATE_SCAM = 0.5  # decision gate threshold
GATE_STRONG = 0.15  # p <= 0.15 or p >= 0.85 counts as a confident decision


def gate_says_scam(p_scam: float) -> bool:
    return p_scam >= GATE_SCAM


def gate_is_strong(p_scam: float) -> bool:
    return p_scam <= GATE_STRONG or p_scam >= 1 - GATE_STRONG


def needs_second_opinion(fast: Analysis, p_scam: float | None) -> bool:
    if CAUTION_MIN <= fast.risk_score < DANGER_MIN:
        return True
    if p_scam is None:
        return False
    return (fast.risk_level == "danger") != gate_says_scam(p_scam) and gate_is_strong(p_scam)


def should_hold_warning(fast: Analysis, p_scam: float | None) -> bool:
    """Fast analyst says danger but the gate is confident it is genuine: wait for the tie-breaker before speaking."""
    return fast.risk_level == "danger" and p_scam is not None and p_scam <= GATE_STRONG


def final_level(fast: Analysis, p_scam: float | None, second: Analysis | None) -> str:
    if second is None:
        return fast.risk_level
    votes = [fast.risk_level == "danger", second.risk_level == "danger"]
    if p_scam is not None:
        votes.append(gate_says_scam(p_scam))
    if sum(votes) * 2 > len(votes):
        return "danger"
    return "caution" if "danger" in (fast.risk_level, second.risk_level) or fast.risk_level == "caution" else "safe"
