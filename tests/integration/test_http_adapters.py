import json

import httpx
import pytest

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.adapters.fakes import tour_trajectory
from agent_stack.adapters.http import (
    HttpAgentRunner,
    HttpHealthProbe,
    LokiEvaluationStore,
    PrometheusMetricStore,
    TempoTraceStore,
)
from agent_stack.adapters.tracing import OtelTracing
from agent_stack.domain.components import by_key
from agent_stack.domain.tour import TourTask

TASK = TourTask()


def _client(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(transport=handler)


def test_probe_reports_status_and_url() -> None:
    client = _client(httpx.MockTransport(lambda r: httpx.Response(503)))
    check = HttpHealthProbe({"tape": "http://tape:8080/"}, client).check(by_key("tape"))
    assert not check.passed
    assert check.detail == "http://tape:8080/healthz -> 503"


def test_probe_without_a_url_fails() -> None:
    client = _client(httpx.MockTransport(lambda r: httpx.Response(200)))
    assert not HttpHealthProbe({}, client).check(by_key("tape")).passed


def test_probe_turns_connection_errors_into_a_failed_check() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    check = HttpHealthProbe({"tape": "http://x"}, _client(httpx.MockTransport(refuse))).check(
        by_key("tape")
    )
    assert "ConnectError" in check.detail


def test_runner_posts_the_task_with_trace_context_and_parses_c1() -> None:
    seen: list[httpx.Request] = []
    body = TrajectoryModel.from_domain(tour_trajectory(TASK, "r1")).model_dump_json()

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=body)

    runner = HttpAgentRunner("http://shootout:8000", _client(httpx.MockTransport(handler)))
    with OtelTracing().root("test") as trace_id:
        trajectory = runner.run(TASK)
    assert trajectory.calls("recall")
    assert json.loads(seen[0].content)["context_budget"] == TASK.context_budget
    assert trace_id in seen[0].headers["traceparent"]


def test_runner_rejects_a_response_that_breaks_c1() -> None:
    bad = httpx.MockTransport(lambda r: httpx.Response(200, json={"schema_version": "2"}))
    runner = HttpAgentRunner("http://shootout:8000", _client(bad))
    with pytest.raises(RuntimeError, match="broke contract C1"):
        runner.run(TASK)


def test_runner_reports_http_errors() -> None:
    runner = HttpAgentRunner(
        "http://s", _client(httpx.MockTransport(lambda r: httpx.Response(502)))
    )
    with pytest.raises(RuntimeError, match="502"):
        runner.run(TASK)


def test_tempo_store_reads_span_names() -> None:
    trace = {
        "trace": {
            "resourceSpans": [
                {"scopeSpans": [{"spans": [{"name": "invoke_agent baseline"}, {"name": "chat m"}]}]}
            ]
        }
    }
    store = TempoTraceStore(
        "http://beacon:3200",
        _client(httpx.MockTransport(lambda r: httpx.Response(200, json=trace))),
    )
    assert store.span_names("abc") == {"invoke_agent baseline", "chat m"}


@pytest.mark.parametrize(
    "response",
    [httpx.Response(404), httpx.Response(200, json={"trace": {}}), httpx.Response(200, text="x")],
)
def test_tempo_store_returns_none_until_the_trace_exists(response: httpx.Response) -> None:
    store = TempoTraceStore("http://b", _client(httpx.MockTransport(lambda r: response)))
    assert store.span_names("abc") is None


def _loki_stream(name: str, label: str, instance: str, ts: int) -> dict[str, object]:
    return {
        "stream": {
            "gen_ai_evaluation_name": name,
            "gen_ai_evaluation_score_value": "1" if label == "pass" else "0",
            "gen_ai_evaluation_score_label": label,
            "vcs_ref_head_revision": "abc123",
            "service_instance_id": instance,
            "service_name": "trail",
        },
        "values": [[str(ts), f"{name}: {label}"]],
    }


def test_loki_store_reads_the_newest_trail_run_for_the_commit() -> None:
    seen: list[httpx.Request] = []
    body = {
        "status": "success",
        "data": {
            "resultType": "streams",
            "result": [
                _loki_stream("completed", "fail", "old-run", 100),
                _loki_stream("completed", "pass", "new-run", 300),
                _loki_stream("cited", "pass", "new-run", 200),
            ],
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=body)

    store = LokiEvaluationStore("http://beacon:3000/", _client(httpx.MockTransport(handler)))
    results = store.results("abc123")
    assert [(r.name, r.score, r.label, r.commit) for r in results] == [
        ("completed", 1.0, "pass", "abc123"),
        ("cited", 1.0, "pass", "abc123"),
    ]
    url = seen[0].url
    assert url.path == "/api/datasources/proxy/uid/loki/loki/api/v1/query_range"
    assert url.params["query"] == (
        '{service_name="trail"} | gen_ai_evaluation_name != "" | vcs_ref_head_revision = "abc123"'
    )


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(502),
        httpx.Response(200, json={"data": {"result": [{"stream": {}}]}}),
        httpx.Response(200, json={"data": {"result": []}}),
    ],
)
def test_loki_store_returns_nothing_until_the_events_are_readable(
    response: httpx.Response,
) -> None:
    store = LokiEvaluationStore(
        "http://beacon:3000", _client(httpx.MockTransport(lambda r: response))
    )
    assert store.results("abc123") == ()


def test_loki_store_turns_connection_errors_into_nothing_yet() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    store = LokiEvaluationStore("http://beacon:3000", _client(httpx.MockTransport(refuse)))
    assert store.results("abc123") == ()


def _vector(value: str | None) -> dict[str, object]:
    result: list[object] = [] if value is None else [{"metric": {}, "value": [1796983713.3, value]}]
    return {"status": "success", "data": {"resultType": "vector", "result": result}}


def _prometheus(answers: dict[str, str | None]) -> tuple[PrometheusMetricStore, list[str]]:
    """A store whose instant queries are answered by the first key found in the query."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/datasources/proxy/uid/prometheus/api/v1/query"
        query = request.url.params["query"]
        seen.append(query)
        return httpx.Response(200, json=_vector(next(v for k, v in answers.items() if k in query)))

    return PrometheusMetricStore("http://beacon:3000/", _client(httpx.MockTransport(handler))), seen


def test_prometheus_store_reads_latency_and_tool_errors_from_span_metrics() -> None:
    store, seen = _prometheus(
        {
            "histogram_quantile(0.5,": "0.128",
            "histogram_quantile(0.95,": "0.243",
            "STATUS_CODE_ERROR": "1",
            'execute_tool .*"})': "12",
            "invoke_agent": "4",
        }
    )
    metrics = store.agent_metrics("pydantic-ai")
    assert metrics is not None
    assert (metrics.runs, metrics.tool_calls, metrics.tool_errors) == (4, 12, 1)
    assert (round(metrics.p50_ms), round(metrics.p95_ms)) == (128, 243)
    assert seen[0] == 'sum(traces_spanmetrics_calls_total{span_name="invoke_agent pydantic-ai"})'
    assert seen[1] == (
        "histogram_quantile(0.5, sum by (le) "
        '(traces_spanmetrics_latency_bucket{span_name="invoke_agent pydantic-ai"}))'
    )


def test_prometheus_store_counts_no_errors_when_no_span_failed() -> None:
    store, _ = _prometheus(
        {"histogram_quantile": "NaN", "STATUS_CODE_ERROR": None, "execute_tool": "6", "": "2"}
    )
    metrics = store.agent_metrics("baseline")
    assert metrics is not None
    assert (metrics.tool_errors, metrics.p50_ms) == (0, 0.0)


@pytest.mark.parametrize(
    "response",
    [httpx.Response(502), httpx.Response(200, json=_vector(None)), httpx.Response(200, text="x")],
)
def test_prometheus_store_returns_none_until_runs_are_counted(response: httpx.Response) -> None:
    store = PrometheusMetricStore("http://b", _client(httpx.MockTransport(lambda r: response)))
    assert store.agent_metrics("baseline") is None


def test_prometheus_store_turns_connection_errors_into_nothing_yet() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    store = PrometheusMetricStore("http://b", _client(httpx.MockTransport(refuse)))
    assert store.agent_metrics("baseline") is None
