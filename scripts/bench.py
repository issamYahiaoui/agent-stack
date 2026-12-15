"""Benchmark: the stack's own overhead, and one tour request through the stub stack.

Rules: warm-up, at least 30 measured runs, a monotonic clock, fakes with
a known fixed delay to separate our overhead from the services', raw results committed.
"""

import json
import os
import platform
import statistics
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from agent_stack.adapters.clock import SystemClock
from agent_stack.adapters.fakes import (
    FakeAgentRunner,
    FakeClock,
    FakeTraceStore,
    FakeTracing,
    MemorySink,
)
from agent_stack.adapters.http import HttpAgentRunner, HttpHealthProbe
from agent_stack.application.smoke import run_smoke
from agent_stack.application.tour import run_tour
from agent_stack.domain.components import probed
from agent_stack.domain.tour import TourTask
from stack_stubs.local import ROOT, stub_stack

WARMUP, RUNS = 5, 50
FAKE_DELAY_S = 0.010
OUT = ROOT / "bench" / "results" / "bench.json"


def _cpu() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return f"{line.split(':', 1)[1].strip()} x{os.cpu_count()}"
    except OSError:
        pass
    return f"{platform.processor() or platform.machine()} x{os.cpu_count()}"


def machine() -> str:
    """CPU, OS and Python version, as every benchmark result states it."""
    return f"{_cpu()}, {platform.system()}, Python {platform.python_version()}"


def _ms(samples: list[float]) -> dict[str, float]:
    q = statistics.quantiles(samples, n=100, method="inclusive")
    return {"p50_ms": round(q[49], 3), "p95_ms": round(q[94], 3)}


def overhead() -> list[float]:
    """Tour checks with a fake Shootout that takes exactly FAKE_DELAY_S per run (two runs)."""
    task, samples = TourTask(), list[float]()
    for i in range(WARMUP + RUNS):
        start = time.perf_counter()
        run_tour(
            FakeAgentRunner(FAKE_DELAY_S),
            task,
            tracing=FakeTracing(),
            clock=FakeClock(),
            traces=FakeTraceStore(task),
            sink=MemorySink(),
        )
        elapsed = time.perf_counter() - start - 2 * FAKE_DELAY_S
        if i >= WARMUP:
            samples.append(elapsed * 1000)
    return samples


def through_stubs() -> list[float]:
    """One tour request (POST /runs) through Shootout, Ledger (MCP), Gatekeeper and Tape."""
    task, samples = TourTask(), list[float]()
    with stub_stack() as urls, httpx.Client() as client:
        services = [c for c in probed() if c.key != "beacon"]
        if not run_smoke(HttpHealthProbe(urls, client), services, SystemClock(), 30, 0.2).passed:
            raise SystemExit("stubs did not start")
        runner = HttpAgentRunner(urls["shootout"], client)
        for i in range(WARMUP + RUNS):
            start = time.perf_counter()
            runner.run(task)
            if i >= WARMUP:
                samples.append((time.perf_counter() - start) * 1000)
    return samples


def main() -> None:
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    ).stdout.strip()
    over, stubs = overhead(), through_stubs()
    result = {
        "date": datetime.now(UTC).date().isoformat(),
        "commit": commit,
        "machine": machine(),
        "warmup": WARMUP,
        "runs": RUNS,
        "fake_delay_ms": FAKE_DELAY_S * 1000,
        "tour_overhead": {**_ms(over), "raw_ms": [round(s, 3) for s in over]},
        "request_through_stubs": {**_ms(stubs), "raw_ms": [round(s, 3) for s in stubs]},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("tour_overhead", "request_through_stubs")}
        )
    )
    print("tour overhead", _ms(over), "request through stubs", _ms(stubs))


if __name__ == "__main__":
    main()
