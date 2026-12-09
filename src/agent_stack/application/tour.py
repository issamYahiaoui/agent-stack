"""End to end: send the tour request through the stack and check every component did its part."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from agent_stack.application.ports import AgentRunner, Clock, TraceStore, Tracing, TrajectorySink
from agent_stack.domain.checks import Check, Report
from agent_stack.domain.comparison import HarnessRun
from agent_stack.domain.tour import TourTask, check_replay, check_tour
from agent_stack.domain.trajectory import Trajectory

ROOT_SPAN = "stack tour"


@dataclass(frozen=True, slots=True)
class TourResult:
    report: Report
    trajectory: Trajectory | None
    trace_id: str


def run_tour(
    runner: AgentRunner,
    task: TourTask,
    *,
    tracing: Tracing,
    clock: Clock,
    traces: TraceStore | None = None,
    sink: TrajectorySink | None = None,
    trace_wait_seconds: float = 30.0,
) -> TourResult:
    trace_id = ""
    try:
        with tracing.root(ROOT_SPAN) as trace_id:
            first = runner.run(task)
            second = runner.run(task)
    except RuntimeError as error:
        failed = Check("shootout", "run completed", False, str(error))
        return TourResult(Report("tour", (failed,)), None, trace_id)

    checks = [*check_tour(first, task), check_replay(first, second)]
    if sink is not None:
        checks.append(Check("trail", "trajectory written for evaluation", True, sink.write(first)))
    if traces is not None:
        checks.append(
            _trace_check(
                traces,
                trace_id=trace_id,
                trajectory=first,
                task=task,
                clock=clock,
                wait_seconds=trace_wait_seconds,
            )
        )
    return TourResult(Report("tour", tuple(checks)), first, trace_id)


def compare_harnesses(
    runner: AgentRunner,
    task: TourTask,
    harnesses: Sequence[str],
    *,
    tracing: Tracing,
    clock: Clock,
    traces: TraceStore | None = None,
    sink: TrajectorySink | None = None,
    trace_wait_seconds: float = 30.0,
) -> tuple[HarnessRun, ...]:
    """The same tour task through each harness in turn, each run in its own trace."""
    return tuple(
        HarnessRun(
            harness,
            run_tour(
                runner,
                replace(task, harness=harness),
                tracing=tracing,
                clock=clock,
                traces=traces,
                sink=sink,
                trace_wait_seconds=trace_wait_seconds,
            ).report,
        )
        for harness in harnesses
    )


def expected_spans(trajectory: Trajectory, task: TourTask) -> frozenset[str]:
    return frozenset(
        {
            ROOT_SPAN,
            f"invoke_agent {trajectory.harness}",
            f"chat {trajectory.model}",
            f"execute_tool {task.memory_tool}",
            f"execute_tool {task.retriever_tool}",
        }
    )


def _trace_check(
    traces: TraceStore,
    *,
    trace_id: str,
    trajectory: Trajectory,
    task: TourTask,
    clock: Clock,
    wait_seconds: float,
) -> Check:
    expected = expected_spans(trajectory, task)
    deadline = clock.now() + wait_seconds
    seen: frozenset[str] = frozenset()
    while True:
        seen = traces.span_names(trace_id) or frozenset()
        if expected <= seen or clock.now() >= deadline:
            break
        clock.sleep(1.0)
    missing = sorted(expected - seen)
    detail = (
        f"trace {trace_id}: {len(seen)} span names, GenAI spans present"
        if not missing
        else f"trace {trace_id}: missing {', '.join(missing)}"
    )
    return Check("beacon", "trace visible in Beacon", not missing, detail)
