"""A destructive call held by Countersign until a person approves or refuses it."""

import json
from dataclasses import dataclass, field
from typing import Any

SHORT_TOKEN = 12
"""Characters of the token shown to a person; Shootout accepts any unique prefix of 8 or more."""


class ApprovalError(Exception):
    """The decision could not be delivered: no such pending call, or Shootout refused it."""


@dataclass(frozen=True, slots=True)
class PendingApproval:
    token: str
    tool: str
    arguments: dict[str, Any] = field(default_factory=dict[str, Any])
    seq: int = 0
    """Which hold this is: the same call held again has the same token and a new `seq`."""

    @property
    def short_token(self) -> str:
        return self.token[:SHORT_TOKEN]

    def describe(self) -> str:
        return f"{self.tool} {json.dumps(self.arguments, sort_keys=True)}"
