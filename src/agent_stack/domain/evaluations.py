"""Trail's evaluation results as Beacon stores them, and what makes them count."""

from collections.abc import Sequence
from dataclasses import dataclass

from agent_stack.domain.checks import Check

EVENT_NAME = "gen_ai.evaluation.result"
"""The OpenTelemetry GenAI event Trail sends once per assertion."""

CHECK_NAME = "evaluation events in Beacon"


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    """One `gen_ai.evaluation.result` event: an assertion, its score and the commit it ran on."""

    name: str
    score: float
    label: str
    commit: str


def mean_score(results: Sequence[EvaluationResult]) -> float:
    return sum(r.score for r in results) / len(results) if results else 0.0


def evaluations_check(results: Sequence[EvaluationResult], commit: str) -> Check:
    """Passes when Beacon holds at least one event for `commit` and every one of them passed."""
    if not results:
        return Check("trail", CHECK_NAME, False, f"no {EVENT_NAME} events for commit {commit}")
    failed = sorted({r.name for r in results if r.label != "pass"})
    detail = f"{len(results)} events for commit {commit[:12]}, score {mean_score(results):.2f}"
    if failed:
        detail += f"; failed: {', '.join(failed)}"
    return Check("trail", CHECK_NAME, not failed, detail)
