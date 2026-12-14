"""Start the stubs as local processes on free ports (used by the e2e test and the benchmark)."""

import os
import socket
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).parents[2]
ROLES = ("tape", "ledger", "gatekeeper", "shootout")


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@contextmanager
def stub_stack(
    extra_env: dict[str, str] | None = None, log_dir: Path | None = None
) -> Generator[dict[str, str]]:
    """The stubs on free ports; with `log_dir`, each one's stderr goes to `<role>.log` there."""
    ports = {role: _port() for role in ROLES}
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
            [sys.executable, "-m", "stack_stubs", role, "--port", str(port)],
            env=env,
            stderr=logs[role],
        )
        for role, port in ports.items()
    ]
    try:
        yield urls
    finally:
        for proc in procs:
            proc.terminate()
            proc.wait(timeout=10)
        for file in logs.values():
            if file is not None:
                file.close()
