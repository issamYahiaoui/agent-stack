"""Agent metrics as Beacon derives them from the spans: run latency and tool error rate."""

from dataclasses import dataclass

from agent_stack.domain.checks import Check

CHECK_NAME = "metrics in Beacon"


@dataclass(frozen=True, slots=True)
class AgentMetrics:
    """What Beacon's span metrics say about one harness, counted since Beacon started."""

    harness: str
    runs: int
    """`invoke_agent` spans counted."""
    p50_ms: float
    p95_ms: float
    tool_calls: int
    """`execute_tool` spans counted, across every harness."""
    tool_errors: int

    @property
    def tool_error_rate(self) -> float:
        return self.tool_errors / self.tool_calls if self.tool_calls else 0.0


def metrics_check(metrics: AgentMetrics | None, harness: str, expected_runs: int = 1) -> Check:
    """Passes when Beacon has counted `expected_runs` runs of this harness and its tool calls.

    The counts are cumulative, so the caller adds the runs it just made to what Beacon had
    counted before; numbers left over from an earlier tour do not pass.
    """
    runs = metrics.runs if metrics else 0
    if metrics is None or runs < expected_runs:
        return Check(
            "beacon",
            CHECK_NAME,
            False,
            f"invoke_agent {harness}: {runs} of {expected_runs} runs counted",
        )
    if metrics.tool_calls == 0:
        return Check("beacon", CHECK_NAME, False, "no execute_tool metrics yet")
    detail = (
        f"invoke_agent {harness}: {metrics.runs} runs, p50 {metrics.p50_ms:.0f} ms, "
        f"p95 {metrics.p95_ms:.0f} ms; tool error rate {metrics.tool_error_rate:.0%} "
        f"over {metrics.tool_calls} calls"
    )
    return Check("beacon", CHECK_NAME, True, detail)
