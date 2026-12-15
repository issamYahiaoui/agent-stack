"""`make bench-compose`: how long `docker compose up` takes until the smoke test passes.

Each run starts the stub stack from stopped (`up --detach --no-build`, every container created
fresh), polls every health endpoint until all pass, then stops it with `down -v` outside the
timed window. `make bench-compose` builds and pulls the images before the first run, so the
number is the start time of the containers, not a download. Warm-up runs first, then at least
30 measured runs on a monotonic clock; the raw samples go to bench/results/compose.json.
"""

import json
import platform
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx

from agent_stack.adapters.clock import SystemClock
from agent_stack.adapters.http import HttpHealthProbe
from agent_stack.application.smoke import run_smoke
from agent_stack.config import StackSettings
from agent_stack.domain.components import probed
from bench import machine

ROOT = Path(__file__).parents[1]
OUT = ROOT / "bench" / "results" / "compose.json"
COMPOSE = ("docker", "compose", "-f", "docker-compose.yml", "-f", "compose.stubs.yml")
SERVICES = ("beacon", "shootout")
WARMUP, RUNS = 2, 30
TIMEOUT_S, POLL_S = 120.0, 0.1


class ColdStartError(RuntimeError):
    """The stack did not pass its smoke test within the timeout."""


def summary(samples_s: list[float]) -> dict[str, float]:
    """p50, p95 and the spread of the measured runs, in seconds."""
    q = statistics.quantiles(samples_s, n=100, method="inclusive")
    return {
        "p50_s": round(q[49], 2),
        "p95_s": round(q[94], 2),
        "min_s": round(min(samples_s), 2),
        "max_s": round(max(samples_s), 2),
    }


def measure(
    start: Callable[[], None],
    healthy: Callable[[], bool],
    stop: Callable[[], None],
    *,
    clock: Callable[[], float] = time.perf_counter,
    warmup: int = WARMUP,
    runs: int = RUNS,
) -> list[float]:
    """Seconds from `start` to `healthy` returning true, per measured run; `stop` is untimed."""
    samples: list[float] = []
    for i in range(warmup + runs):
        began = clock()
        try:
            start()
            if not healthy():
                raise ColdStartError(f"run {i + 1}: smoke test did not pass in {TIMEOUT_S:.0f} s")
            elapsed = clock() - began
        finally:
            stop()
        if i >= warmup:
            samples.append(elapsed)
    return samples


def _compose(*args: str) -> None:
    subprocess.run([*COMPOSE, *args], cwd=ROOT, check=True, capture_output=True)


def _healthy(client: httpx.Client) -> Callable[[], bool]:
    probe = HttpHealthProbe(StackSettings().base_urls(), client)
    clock = SystemClock()
    return lambda: run_smoke(probe, probed(), clock, TIMEOUT_S, POLL_S).passed


def _output(*cmd: str) -> str:
    done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip()


def main() -> int:
    _compose("down", "-v")
    with httpx.Client() as client:
        try:
            samples = measure(
                lambda: _compose("up", "--detach", "--no-build", *SERVICES),
                _healthy(client),
                lambda: _compose("down", "-v"),
            )
        except ColdStartError as error:
            print(error, file=sys.stderr)
            return 1
    result = {
        "date": datetime.now(UTC).date().isoformat(),
        "commit": _output("git", "rev-parse", "--short", "HEAD"),
        "machine": machine(),
        "docker": _output("docker", "version", "--format", "{{.Server.Version}}"),
        "command": "docker compose -f docker-compose.yml -f compose.stubs.yml "
        f"up --detach --no-build {' '.join(SERVICES)}, then `stack smoke`",
        "warmup": WARMUP,
        "runs": RUNS,
        "poll_interval_s": POLL_S,
        "cold_start": {**summary(samples), "raw_s": [round(s, 3) for s in samples]},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(f"cold start over {RUNS} runs ({platform.system()}):", summary(samples))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
