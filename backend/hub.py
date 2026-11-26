"""Guardian hub: connects a protected person's session to their family member's phone.

Flow: the protected user creates a 6-character code and shares a link (or QR). The guardian
opens the link on their own phone, which keeps a WebSocket open to this hub. When Kavach
detects danger (or the user taps "Alert family") the hub pushes an alert to every connected
guardian instantly.

Hackathon note: state is kept in memory, so the Cloud Run service is deployed with
--max-instances=1. For production this would move to Firestore + Firebase Cloud Messaging
(true background push when the guardian's app is closed).
"""
import asyncio
import logging
import secrets
import time
from typing import Any, Protocol

log = logging.getLogger("kavach.hub")
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no look-alike characters (0/O, 1/I/L)


class Sock(Protocol):
    async def send_json(self, data: Any) -> None: ...


def new_code() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(6))


class GuardianHub:
    def __init__(self) -> None:
        self.guardians: dict[str, set[Sock]] = {}
        self.watchers: dict[str, set[Sock]] = {}  # protected users listening for guardian status
        self.last_alert: dict[str, dict] = {}

    async def _safe_send(self, ws: Sock, payload: dict) -> bool:
        try:
            await ws.send_json(payload)
            return True
        except Exception:
            return False

    async def _notify_status(self, code: str) -> None:
        payload = {"type": "guardian_status", "connected": len(self.guardians.get(code, ()))}
        await asyncio.gather(*[self._safe_send(w, payload) for w in list(self.watchers.get(code, ()))])

    async def add_guardian(self, code: str, ws: Sock) -> None:
        self.guardians.setdefault(code, set()).add(ws)
        if code in self.last_alert:  # a guardian who joins late still sees the latest alert
            await self._safe_send(ws, {**self.last_alert[code], "replay": True})
        await self._notify_status(code)

    async def remove_guardian(self, code: str, ws: Sock) -> None:
        self.guardians.get(code, set()).discard(ws)
        await self._notify_status(code)

    async def add_watcher(self, code: str, ws: Sock) -> None:
        self.watchers.setdefault(code, set()).add(ws)
        await self._safe_send(ws, {"type": "guardian_status", "connected": len(self.guardians.get(code, ()))})

    def remove_watcher(self, code: str, ws: Sock) -> None:
        self.watchers.get(code, set()).discard(ws)

    async def alert(self, code: str, payload: dict) -> int:
        """Push an alert to every guardian; returns how many phones received it."""
        message = {"type": "alert", "sent_at": time.time(), **payload}
        self.last_alert[code] = message
        results = await asyncio.gather(*[self._safe_send(g, message) for g in list(self.guardians.get(code, ()))])
        return sum(results)
