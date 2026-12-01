"""Contract C1 as plain domain objects."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class StopReason(StrEnum):
    COMPLETED = "completed"
    STEP_LIMIT = "step_limit"
    TIMEOUT = "timeout"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class Step:
    index: int
    type: str
    name: str
    arguments: dict[str, Any]
    result: Any
    error: str | None
    duration_ms: int


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0.0


@dataclass(frozen=True, slots=True)
class Trajectory:
    run_id: str
    task_id: str
    harness: str
    model: str
    steps: tuple[Step, ...]
    final_answer: str
    stop_reason: StopReason
    usage: Usage = field(default_factory=Usage)
    duration_ms: int = 0

    def calls(self, name: str) -> tuple[Step, ...]:
        return tuple(s for s in self.steps if s.type == "tool_call" and s.name == name)

    def replay_signature(self) -> tuple[object, ...]:
        """What must be identical between two replayed runs: no ids, no timings."""
        steps = tuple((s.type, s.name, repr(s.arguments), repr(s.result)) for s in self.steps)
        return (self.model, steps, self.final_answer, self.stop_reason, self.usage)
