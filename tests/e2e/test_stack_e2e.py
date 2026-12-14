"""Start every stub as a process, wire them like compose does, and run the tour."""

import json
import threading
import time
from collections.abc import Generator
from pathlib import Path

import httpx
import pytest

from agent_stack.adapters.clock import SystemClock
from agent_stack.adapters.files import FileTrajectorySink
from agent_stack.adapters.http import HttpAgentRunner, HttpApprovals, HttpHealthProbe
from agent_stack.adapters.tracing import OtelTracing
from agent_stack.application.smoke import run_smoke
from agent_stack.application.tour import run_tour
from agent_stack.cli.main import main
from agent_stack.domain.approvals import ApprovalError, PendingApproval
from agent_stack.domain.checks import Report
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


def test_two_harnesses_through_the_stubs_side_by_side(
    stack: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    for role in ("tape", "ledger", "gatekeeper", "shootout"):
        monkeypatch.setenv(f"STACK_{role.upper()}_URL", stack[role])
    monkeypatch.setenv("STACK_TRAJECTORIES_DIR", str(tmp_path))
    harnesses = ["--harness", "baseline", "--harness", "pydantic-ai"]
    code = main(["--no-color", "tour", "--no-traces", *harnesses])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "checks passed: smoke 4/4, baseline 7/7, pydantic-ai 7/7" in out
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "stack-tour.baseline.json",
        "stack-tour.pydantic-ai.json",
    ]
    assert trail.main(tmp_path) == 0


def test_an_unknown_harness_fails_its_column_only(
    stack: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    for role in ("tape", "ledger", "gatekeeper", "shootout"):
        monkeypatch.setenv(f"STACK_{role.upper()}_URL", stack[role])
    monkeypatch.setenv("STACK_TRAJECTORIES_DIR", str(tmp_path))
    code = main(["--no-color", "tour", "--no-traces", "--harness", "baseline", "--harness", "x"])
    out = capsys.readouterr().out
    assert code == 1
    assert "x, shootout, run completed:" in out and "unknown harness 'x'" in out
    assert "baseline 7/7, x 0/1" in out


@pytest.fixture(scope="module")
def manual_stack() -> Generator[dict[str, str]]:
    with stub_stack(
        {"COUNTERSIGN_APPROVER": "manual", "COUNTERSIGN_APPROVAL_TIMEOUT": "20"}
    ) as urls:
        yield urls


def _tour_deciding(
    stack: dict[str, str], decide_with: list[str], monkeypatch: pytest.MonkeyPatch
) -> tuple[Report, list[int]]:
    """Run the tour in a thread; answer each held call with the next `stack <verb>` command.

    Returns the tour report and, per decision, how many held calls were waiting at that moment.
    """
    monkeypatch.setenv("STACK_SHOOTOUT_URL", stack["shootout"])
    with httpx.Client() as client:
        services = [c for c in probed() if c.key != "beacon"]
        assert run_smoke(HttpHealthProbe(stack, client), services, SystemClock(), 30, 0.2).passed
        reports: list[Report] = []
        tour = threading.Thread(
            target=lambda: reports.append(
                run_tour(
                    HttpAgentRunner(stack["shootout"], client, 60),
                    TourTask(),
                    tracing=OtelTracing(),
                    clock=SystemClock(),
                ).report
            )
        )
        tour.start()
        waiting = _answer(stack, decide_with, tour)
        tour.join(timeout=30)
    assert not tour.is_alive() and reports
    return reports[0], waiting


def _answer(
    stack: dict[str, str], verbs: list[str], tour: threading.Thread, think: float = 0.0
) -> list[int]:
    """Play the person: wait for each held call, `think`, then run `stack <verb> <token>`."""
    waiting: list[int] = []
    with httpx.Client() as client:
        approvals = HttpApprovals(stack["shootout"], client)
        for verb in verbs:
            deadline = time.monotonic() + 20
            while not (held := _pending(approvals)) and time.monotonic() < deadline:
                time.sleep(0.05)
            assert tour.is_alive(), "the tour finished without waiting for a decision"
            time.sleep(think)
            waiting.append(len(held))
            assert main(["--no-color", verb, held[0].short_token]) == 0
    return waiting


def _pending(approvals: HttpApprovals) -> tuple[PendingApproval, ...]:
    try:
        return approvals.pending()
    except ApprovalError:  # Shootout still starting
        return ()


def test_stack_tour_prints_the_command_and_waits(
    manual_stack: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    for role in ("tape", "ledger", "gatekeeper", "shootout"):
        monkeypatch.setenv(f"STACK_{role.upper()}_URL", manual_stack[role])
    monkeypatch.setenv("STACK_COUNTERSIGN_APPROVER", "manual")
    monkeypatch.setenv("STACK_TRAJECTORIES_DIR", str(tmp_path))
    codes: list[int] = []
    tour = threading.Thread(
        target=lambda: codes.append(main(["--no-color", "tour", "--no-traces"]))
    )
    tour.start()
    _answer(manual_stack, ["approve", "approve"], tour, think=1.5)
    tour.join(timeout=30)
    out = capsys.readouterr().out
    assert codes == [0], out
    assert out.count("countersign: waiting for approval of forget") == 2
    assert out.count("  approve:  stack approve ") == 2


def test_manual_mode_waits_for_stack_approve(
    manual_stack: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    report, waiting = _tour_deciding(manual_stack, ["approve", "approve"], monkeypatch)
    assert waiting == [1, 1]
    assert report.passed, report.failures
    countersign = next(c for c in report.checks if c.component == "countersign")
    assert countersign.detail.endswith("verified by manual (stack approve)")


def test_manual_mode_refusal_fails_the_countersign_check(
    manual_stack: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    report, _ = _tour_deciding(manual_stack, ["refuse", "refuse"], monkeypatch)
    assert {c.component for c in report.failures} == {"countersign"}
    assert report.failures[0].detail.endswith("forget (refused: refused with stack refuse)")


def test_stack_approve_with_nothing_waiting_fails(
    manual_stack: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("STACK_SHOOTOUT_URL", manual_stack["shootout"])
    assert main(["--no-color", "approve", "0123456789ab"]) == 1


def test_every_stub_logs_json_lines_carrying_the_tour_trace_id(tmp_path: Path) -> None:
    """Each stub's stderr is JSON lines only, and the lines written while serving the tour
    carry the tour's trace id: Ledger's too, which gets it through the MCP `_meta`."""
    roles = ("tape", "ledger", "gatekeeper", "shootout")
    with stub_stack(log_dir=tmp_path) as urls, httpx.Client() as client:
        services = [c for c in probed() if c.key != "beacon"]
        assert run_smoke(HttpHealthProbe(urls, client), services, SystemClock(), 30, 0.2).passed
        result = run_tour(
            HttpAgentRunner(urls["shootout"], client),
            TourTask(),
            tracing=OtelTracing(),
            clock=SystemClock(),
        )
    assert result.report.passed, result.report.failures
    for role in roles:
        lines = [json.loads(line) for line in (tmp_path / f"{role}.log").read_text().splitlines()]
        assert lines, f"{role} logged nothing"
        assert all(line["service"] == role and "trace_id" in line for line in lines)
        traced = [line for line in lines if line["trace_id"] == result.trace_id]
        assert traced, f"{role} logged no line under the tour's trace {result.trace_id}"
        assert any(line["logger"].startswith("stack_stubs.") for line in traced)
