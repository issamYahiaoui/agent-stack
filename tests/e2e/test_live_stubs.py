"""`python -m stack_stubs all`: every service stub in one process tree, as the live container."""

import json
import re
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from agent_stack.cli.main import main
from stack_stubs.local import LIVE_PORTS, ROLES, ROOT

pytestmark = pytest.mark.e2e

FREE_PORTS = """
import json, sys
from stack_stubs.local import serve_all
sys.exit(serve_all(json.loads(sys.argv[1]), host="127.0.0.1"))
"""


def _free_ports() -> dict[str, int]:
    from stack_stubs.local import _port  # pyright: ignore[reportPrivateUsage]  # noqa: PLC0415

    return {role: _port() for role in ROLES}


def _start(ports: dict[str, int]) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [sys.executable, "-c", FREE_PORTS, json.dumps(ports)],
        env={"PYTHONPATH": str(ROOT / "stubs"), "PATH": ""},
        stderr=subprocess.PIPE,
    )


def _wait_healthy(ports: dict[str, int], seconds: float = 30) -> None:
    deadline = time.monotonic() + seconds
    pending = dict(ports)
    with httpx.Client() as client:
        while pending and time.monotonic() < deadline:
            for role, port in list(pending.items()):
                try:
                    if client.get(f"http://127.0.0.1:{port}/healthz", timeout=1).status_code == 200:
                        del pending[role]
                except httpx.TransportError:
                    pass
            time.sleep(0.2)
    assert not pending, f"not healthy: {sorted(pending)}"


def test_the_worker_routes_to_the_ports_the_stubs_listen_on() -> None:
    source = (ROOT / "worker" / "route.ts").read_text()
    found = re.search(r"export const PORTS = \{(.*?)\} as const;", source)
    assert found is not None
    worker_ports = {k: int(v) for k, v in re.findall(r"(\w+): (\d+)", found.group(1))}
    assert worker_ports == dict(LIVE_PORTS)


def test_all_serves_the_tour_and_stops_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ports = _free_ports()
    proc = _start(ports)
    try:
        _wait_healthy(ports)
        for role, port in ports.items():
            monkeypatch.setenv(f"STACK_{role.upper()}_URL", f"http://127.0.0.1:{port}")
        monkeypatch.setenv("STACK_TRAJECTORIES_DIR", str(tmp_path))
        assert main(["--no-color", "tour", "--no-traces"]) == 0
    finally:
        proc.send_signal(signal.SIGTERM)
        code = proc.wait(timeout=20)
    assert code == 0
    for port in ports.values():
        with pytest.raises(httpx.TransportError):
            httpx.get(f"http://127.0.0.1:{port}/healthz", timeout=1)


def test_all_exits_with_an_error_when_a_stub_cannot_start() -> None:
    ports = _free_ports()
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", ports["ledger"]))
        taken.listen()
        proc = _start(ports)
        code = proc.wait(timeout=30)
    assert code != 0
    assert proc.stderr is not None
    assert b"exited with" in proc.stderr.read()
