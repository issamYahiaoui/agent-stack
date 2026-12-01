"""Start every stub as a process, wire them like compose does, and run the tour."""

import os
import socket
import subprocess
import sys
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

ROOT = Path(__file__).parents[2]
pytestmark = pytest.mark.e2e


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def stack() -> Generator[dict[str, str]]:
    ports = {role: _port() for role in ("tape", "ledger", "gatekeeper", "shootout")}
    urls = {role: f"http://127.0.0.1:{port}" for role, port in ports.items()}
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "stubs"),
        "TAPE_CASSETTE": str(ROOT / "cassettes" / "tour.json"),
        "LEDGER_MCP_URL": f"{urls['ledger']}/mcp",
        "GATEKEEPER_URL": urls["gatekeeper"],
        "LLM_BASE_URL": f"{urls['tape']}/v1",
    }
    env.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)
    procs = [
        subprocess.Popen([sys.executable, "-m", "stack_stubs", role, "--port", str(port)], env=env)
        for role, port in ports.items()
    ]
    try:
        yield urls
    finally:
        for proc in procs:
            proc.terminate()
            proc.wait(timeout=10)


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
