"""The spans the stubs send are what Beacon's span metrics count, and what the dashboard reads."""

import json
from pathlib import Path

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from stack_stubs.telemetry import mark_error

ROOT = Path(__file__).parents[2]


def _prometheus_panels() -> dict[str, list[str]]:
    dashboard = json.loads((ROOT / "ops" / "grafana" / "agent-stack.json").read_text())
    return {
        p["title"]: [t["expr"] for t in p["targets"]]
        for p in dashboard["panels"]
        if p.get("datasource", {}).get("uid") == "prometheus"
    }


def test_the_dashboard_shows_p50_and_p95_agent_latency() -> None:
    latency = next(e for t, e in _prometheus_panels().items() if "latency" in t)
    assert [e.split(",")[0] for e in latency] == [
        "histogram_quantile(0.5",
        "histogram_quantile(0.95",
    ]
    for expr in latency:
        assert 'traces_spanmetrics_latency_bucket{span_name=~"invoke_agent .*"}' in expr
        assert "by (le, span_name)" in expr


def test_the_dashboard_shows_the_tool_error_rate() -> None:
    errors = next(e for t, e in _prometheus_panels().items() if "error rate" in t)
    rate = errors[0]
    assert rate.count('traces_spanmetrics_calls_total{span_name=~"execute_tool .*"') == 2
    assert 'status_code="STATUS_CODE_ERROR"' in rate
    assert "or vector(0)" in rate, "no failed call must read as 0%, not as no data"


def test_a_failed_tool_call_is_an_error_span_with_its_type() -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    with provider.get_tracer("test").start_as_current_span("execute_tool forget") as span:
        mark_error(span, TimeoutError("ledger did not answer"))
    (finished,) = exporter.get_finished_spans()
    assert finished.status.status_code is StatusCode.ERROR
    assert finished.status.description == "ledger did not answer"
    assert finished.attributes is not None
    assert finished.attributes["error.type"] == "TimeoutError"
