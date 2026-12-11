"""What the use cases need from the outside world."""

from contextlib import AbstractContextManager
from typing import Protocol

from agent_stack.domain.approvals import PendingApproval
from agent_stack.domain.checks import Check
from agent_stack.domain.components import Component
from agent_stack.domain.evaluations import EvaluationResult
from agent_stack.domain.metrics import AgentMetrics
from agent_stack.domain.tour import TourTask
from agent_stack.domain.trajectory import Trajectory


class HealthProbe(Protocol):
    def check(self, component: Component) -> Check: ...


class AgentRunner(Protocol):
    def run(self, task: TourTask) -> Trajectory:
        """Run the task inside the current trace context."""
        ...


class TraceStore(Protocol):
    def span_names(self, trace_id: str) -> frozenset[str] | None:
        """Span names recorded for a trace, or None while the trace is not stored yet."""
        ...


class MetricStore(Protocol):
    def agent_metrics(self, harness: str) -> AgentMetrics | None:
        """Run latency and tool errors for a harness, or None while nothing is stored yet."""
        ...


class TrajectorySink(Protocol):
    def write(self, trajectory: Trajectory) -> str: ...


class Clock(Protocol):
    def now(self) -> float: ...
    def sleep(self, seconds: float) -> None: ...


class Tracing(Protocol):
    def root(self, name: str) -> AbstractContextManager[str]:
        """Open the root span of the tour; yields its trace id. Calls inside join it."""
        ...


class Approvals(Protocol):
    """Countersign's queue of destructive calls waiting for a person."""

    def pending(self) -> tuple[PendingApproval, ...]:
        """Calls waiting now. Raises ApprovalError when the queue cannot be read."""
        ...

    def decide(self, token: str, approve: bool) -> PendingApproval:
        """Approve or refuse the call whose token starts with `token`. Raises ApprovalError."""
        ...


class EvaluationStore(Protocol):
    def results(self, commit: str) -> tuple[EvaluationResult, ...]:
        """Trail's evaluation events for a commit, newest first; empty while none are stored."""
        ...
