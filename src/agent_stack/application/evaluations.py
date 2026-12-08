"""Check that Trail's score reached Beacon as evaluation events for this commit."""

from agent_stack.application.ports import Clock, EvaluationStore
from agent_stack.domain.checks import Report
from agent_stack.domain.evaluations import evaluations_check


def check_evaluations(
    store: EvaluationStore,
    commit: str,
    clock: Clock,
    wait_seconds: float = 0.0,
    interval: float = 1.0,
) -> Report:
    """Wait up to `wait_seconds` for the events to be queryable, then check them."""
    deadline = clock.now() + wait_seconds
    while not (results := store.results(commit)) and clock.now() < deadline:
        clock.sleep(interval)
    return Report("evals", (evaluations_check(results, commit),))
