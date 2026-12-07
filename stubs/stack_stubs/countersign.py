"""Stub of agent-tool-confirm: preview, approve, then execute only the approved arguments."""

import hashlib
import hmac
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class Preview:
    tool: str
    arguments: dict[str, Any]
    token: str


@dataclass(frozen=True, slots=True)
class Decision:
    approved: bool
    reason: str


class Approver(Protocol):
    """Decides on a previewed call. May wait, for example for a person."""

    name: str

    async def decide(self, preview: Preview) -> Decision: ...


class NotApprovedError(Exception):
    """The approver refused, or the arguments changed after the preview."""

    def __init__(self, message: str, stamp: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.stamp = stamp


class Countersign:
    def __init__(self, secret: bytes, approver: Approver) -> None:
        self._secret = secret
        self._approver = approver

    def preview(self, tool: str, arguments: dict[str, Any]) -> Preview:
        return Preview(tool, dict(arguments), self._sign(tool, arguments))

    async def execute(
        self,
        preview: Preview,
        arguments: dict[str, Any],
        call: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
    ) -> dict[str, Any]:
        if not hmac.compare_digest(preview.token, self._sign(preview.tool, arguments)):
            raise NotApprovedError(f"{preview.tool}: arguments changed after the preview")
        decision = await self._approver.decide(preview)
        if not decision.approved:
            stamp = self._stamp(preview, "refused", verified=False, reason=decision.reason)
            raise NotApprovedError(f"{preview.tool}: approval refused ({decision.reason})", stamp)
        result = await call(arguments)
        return {**result, "countersign": self._stamp(preview, "approved", verified=True)}

    def _stamp(
        self, preview: Preview, status: str, *, verified: bool, reason: str | None = None
    ) -> dict[str, Any]:
        stamp: dict[str, Any] = {
            "status": status,
            "verified": verified,
            "approver": self._approver.name,
            "token_sha256": hashlib.sha256(preview.token.encode()).hexdigest()[:16],
        }
        if reason is not None:
            stamp["reason"] = reason
        return stamp

    def _sign(self, tool: str, arguments: dict[str, Any]) -> str:
        canonical = json.dumps([tool, arguments], sort_keys=True, separators=(",", ":"))
        return hmac.new(self._secret, canonical.encode(), hashlib.sha256).hexdigest()
