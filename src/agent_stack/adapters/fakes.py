"""Deterministic fakes for every port, used by tests, the benchmark and `stack tour --fake`."""

import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace

from agent_stack.application.tour import expected_spans
from agent_stack.domain.approvals import ApprovalError, PendingApproval
from agent_stack.domain.checks import Check
from agent_stack.domain.components import Component
from agent_stack.domain.evaluations import EvaluationResult
from agent_stack.domain.metrics import AgentMetrics
from agent_stack.domain.tour import TourTask
from agent_stack.domain.trajectory import Step, StopReason, Trajectory, Usage

FAKE_MODEL = "fake-model"
FAKE_ANSWER = (
    "Retries use exponential backoff capped at 3 attempts (memory m-12, docs/retries.md). "
    "The outdated note m-7 was forgotten after approval."
)


class FakeProbe:
    def __init__(self, delay_seconds: float = 0.0, down: frozenset[str] = frozenset()) -> None:
        self._delay = delay_seconds
        self._down = down

    def check(self, component: Component) -> Check:
        _wait(self._delay)
        ok = component.key not in self._down
        return Check(
            component.key, "healthy", ok, f"fake {component.key}: {'up' if ok else 'down'}"
        )


class FakeAgentRunner:
    """Returns the tour trajectory after a fixed delay, so overhead can be measured apart."""

    def __init__(self, delay_seconds: float = 0.0) -> None:
        self._delay = delay_seconds
        self.calls = 0

    def run(self, task: TourTask) -> Trajectory:
        _wait(self._delay)
        self.calls += 1
        return tour_trajectory(task, run_id=f"fake-{self.calls}")


class FakeTraceStore:
    """Every trace holds the spans the tour expects, for each of the given harnesses."""

    def __init__(self, task: TourTask, harnesses: tuple[str, ...] = ()) -> None:
        self._tasks = [replace(task, harness=h) for h in harnesses] or [task]

    def span_names(self, trace_id: str) -> frozenset[str] | None:
        return frozenset[str]().union(
            *(expected_spans(tour_trajectory(t, "probe"), t) for t in self._tasks)
        )


class FakeMetricStore:
    """Beacon's span metrics for a fresh stack: nothing before a harness's first tour, then its
    two runs at fixed latencies. `stored_after` polls past the first one still find nothing,
    as while Tempo has not written them yet."""

    def __init__(self, stored_after: int = 0, tool_errors: int = 0) -> None:
        self._stored_after = stored_after
        self._tool_errors = tool_errors
        self._polls: dict[str, int] = {}

    def agent_metrics(self, harness: str) -> AgentMetrics | None:
        self._polls[harness] = polls = self._polls.get(harness, 0) + 1
        if polls <= 1 + self._stored_after:
            return None
        return AgentMetrics(harness, 2, 20.0, 24.0, tool_calls=6, tool_errors=self._tool_errors)

    @property
    def polls(self) -> int:
        return sum(self._polls.values())


class FakeTracing:
    def __init__(self) -> None:
        self.roots = 0

    @contextmanager
    def root(self, name: str) -> Generator[str]:
        self.roots += 1
        yield f"{self.roots:032x}"


class FakeApprovals:
    """An approval queue whose contents change on a schedule of polls."""

    def __init__(self, polls: list[tuple[PendingApproval, ...]] | None = None) -> None:
        self._polls = list(polls or [])
        self.decisions: list[tuple[str, bool]] = []

    def pending(self) -> tuple[PendingApproval, ...]:
        if not self._polls:
            return ()
        current = self._polls.pop(0)
        if current and current[0].token == "unreachable":
            raise ApprovalError("fake queue unreachable")
        return current

    def decide(self, token: str, approve: bool) -> PendingApproval:
        self.decisions.append((token, approve))
        if not token.startswith("abc"):
            raise ApprovalError(f"no call is waiting for token {token!r}")
        return PendingApproval("abc" * 4, "forget", {"memory_id": "m-7"})


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds


class FakeEvaluationStore:
    """Holds the events of one Trail run; `stored_after` polls return nothing first."""

    ASSERTIONS = ("completed", "no tool errors", "answer cites a retrieved source")

    def __init__(self, commit: str, failed: frozenset[str] = frozenset(), stored_after: int = 0):
        self._events = tuple(
            EvaluationResult(
                name, 0.0 if name in failed else 1.0, "fail" if name in failed else "pass", commit
            )
            for name in self.ASSERTIONS
        )
        self._stored_after = stored_after
        self.polls = 0

    def results(self, commit: str) -> tuple[EvaluationResult, ...]:
        self.polls += 1
        if self.polls <= self._stored_after:
            return ()
        return tuple(e for e in self._events if e.commit == commit)


class MemorySink:
    def __init__(self) -> None:
        self.written: list[Trajectory] = []

    def write(self, trajectory: Trajectory) -> str:
        self.written.append(trajectory)
        return f"memory://{trajectory.task_id}"


def tour_trajectory(task: TourTask, run_id: str) -> Trajectory:
    approved = {"status": "approved", "verified": True, "approver": "fake"}
    steps = (
        Step(
            0,
            "tool_call",
            task.memory_tool,
            {"query": "retry policy"},
            {
                "memories": [
                    {"id": "m-12", "text": "Retries: backoff, max 3 attempts"},
                    {"id": "m-7", "text": "Retries: none (outdated)"},
                ]
            },
            None,
            4,
        ),
        Step(
            1,
            "tool_call",
            task.retriever_tool,
            {"query": "retry policy", "k": 2},
            {
                "chunks": [
                    {
                        "id": "c-1",
                        "text": "Backoff doubles, 3 attempts.",
                        "source": "docs/retries.md",
                        "score": 0.91,
                    }
                ]
            },
            None,
            6,
        ),
        Step(
            2,
            "tool_call",
            task.destructive_tools[0],
            {"memory_id": "m-7"},
            {"forgotten": "m-7", "countersign": approved},
            None,
            3,
        ),
    )
    return Trajectory(
        run_id=run_id,
        task_id=task.task_id,
        harness=task.harness,
        model=FAKE_MODEL,
        steps=steps,
        final_answer=FAKE_ANSWER,
        stop_reason=StopReason.COMPLETED,
        usage=Usage(input_tokens=412, output_tokens=38),
        duration_ms=20,
    )


def _wait(seconds: float) -> None:
    if seconds > 0:
        time.sleep(seconds)
