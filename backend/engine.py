"""SessionEngine = the "brain" of one protected call.

It is deliberately independent of WebSockets: it receives transcript text via `feed()` and reports
everything through an `emit(event_dict)` callback. That lets the live server AND the evaluation
harness (run_eval.py) drive exactly the same logic.

Pipeline for every finished sentence:
  1. LISTEN  - instant keyword rules (heuristics.py)  -> event "heuristic"  (< 50 ms)
  2. REASON  - retrieve playbooks (RAG) + Gemini structured analysis -> event "analysis"
  3. INTERVENE - on danger, tell the user what to do -> event "intervene"
  4. ACT     - alert the guardian's phone, fact-check claims with Google Search grounding
"""
import asyncio
import logging
import time
from typing import Awaitable, Callable

import config
import heuristics
import policy
from gemini_service import PLAYBOOK_BY_ID, GeminiService
from hub import GuardianHub
from schemas import Analysis, RedFlag

log = logging.getLogger("kavach.engine")
Emit = Callable[[dict], Awaitable[None]]

GEMINI_TIMEOUT_S = 25  # covers a failover across the model chain
REINTERVENE_SCORE_JUMP = 15
REINTERVENE_COOLDOWN_S = 25


def _public_playbook(p: dict) -> dict:
    return {"id": p["id"], "name": p["name"], "name_hi": p.get("name_hi", ""), "truth": p["truth"], "sources": p["sources"]}


def fallback_analysis(h: heuristics.HeuristicResult, language: str) -> Analysis:
    """Offline-mode verdict built only from keyword rules (used when Gemini is unreachable)."""
    top = PLAYBOOK_BY_ID.get(h.playbook_ids[0]) if h.playbook_ids else None
    return Analysis(
        risk_score=h.score,
        risk_level=h.level,
        scam_type=top["name"] if top and h.score >= 30 else "None",
        summary=(
            "Offline mode (AI unreachable): keyword rules found scam signals in this call."
            if h.score >= 30
            else "Offline mode (AI unreachable): no strong scam signals found."
        ),
        red_flags=[RedFlag(quote=f["match"], why=f["label"]) for f in h.flags[:4]],
        intervention=heuristics.offline_intervention(language) if h.level == "danger" else "",
        claims_to_verify=[],
        next_steps=["Hang up now", "Do not send money or share any OTP/PIN", "Call 1930 to report"],
    )


class SessionEngine:
    def __init__(
        self,
        gemini: GeminiService,
        hub: GuardianHub,
        emit: Emit,
        language: str = "auto",
        guardian_code: str | None = None,
        user_name: str = "",
    ):
        self.gemini, self.hub, self.emit = gemini, hub, emit
        self.language = language
        self.guardian_code = guardian_code
        self.user_name = user_name
        self.utterances: list[str] = []
        self.interim = ""
        self.last_analysis: Analysis | None = None
        self.alerted = False
        self._last_heur: tuple[int, int] | None = None
        self._intervened_score: int | None = None
        self._intervened_at = 0.0
        self._intervened_source: str | None = None  # "instant" (keyword rules) or "gemini"
        self._gemini_spoke = False
        self._checked: set[str] = set()
        self._dirty = False
        self._loop_task: asyncio.Task | None = None
        self._bg: set[asyncio.Task] = set()
        self._second_pending = False
        self._second_turns: int | None = None

    # ------------------------------------------------------------------ input
    def full_text(self, with_interim: bool = True) -> str:
        parts = list(self.utterances)
        if with_interim and self.interim:
            parts.append(self.interim)
        return "\n".join(parts)

    async def feed(self, text: str, final: bool = True) -> None:
        text = (text or "").strip()[:2000]
        if not text:
            return
        if final:
            self.utterances.append(text)
            self.interim = ""
        else:
            self.interim = text
        h = heuristics.scan(self.full_text())
        sig = (h.score, len(h.flags))
        if sig != self._last_heur:  # only tell the UI when something changed
            self._last_heur = sig
            await self.emit({"type": "heuristic", "score": h.score, "level": h.level, "flags": h.flags})
        if final and h.level == "danger" and self._intervened_score is None:
            # INSTANT warning: the keyword rules are already confident, so speak now instead of waiting ~2-5 s
            # for Gemini. Gemini's analysis follows and replaces it with a specific, reasoned warning.
            self._intervened_score, self._intervened_at = h.score, time.monotonic()
            self._intervened_source = "instant"
            await self.emit({"type": "intervene", "source": "instant", "text": heuristics.offline_intervention(self.language), "risk_score": h.score})
            if not self.alerted:
                self.alerted = True
                self.last_analysis = fallback_analysis(h, self.language)  # keyword-based details until Gemini replies
                await self.alert_guardian(auto=True)
        if final:
            self._dirty = True
            if not self._loop_task or self._loop_task.done():
                self._loop_task = asyncio.create_task(self._analysis_loop())

    async def reset(self) -> None:
        await self.drain()
        self.utterances, self.interim, self.last_analysis = [], "", None
        self.alerted, self._last_heur = False, None
        self._intervened_score, self._intervened_at = None, 0.0
        self._intervened_source, self._gemini_spoke = None, False
        self._second_pending, self._second_turns = False, None
        self._checked.clear()

    def close(self) -> None:
        """Cancel everything still running (called when a session is replaced or the socket closes)."""
        for t in [self._loop_task, *self._bg]:
            if t and not t.done():
                t.cancel()

    async def drain(self) -> None:
        """Wait until every pending analysis / fact-check is finished (used by tests + eval)."""
        while True:
            pending = [t for t in [self._loop_task, *self._bg] if t and not t.done()]
            if not pending:
                return
            await asyncio.gather(*pending, return_exceptions=True)

    # --------------------------------------------------------------- analysis
    async def _analysis_loop(self) -> None:
        while self._dirty:
            self._dirty = False
            try:
                await self._analyze_once()
            except Exception:
                log.exception("analysis crashed")

    async def _analyze_once(self) -> None:
        text = self.full_text(with_interim=False)
        h = heuristics.scan(text)
        started = time.perf_counter()
        source, playbooks = "gemini", []
        try:
            if not self.gemini.configured:
                raise RuntimeError("GEMINI_API_KEY is not configured")
            playbooks = await asyncio.wait_for(self.gemini.retrieve_playbooks(text, h.playbook_ids), GEMINI_TIMEOUT_S)
            gate = asyncio.create_task(self._decide(text))  # runs alongside the analysis, so it adds no delay
            analysis = await asyncio.wait_for(
                self.gemini.analyze(
                    text, self.language, playbooks, self.last_analysis.risk_score if self.last_analysis else None
                ),
                GEMINI_TIMEOUT_S,
            )
            p_scam = await gate
        except Exception as e:
            log.warning("Gemini unavailable, offline mode: %s", e)
            source = "offline-rules"
            analysis = fallback_analysis(h, self.language)
            playbooks = [PLAYBOOK_BY_ID[i] for i in h.playbook_ids[:2] if i in PLAYBOOK_BY_ID]
            await self.emit({"type": "error", "degraded": True, "message": f"Gemini unavailable ({type(e).__name__}); running in offline-rules mode"})
            p_scam = None
        analysis.risk_score = max(0, min(100, analysis.risk_score))
        fast = analysis.model_copy(deep=True)
        held = source == "gemini" and policy.should_hold_warning(analysis, p_scam)
        if held:  # the gate is confident this is genuine: show caution until the tie-breaker answers
            analysis.risk_level, analysis.risk_score, analysis.intervention = "caution", min(analysis.risk_score, 69), ""
        self.last_analysis = analysis
        await self.emit(
            {
                "type": "analysis",
                "source": source,
                "stage": "fast",
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "analysis": analysis.model_dump(),
                "playbooks": [_public_playbook(p) for p in playbooks],
                "turns": len(self.utterances),
                "decision": None if p_scam is None else {"p_scam": round(p_scam, 3), "model": config.DECISION_MODEL},
                "held": held,
            }
        )
        if source == "gemini" and policy.needs_second_opinion(fast, p_scam) and self._may_ask_second(held):
            self._second_pending, self._second_turns = True, len(self.utterances)
            self._spawn(self._second_opinion(text, fast, p_scam, playbooks))
        await self._act(analysis, source)

    async def _decide(self, text: str) -> float | None:
        decide = getattr(self.gemini, "decide", None)
        if decide is None:
            return None
        try:
            return await decide(text)
        except Exception as e:
            log.info("decision gate failed: %s", e)
            return None

    def _may_ask_second(self, held: bool) -> bool:
        """At most one tie-breaker at a time, and only again once the call has moved on by 2+ sentences."""
        if self._second_pending:
            return False
        return held or self._second_turns is None or len(self.utterances) >= self._second_turns + 2

    async def _second_opinion(self, text: str, fast: Analysis, p_scam: float | None, playbooks: list[dict]) -> None:
        started = time.perf_counter()
        try:
            second, model = await asyncio.wait_for(
                self.gemini.second_opinion(text, self.language, playbooks), config.SECOND_OPINION_TIMEOUT_S + 5
            )
        except Exception as e:
            log.info("second opinion unavailable: %s", e)
            if policy.should_hold_warning(fast, p_scam):  # no tie-breaker: safety first, release the held warning
                second = None
                model = None
            else:
                return
        finally:
            self._second_pending = False
        final = policy.final_level(fast, p_scam, second) if second else "danger"
        await self.emit(
            {
                "type": "second_opinion",
                "model": model,
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "risk_level": second.risk_level if second else None,
                "risk_score": second.risk_score if second else None,
                "final_level": final,
            }
        )
        current = self.last_analysis
        if final != "danger" or (current is not None and current.risk_level == "danger"):
            return
        chosen = second if second is not None and second.risk_level == "danger" else fast
        chosen.risk_level, chosen.risk_score = "danger", max(chosen.risk_score, policy.DANGER_MIN)
        chosen.intervention = chosen.intervention or fast.intervention
        self.last_analysis = chosen
        await self.emit(
            {
                "type": "analysis",
                "source": "gemini",
                "stage": "second_opinion",
                "model": model,
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "analysis": chosen.model_dump(),
                "playbooks": [_public_playbook(p) for p in playbooks],
                "turns": len(self.utterances),
            }
        )
        await self._act(chosen, "gemini")

    # ------------------------------------------------------------ intervene/act
    async def _act(self, a: Analysis, source: str) -> None:
        if a.risk_level == "danger":
            now = time.monotonic()
            first = self._intervened_score is None
            # Gemini's own warning replaces the instant one once (it is more specific), then only on a big new jump.
            confirm_instant = self._intervened_source == "instant" and not self._gemini_spoke
            jumped = (
                self._intervened_score is not None
                and a.risk_score - self._intervened_score >= REINTERVENE_SCORE_JUMP
                and now - self._intervened_at >= REINTERVENE_COOLDOWN_S
            )
            if first or confirm_instant or jumped:
                self._intervened_score, self._intervened_at = a.risk_score, now
                self._intervened_source = "gemini"
                self._gemini_spoke = True
                await self.emit(
                    {
                        "type": "intervene",
                        "source": "gemini",
                        "text": a.intervention or heuristics.offline_intervention(self.language),
                        "risk_score": a.risk_score,
                    }
                )
            if not self.alerted:
                self.alerted = True
                await self.alert_guardian(auto=True)
            elif confirm_instant:
                await self.alert_guardian(auto=True)  # send the family Gemini's full details as an update
        if source == "gemini" and a.risk_score >= 50:
            for claim in a.claims_to_verify[:2]:
                key = claim.strip().lower()
                if key and key not in self._checked:
                    self._checked.add(key)
                    self._spawn(self._verify(claim))

    def _spawn(self, coro: Awaitable[None]) -> None:
        task = asyncio.create_task(coro)
        self._bg.add(task)
        task.add_done_callback(self._bg.discard)

    async def _verify(self, claim: str) -> None:
        try:
            check = await asyncio.wait_for(self.gemini.verify_claim(claim, self.language), 25)
            await self.emit({"type": "verification", "check": check.model_dump()})
        except Exception as e:
            log.info("claim verification failed: %s", e)

    async def alert_guardian(self, auto: bool = False) -> None:
        a = self.last_analysis
        payload = {
            "user_name": self.user_name or "Your family member",
            "scam_type": a.scam_type if a else "Possible scam call",
            "risk_score": a.risk_score if a else 0,
            "summary": a.summary if a else "They pressed the alert button during a suspicious call.",
            "quotes": [f.quote for f in (a.red_flags if a else [])[:3]],
            "auto": auto,
        }
        delivered = await self.hub.alert(self.guardian_code, payload) if self.guardian_code else 0
        await self.emit({"type": "guardian_alert", "delivered": delivered, "auto": auto, "has_code": bool(self.guardian_code)})
