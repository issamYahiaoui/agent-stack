from agent_stack.adapters.fakes import (
    FakeAgentRunner,
    FakeClock,
    FakeProbe,
    FakeTraceStore,
    FakeTracing,
    MemorySink,
)
from agent_stack.application.smoke import run_smoke
from agent_stack.application.tour import ROOT_SPAN, expected_spans, run_tour
from agent_stack.domain.checks import Check
from agent_stack.domain.components import Component, probed
from agent_stack.domain.tour import TourTask
from agent_stack.domain.trajectory import Trajectory

TASK = TourTask()


class FlakyProbe(FakeProbe):
    """Down for the first `failures` rounds, then up."""

    def __init__(self, failures: int) -> None:
        super().__init__()
        self.rounds: dict[str, int] = {}
        self.failures = failures

    def check(self, component: Component) -> Check:
        seen = self.rounds[component.key] = self.rounds.get(component.key, 0) + 1
        if seen > self.failures:
            return super().check(component)
        return Check(component.key, "healthy", False, "starting")


def test_smoke_waits_for_slow_services() -> None:
    clock = FakeClock()
    report = run_smoke(FlakyProbe(failures=3), probed(), clock, wait_seconds=10)
    assert report.passed
    assert clock.t == 3.0


def test_smoke_gives_up_at_the_deadline() -> None:
    report = run_smoke(FakeProbe(down=frozenset({"ledger"})), probed(), FakeClock(), 5)
    assert not report.passed
    assert [c.component for c in report.failures] == ["ledger"]


def test_tour_with_fakes_passes_and_writes_the_trajectory() -> None:
    sink, tracing = MemorySink(), FakeTracing()
    result = run_tour(
        FakeAgentRunner(),
        TASK,
        tracing=tracing,
        clock=FakeClock(),
        traces=FakeTraceStore(TASK),
        sink=sink,
    )
    assert result.report.passed, result.report.failures
    assert len(sink.written) == 1
    assert tracing.roots == 1


class BrokenRunner:
    def run(self, task: TourTask) -> Trajectory:
        raise RuntimeError("connection refused")


def test_a_runner_failure_is_reported_not_raised() -> None:
    result = run_tour(BrokenRunner(), TASK, tracing=FakeTracing(), clock=FakeClock())
    assert not result.report.passed
    assert "connection refused" in result.report.checks[0].detail


class EmptyTraces:
    def span_names(self, trace_id: str) -> frozenset[str] | None:
        return None


def test_a_trace_that_never_arrives_fails_beacon_after_waiting() -> None:
    clock = FakeClock()
    result = run_tour(
        FakeAgentRunner(),
        TASK,
        tracing=FakeTracing(),
        clock=clock,
        traces=EmptyTraces(),
        trace_wait_seconds=5,
    )
    beacon = [c for c in result.report.checks if c.component == "beacon"]
    assert not beacon[0].passed
    assert clock.t >= 5


def test_expected_spans_follow_the_genai_naming() -> None:
    result = run_tour(FakeAgentRunner(), TASK, tracing=FakeTracing(), clock=FakeClock())
    assert result.trajectory is not None
    assert expected_spans(result.trajectory, TASK) == {
        ROOT_SPAN,
        "invoke_agent baseline",
        "chat fake-model",
        "execute_tool recall",
        "execute_tool retrieve",
    }
