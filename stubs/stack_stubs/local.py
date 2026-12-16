"""Start the stubs as local processes: on free ports for tests, on fixed ports in one container."""

import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import FrameType

ROOT = Path(__file__).parents[2]
ROLES = ("tape", "ledger", "gatekeeper", "shootout")

LIVE_PORTS: Mapping[str, int] = {"tape": 8080, "ledger": 8001, "gatekeeper": 8002, "shootout": 8000}
"""The ports `python -m stack_stubs all` listens on; the Cloudflare Worker routes to these."""


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@contextmanager
def stub_stack(
    extra_env: dict[str, str] | None = None,
    log_dir: Path | None = None,
    ports: Mapping[str, int] | None = None,
) -> Generator[dict[str, str]]:
    """The stubs on free ports (or `ports`); with `log_dir`, stderr goes to `<role>.log` there."""
    with _running(extra_env, log_dir, ports) as (urls, _):
        yield urls


def serve_all(ports: Mapping[str, int] = LIVE_PORTS, host: str = "0.0.0.0") -> int:
    """Run every stub on `ports` until one exits or a stop signal arrives; return its code."""
    stopping = False

    def stop(_signum: int, _frame: FrameType | None) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with _running(None, None, ports, host) as (_, procs):
        while not stopping:
            for proc in procs:
                if proc.poll() is not None:
                    print(
                        f"stack_stubs: {proc.args} exited with {proc.returncode}", file=sys.stderr
                    )
                    return proc.returncode or 1
            time.sleep(0.5)
    return 0


@contextmanager
def _running(
    extra_env: dict[str, str] | None,
    log_dir: Path | None,
    ports: Mapping[str, int] | None,
    host: str = "127.0.0.1",
) -> Generator[tuple[dict[str, str], list[subprocess.Popen[bytes]]]]:
    ports = dict(ports) if ports else {role: _port() for role in ROLES}
    urls = {role: f"http://127.0.0.1:{port}" for role, port in ports.items()}
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "stubs"),
        "TAPE_CASSETTE": str(ROOT / "cassettes" / "tour.json"),
        "LEDGER_MCP_URL": f"{urls['ledger']}/mcp",
        "GATEKEEPER_URL": urls["gatekeeper"],
        "LLM_BASE_URL": f"{urls['tape']}/v1",
        **(extra_env or {}),
    }
    env.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)
    logs = {role: (log_dir / f"{role}.log").open("w") if log_dir else None for role in ports}
    procs = [
        subprocess.Popen(
            [sys.executable, "-m", "stack_stubs", role, "--port", str(port), "--host", host],
            env=env,
            stderr=logs[role],
        )
        for role, port in ports.items()
    ]
    try:
        yield urls, procs
    finally:
        for proc in procs:
            proc.terminate()
            proc.wait(timeout=10)
        for file in logs.values():
            if file is not None:
                file.close()
