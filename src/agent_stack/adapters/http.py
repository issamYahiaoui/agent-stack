"""HTTP adapters: health probes, the Shootout runner and the Beacon trace store."""

import httpx
from pydantic import BaseModel, Field, ValidationError

from agent_stack.adapters.contracts import RunRequest, TrajectoryModel
from agent_stack.adapters.tracing import current_headers
from agent_stack.domain.checks import Check
from agent_stack.domain.components import Component
from agent_stack.domain.tour import TourTask
from agent_stack.domain.trajectory import Trajectory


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
    def __init__(self, base_url: str, client: httpx.Client) -> None:
        self._url = base_url.rstrip("/") + "/runs"
        self._client = client

    def run(self, task: TourTask) -> Trajectory:
        body = RunRequest(
            task_id=task.task_id,
            harness=task.harness,
            prompt=task.prompt,
            context_budget=task.context_budget,
        )
        try:
            response = self._client.post(
                self._url, json=body.model_dump(), timeout=60.0, headers=current_headers()
            )
            response.raise_for_status()
            return TrajectoryModel.model_validate_json(response.content).to_domain()
        except httpx.HTTPError as error:
            raise RuntimeError(f"{self._url}: {error}") from error
        except ValidationError as error:
            raise RuntimeError(
                f"{self._url} broke contract C1: {error.error_count()} "
                f"error(s), first: {error.errors()[0]['msg']}"
            ) from error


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
