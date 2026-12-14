"""HTTP adapters: health probes, the Shootout runner, and Beacon's traces, metrics, evaluations."""

import json
import logging
import math

import httpx
from pydantic import BaseModel, Field, ValidationError

from agent_stack.adapters.contracts import (
    ApprovalDecision,
    ApprovalResult,
    ApprovalsResponse,
    RunRequest,
    TrajectoryModel,
)
from agent_stack.adapters.tracing import current_headers
from agent_stack.domain.approvals import ApprovalError, PendingApproval
from agent_stack.domain.checks import Check
from agent_stack.domain.components import Component
from agent_stack.domain.evaluations import EvaluationResult
from agent_stack.domain.metrics import AgentMetrics
from agent_stack.domain.tour import TourTask
from agent_stack.domain.trajectory import Trajectory

log = logging.getLogger(__name__)


class HttpHealthProbe:
    def __init__(self, base_urls: dict[str, str], client: httpx.Client) -> None:
        self._base_urls = base_urls
        self._client = client

    def check(self, component: Component) -> Check:
        base = self._base_urls.get(component.key)
        if base is None or component.health_path is None:
            return Check(component.key, "healthy", False, "no URL configured")
        url = base.rstrip("/") + component.health_path
        try:
            response = self._client.get(url, timeout=3.0)
        except httpx.HTTPError as error:
            return Check(component.key, "healthy", False, f"{url}: {type(error).__name__}")
        ok = response.status_code == 200
        return Check(component.key, "healthy", ok, f"{url} -> {response.status_code}")


class HttpAgentRunner:
    def __init__(self, base_url: str, client: httpx.Client, timeout_seconds: float = 60.0) -> None:
        self._url = base_url.rstrip("/") + "/runs"
        self._client = client
        self._timeout = timeout_seconds

    def run(self, task: TourTask) -> Trajectory:
        """One run; logs its outcome inside the caller's trace, so the line links to it."""
        try:
            trajectory = self._run(task)
        except RuntimeError as error:
            log.error(
                "agent run failed", extra={"fields": {"harness": task.harness, "error": str(error)}}
            )
            raise
        fields = {
            "harness": trajectory.harness,
            "run_id": trajectory.run_id,
            "steps": len(trajectory.steps),
            "stop_reason": trajectory.stop_reason,
            "duration_ms": trajectory.duration_ms,
        }
        log.info("agent run finished", extra={"fields": fields})
        return trajectory

    def _run(self, task: TourTask) -> Trajectory:
        body = RunRequest(
            task_id=task.task_id,
            harness=task.harness,
            prompt=task.prompt,
            context_budget=task.context_budget,
        )
        try:
            response = self._client.post(
                self._url, json=body.model_dump(), timeout=self._timeout, headers=current_headers()
            )
            response.raise_for_status()
            return TrajectoryModel.model_validate_json(response.content).to_domain()
        except httpx.HTTPStatusError as error:
            reason = error.response.text.strip()[:300]
            raise RuntimeError(
                f"{self._url}: HTTP {error.response.status_code}: {reason}"
            ) from error
        except httpx.HTTPError as error:
            raise RuntimeError(f"{self._url}: {error}") from error
        except ValidationError as error:
            raise RuntimeError(
                f"{self._url} broke contract C1: {error.error_count()} "
                f"error(s), first: {error.errors()[0]['msg']}"
            ) from error


class HttpApprovals:
    """Countersign's approval queue, served by Shootout at /approvals."""

    def __init__(self, base_url: str, client: httpx.Client) -> None:
        self._url = base_url.rstrip("/") + "/approvals"
        self._client = client

    def pending(self) -> tuple[PendingApproval, ...]:
        try:
            response = self._client.get(self._url, timeout=5.0)
            response.raise_for_status()
            body = ApprovalsResponse.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as error:
            raise ApprovalError(f"{self._url}: {error}") from error
        return tuple(PendingApproval(p.token, p.tool, p.arguments, p.seq) for p in body.pending)

    def decide(self, token: str, approve: bool) -> PendingApproval:
        url = f"{self._url}/{token}"
        body = ApprovalDecision(approve=approve).model_dump()
        try:
            response = self._client.post(url, json=body, timeout=5.0)
        except httpx.HTTPError as error:
            raise ApprovalError(f"{url}: {type(error).__name__}") from error
        if response.status_code != 200:
            raise ApprovalError(f"{url} -> {response.status_code}: {_detail(response)}")
        try:
            decided = ApprovalResult.model_validate_json(response.content)
        except ValidationError as error:
            raise ApprovalError(
                f"{url}: unexpected response, {error.error_count()} error(s)"
            ) from error
        return PendingApproval(decided.token, decided.tool, decided.arguments, decided.seq)


def _detail(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None
    return str(detail) if detail else response.text[:200]


class TempoTraceStore:
    """Reads a trace back from the Tempo inside Beacon (grafana/otel-lgtm)."""

    def __init__(self, base_url: str, client: httpx.Client) -> None:
        self._base = base_url.rstrip("/")
        self._client = client

    def span_names(self, trace_id: str) -> frozenset[str] | None:
        try:
            response = self._client.get(f"{self._base}/api/v2/traces/{trace_id}", timeout=5.0)
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        try:
            names = TempoTrace.model_validate_json(response.content).span_names()
        except ValidationError:
            return None
        return names or None


class _Span(BaseModel):
    name: str


class _Scope(BaseModel):
    spans: list[_Span] = Field(default_factory=list[_Span])


class _Resource(BaseModel):
    scope_spans: list[_Scope] = Field(default_factory=list[_Scope], alias="scopeSpans")


class _Trace(BaseModel):
    resource_spans: list[_Resource] = Field(default_factory=list[_Resource], alias="resourceSpans")


class TempoTrace(BaseModel):
    """The part of Tempo's /api/v2/traces response the check reads."""

    trace: _Trace = Field(default_factory=_Trace)

    def span_names(self) -> frozenset[str]:
        return frozenset(
            span.name
            for resource in self.trace.resource_spans
            for scope in resource.scope_spans
            for span in scope.spans
        )


class LokiEvaluationStore:
    """Trail's `gen_ai.evaluation.result` events, read from Loki through Beacon's Grafana.

    Loki keeps OTLP log attributes as structured metadata, with dots turned into underscores.
    """

    def __init__(self, beacon_url: str, client: httpx.Client, since: str = "24h") -> None:
        self._url = (
            beacon_url.rstrip("/") + "/api/datasources/proxy/uid/loki/loki/api/v1/query_range"
        )
        self._client = client
        self._since = since

    def results(self, commit: str) -> tuple[EvaluationResult, ...]:
        query = (
            '{service_name="trail"} | gen_ai_evaluation_name != "" '
            f"| vcs_ref_head_revision = {json.dumps(commit)}"
        )
        params = {"query": query, "since": self._since, "limit": "1000", "direction": "backward"}
        try:
            response = self._client.get(self._url, params=params, timeout=5.0)
        except httpx.HTTPError:
            return ()
        if response.status_code != 200:
            return ()
        try:
            streams = LokiStreams.model_validate_json(response.content).data.result
        except ValidationError:
            return ()
        return _latest_run(streams)


def _latest_run(streams: "list[_LokiStream]") -> tuple[EvaluationResult, ...]:
    """Only the events of the newest Trail run: a commit can be evaluated more than once."""
    if not streams:
        return ()
    newest = max(streams, key=lambda s: s.newest()).stream.service_instance_id
    return tuple(
        s.stream.to_domain()
        for s in sorted(streams, key=lambda s: s.newest(), reverse=True)
        if s.stream.service_instance_id == newest
    )


class _LokiLabels(BaseModel):
    gen_ai_evaluation_name: str
    gen_ai_evaluation_score_value: float
    gen_ai_evaluation_score_label: str = ""
    vcs_ref_head_revision: str = "unknown"
    service_instance_id: str = ""

    def to_domain(self) -> EvaluationResult:
        return EvaluationResult(
            name=self.gen_ai_evaluation_name,
            score=self.gen_ai_evaluation_score_value,
            label=self.gen_ai_evaluation_score_label,
            commit=self.vcs_ref_head_revision,
        )


class _LokiStream(BaseModel):
    stream: _LokiLabels
    values: list[tuple[str, str]] = Field(default_factory=list[tuple[str, str]])

    def newest(self) -> int:
        return max((int(ts) for ts, _ in self.values), default=0)


class _LokiData(BaseModel):
    result: list[_LokiStream] = Field(default_factory=list[_LokiStream])


class LokiStreams(BaseModel):
    """The part of Loki's query_range response for a log query that the check reads."""

    data: _LokiData = Field(default_factory=_LokiData)


_CALLS = "traces_spanmetrics_calls_total"
_TOOLS = 'span_name=~"execute_tool .*"'
_ERROR = 'status_code="STATUS_CODE_ERROR"'


class PrometheusMetricStore:
    """Span metrics that Beacon's Tempo writes to Prometheus, read through Beacon's Grafana.

    Tempo counts every span as `traces_spanmetrics_calls_total` and times it in
    `traces_spanmetrics_latency_bucket`, labelled with `span_name` and `status_code`. The values
    are cumulative since Beacon started, so the quantiles cover every run it has seen.
    """

    def __init__(self, beacon_url: str, client: httpx.Client) -> None:
        self._url = beacon_url.rstrip("/") + "/api/datasources/proxy/uid/prometheus/api/v1/query"
        self._client = client

    def agent_metrics(self, harness: str) -> AgentMetrics | None:
        agent = f"span_name={json.dumps(f'invoke_agent {harness}')}"
        runs = self._value(f"sum({_CALLS}{{{agent}}})")
        if not runs:
            return None
        latency = f"sum by (le) (traces_spanmetrics_latency_bucket{{{agent}}})"
        return AgentMetrics(
            harness=harness,
            runs=round(runs),
            p50_ms=(self._value(f"histogram_quantile(0.5, {latency})") or 0.0) * 1000,
            p95_ms=(self._value(f"histogram_quantile(0.95, {latency})") or 0.0) * 1000,
            tool_calls=round(self._value(f"sum({_CALLS}{{{_TOOLS}}})") or 0),
            tool_errors=round(self._value(f"sum({_CALLS}{{{_TOOLS}, {_ERROR}}})") or 0),
        )

    def _value(self, query: str) -> float | None:
        """The single value of an instant query; None when it is empty or cannot be read."""
        try:
            response = self._client.get(self._url, params={"query": query}, timeout=5.0)
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        try:
            return PrometheusVector.model_validate_json(response.content).first()
        except ValidationError:
            return None


class _Sample(BaseModel):
    value: tuple[float, str]


class _VectorData(BaseModel):
    result: list[_Sample] = Field(default_factory=list[_Sample])


class PrometheusVector(BaseModel):
    """The part of Prometheus's instant query response the metric store reads."""

    data: _VectorData = Field(default_factory=_VectorData)

    def first(self) -> float | None:
        if not self.data.result:
            return None
        value = float(self.data.result[0].value[1])
        return None if math.isnan(value) else value  # NaN: a quantile with no observations
