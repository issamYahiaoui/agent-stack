"""Run latency and tool error rate from Beacon's span metrics, and the tour's check on them."""

from agent_stack.adapters.fakes import FakeAgentRunner, FakeClock, FakeMetricStore, FakeTracing
from agent_stack.application.tour import run_tour
from agent_stack.domain.checks import Check
from agent_stack.domain.metrics import CHECK_NAME, AgentMetrics, metrics_check
from agent_stack.domain.tour import TourTask

TASK = TourTask()


def _metrics(runs: int = 2, tool_calls: int = 6, tool_errors: int = 0) -> AgentMetrics:
    return AgentMetrics("baseline", runs, 120.4, 243.0, tool_calls, tool_errors)


def test_the_check_reports_latency_and_tool_error_rate() -> None:
    check = metrics_check(_metrics(tool_errors=3), "baseline", expected_runs=2)
    assert check == Check(
        "beacon",
        CHECK_NAME,
        True,
        "invoke_agent baseline: 2 runs, p50 120 ms, p95 243 ms; tool error rate 50% over 6 calls",
    )


def test_tool_errors_do_not_fail_the_check_they_are_what_it_measures() -> None:
    assert metrics_check(_metrics(tool_errors=6), "baseline").passed


def test_fewer_runs_than_the_tour_made_fail() -> None:
    check = metrics_check(_metrics(runs=2), "baseline", expected_runs=4)
    assert not check.passed
    assert check.detail == "invoke_agent baseline: 2 of 4 runs counted"


def test_no_metrics_at_all_fail() -> None:
    assert (
        metrics_check(None, "pydantic-ai").detail == "invoke_agent pydantic-ai: 0 of 1 runs counted"
    )


def test_runs_without_tool_calls_fail() -> None:
    assert not metrics_check(_metrics(tool_calls=0), "baseline").passed


def test_error_rate_without_calls_is_zero() -> None:
    assert _metrics(tool_calls=0).tool_error_rate == 0.0


def _metric_check(result_checks: tuple[Check, ...]) -> Check:
    return next(c for c in result_checks if c.name == CHECK_NAME)


def test_the_tour_waits_until_beacon_has_written_the_metrics() -> None:
    clock, store = FakeClock(), FakeMetricStore(stored_after=4)
    result = run_tour(FakeAgentRunner(), TASK, tracing=FakeTracing(), clock=clock, metrics=store)
    assert _metric_check(result.report.checks).passed
    assert clock.t == 4.0
    assert store.polls == 6  # once before the runs, then until they are counted


class StaleMetrics:
    """Beacon still holds an earlier tour's two runs and never counts this one's."""

    def agent_metrics(self, harness: str) -> AgentMetrics:
        return _metrics(runs=2)


def test_metrics_left_over_from_an_earlier_tour_do_not_pass() -> None:
    clock = FakeClock()
    result = run_tour(
        FakeAgentRunner(),
        TASK,
        tracing=FakeTracing(),
        clock=clock,
        metrics=StaleMetrics(),
        metrics_wait_seconds=10,
    )
    check = _metric_check(result.report.checks)
    assert not check.passed
    assert check.detail == "invoke_agent baseline: 2 of 4 runs counted"
    assert clock.t >= 10


def test_without_a_metric_store_there_is_no_metrics_check() -> None:
    result = run_tour(FakeAgentRunner(), TASK, tracing=FakeTracing(), clock=FakeClock())
    assert all(c.name != CHECK_NAME for c in result.report.checks)
