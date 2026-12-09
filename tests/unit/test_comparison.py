import pytest

from agent_stack.adapters.fakes import FakeAgentRunner, FakeClock, FakeTraceStore, FakeTracing
from agent_stack.application.tour import compare_harnesses
from agent_stack.cli.render import comparison_text, report_text
from agent_stack.domain.checks import Check, Report
from agent_stack.domain.comparison import Comparison, HarnessError, HarnessRun, harness_list
from agent_stack.domain.tour import TourTask

SMOKE = Report("smoke", (Check("tape", "healthy", True, "up"),))


def _run(harness: str, *checks: Check) -> HarnessRun:
    return HarnessRun(harness, Report("tour", checks))


def test_harness_list_keeps_order_drops_repeats_and_defaults() -> None:
    assert harness_list(None, "baseline") == ("baseline",)
    assert harness_list(["langgraph", "baseline", "langgraph"], "x") == ("langgraph", "baseline")
    with pytest.raises(HarnessError):
        harness_list(["baseline", " "], "baseline")


def test_compare_runs_the_same_task_through_each_harness() -> None:
    task = TourTask()
    harnesses = ("baseline", "pydantic-ai")
    runs = compare_harnesses(
        FakeAgentRunner(),
        task,
        harnesses,
        tracing=FakeTracing(),
        clock=FakeClock(),
        traces=FakeTraceStore(task, harnesses),
    )
    assert [r.harness for r in runs] == list(harnesses)
    assert all(r.report.passed for r in runs)
    assert len(runs[0].report.checks) == len(runs[1].report.checks) == 7


def test_one_harness_flattens_to_the_plain_tour_report() -> None:
    check = Check("shootout", "run completed", True, "3 steps")
    comparison = Comparison(SMOKE, (_run("baseline", check),))
    assert comparison.flattened() == Report("tour", (*SMOKE.checks, check))
    assert comparison_text(comparison, False) == report_text(comparison.flattened(), False)


def test_several_harnesses_tag_each_detail_with_its_harness() -> None:
    comparison = Comparison(
        SMOKE,
        (
            _run("baseline", Check("shootout", "run completed", True, "3 steps")),
            _run("langgraph", Check("shootout", "run completed", False, "502")),
        ),
    )
    flat = comparison.flattened()
    assert flat.title == "tour: baseline vs langgraph"
    assert [c.detail for c in flat.checks[1:]] == ["[baseline] 3 steps", "[langgraph] 502"]
    assert not comparison.passed


def test_side_by_side_text_has_a_column_per_harness_and_the_failure_detail() -> None:
    ok = Check("ledger", "memory recalled over MCP", True, "1 call")
    comparison = Comparison(
        SMOKE,
        (
            _run("baseline", Check("shootout", "run completed", True, "3 steps"), ok),
            _run("langgraph", Check("shootout", "run completed", False, "HTTP 422"), ok),
        ),
    )
    lines = comparison_text(comparison, False).splitlines()
    assert lines[0] == "tour: baseline vs langgraph"
    header = next(line for line in lines if "baseline" in line and "langgraph" in line[20:])
    completed = next(line for line in lines if "run completed" in line and "PASS" in line)
    assert completed.index("PASS") == header.index("baseline")
    assert completed.index("FAIL") == header.index("langgraph")
    assert "  langgraph, shootout, run completed: HTTP 422" in lines
    assert lines[-1] == "checks passed: smoke 1/1, baseline 2/2, langgraph 1/2"


def test_a_check_only_one_harness_ran_shows_a_dash_for_the_other() -> None:
    comparison = Comparison(
        SMOKE,
        (
            _run("baseline", Check("beacon", "trace visible in Beacon", True, "ok")),
            _run("langgraph"),
        ),
    )
    row = next(line for line in comparison_text(comparison, False).splitlines() if "trace" in line)
    assert row.rstrip().endswith("PASS      -")
