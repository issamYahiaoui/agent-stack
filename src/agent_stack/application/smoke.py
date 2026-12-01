"""Smoke test: every long-running service answers its health endpoint."""

from collections.abc import Sequence

from agent_stack.application.ports import Clock, HealthProbe
from agent_stack.domain.checks import Check, Report
from agent_stack.domain.components import Component


def run_smoke(
    probe: HealthProbe,
    components: Sequence[Component],
    clock: Clock,
    wait_seconds: float = 0.0,
    interval: float = 1.0,
) -> Report:
    deadline = clock.now() + wait_seconds
    results: dict[str, Check] = {}
    pending = list(components)
    while True:
        for component in pending:
            results[component.key] = probe.check(component)
        pending = [c for c in pending if not results[c.key].passed]
        if not pending or clock.now() >= deadline:
            break
        clock.sleep(interval)
    return Report("smoke", tuple(results[c.key] for c in components))
