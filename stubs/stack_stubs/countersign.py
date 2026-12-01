"""Stub of agent-tool-confirm: preview, approve, then execute only the approved arguments."""

import hashlib
import hmac
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


class NotApprovedError(Exception):
    """The approver refused, or the arguments changed after the preview."""


@dataclass(frozen=True, slots=True)
class Preview:
    tool: str
    arguments: dict[str, Any]
    token: str


class Countersign:
    def __init__(self, secret: bytes, approve: Callable[[Preview], bool], approver: str) -> None:
        self._secret = secret
        self._approve = approve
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
        if not self._approve(preview):
            raise NotApprovedError(f"{preview.tool}: approval refused")
        result = await call(arguments)
        stamp = {
            "status": "approved",
            "verified": True,
            "approver": self._approver,
            "token_sha256": hashlib.sha256(preview.token.encode()).hexdigest()[:16],
        }
        return {**result, "countersign": stamp}

    def _sign(self, tool: str, arguments: dict[str, Any]) -> str:
        canonical = json.dumps([tool, arguments], sort_keys=True, separators=(",", ":"))
        return hmac.new(self._secret, canonical.encode(), hashlib.sha256).hexdigest()
