"""Who approves a destructive call: a fixed demo policy, or a person through `stack approve`."""

import asyncio
from dataclasses import dataclass
from typing import Any

from stack_stubs.countersign import Approver, Decision, Preview

MIN_PREFIX = 8
"""Shortest token prefix accepted by `decide`, so a person does not have to type 64 characters."""


class AutoApprover:
    """The demo policy: every call is approved without asking anyone."""

    name = "auto (demo policy)"

    async def decide(self, preview: Preview) -> Decision:
        return Decision(True, "demo policy")


@dataclass(frozen=True, slots=True)
class Pending:
    preview: Preview
    future: "asyncio.Future[Decision]"
    seq: int = 0
    """Counts holds, so the same call held again (same token) is told apart from the last one."""

    def describe(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "token": self.preview.token,
            "tool": self.preview.tool,
            "arguments": self.preview.arguments,
        }


class UnknownTokenError(LookupError):
    """No pending call matches the token."""


class AmbiguousTokenError(LookupError):
    """More than one pending call starts with the token."""


class ManualApprover:
    """Holds each call until a person approves or refuses it, or the timeout passes."""

    name = "manual (stack approve)"

    def __init__(self, timeout_seconds: float) -> None:
        self._timeout = timeout_seconds
        self._pending: dict[str, Pending] = {}
        self._holds = 0

    async def decide(self, preview: Preview) -> Decision:
        waiting = self._pending.get(preview.token)
        if waiting is None:
            future: asyncio.Future[Decision] = asyncio.get_running_loop().create_future()
            self._holds += 1
            waiting = self._pending[preview.token] = Pending(preview, future, self._holds)
        try:
            return await asyncio.wait_for(asyncio.shield(waiting.future), self._timeout)
        except TimeoutError:
            self._close(waiting, f"no decision within {self._timeout:g} s")
            return waiting.future.result()
        except asyncio.CancelledError:
            self._close(waiting, "the run was cancelled")
            raise

    def pending(self) -> list[dict[str, Any]]:
        return [p.describe() for p in self._pending.values()]

    def resolve(self, token: str, approve: bool) -> dict[str, Any]:
        """Approve or refuse the one pending call whose token starts with `token`."""
        if len(token) < MIN_PREFIX:
            raise UnknownTokenError(f"use at least {MIN_PREFIX} characters of the token")
        matches = [p for t, p in self._pending.items() if t.startswith(token)]
        if not matches:
            raise UnknownTokenError(f"no call is waiting for token {token!r}")
        if len(matches) > 1:
            raise AmbiguousTokenError(f"{len(matches)} calls start with {token!r}; use more of it")
        waiting = matches[0]
        decision = "approved" if approve else "refused"
        reason = "approved with stack approve" if approve else "refused with stack refuse"
        self._close(waiting, reason, approved=approve)
        return {**waiting.describe(), "decision": decision}

    def _close(self, waiting: Pending, reason: str, *, approved: bool = False) -> None:
        if not waiting.future.done():
            waiting.future.set_result(Decision(approved, reason))
        if self._pending.get(waiting.preview.token) is waiting:
            del self._pending[waiting.preview.token]


def approver_from(mode: str, timeout_seconds: float) -> Approver:
    if mode == "auto":
        return AutoApprover()
    if mode == "manual":
        return ManualApprover(timeout_seconds)
    raise ValueError(f"COUNTERSIGN_APPROVER must be auto or manual, not {mode!r}")
