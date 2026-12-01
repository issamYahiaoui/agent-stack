"""Start every stub as a process, wire them like compose does, and run the tour."""

import time
from collections.abc import Generator
from pathlib import Path

import httpx
import pytest

from agent_stack.adapters.clock import SystemClock
from agent_stack.adapters.files import FileTrajectorySink
from agent_stack.adapters.http import HttpAgentRunner, HttpHealthProbe
from agent_stack.adapters.tracing import OtelTracing
from agent_stack.application.smoke import run_smoke
from agent_stack.application.tour import run_tour
from agent_stack.domain.components import probed
from agent_stack.domain.tour import TourTask
from stack_stubs import trail
from stack_stubs.local import stub_stack

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def stack() -> Generator[dict[str, str]]:
    with stub_stack() as urls:
        yield urls


def test_tour_through_every_stub_passes_and_trail_scores_it(
    stack: dict[str, str], tmp_path: Path
) -> None:
    services = [c for c in probed() if c.key != "beacon"]
    with httpx.Client() as client:
        smoke = run_smoke(HttpHealthProbe(stack, client), services, SystemClock(), 30, 0.2)
        assert smoke.passed, smoke.failures
        started = time.monotonic()
        result = run_tour(
            HttpAgentRunner(stack["shootout"], client),
            TourTask(),
            tracing=OtelTracing(),
            clock=SystemClock(),
            sink=FileTrajectorySink(tmp_path),
        )
    assert result.report.passed, result.report.failures
    assert time.monotonic() - started < 30
    assert trail.main(tmp_path) == 0
