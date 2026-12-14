"""Trail's gen_ai.evaluation.result events: in memory, over OTLP, and on the dashboard."""

import json
import threading
from collections.abc import Generator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.adapters.fakes import tour_trajectory
from agent_stack.domain.tour import TourTask
from agent_stack.domain.trajectory import StopReason
from stack_stubs import trail

ROOT = Path(__file__).parents[2]
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def _trajectories(directory: Path, completed: bool = True) -> Path:
    model = TrajectoryModel.from_domain(tour_trajectory(TourTask(), "r1"))
    if not completed:
        model.stop_reason = StopReason.TIMEOUT
    (directory / "tour.json").write_text(model.model_dump_json())
    return directory


def test_one_event_per_assertion_with_the_commit(tmp_path: Path) -> None:
    exporter = InMemoryLogRecordExporter()
    provider = LoggerProvider()
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    results = trail.evaluate(_trajectories(tmp_path, completed=False))

    sent = trail.emit(provider.get_logger("test"), results, COMMIT)

    records = [r.log_record for r in exporter.get_finished_logs()]
    assert sent == len(records) == len(trail.ASSERTIONS)
    assert {r.event_name for r in records} == {"gen_ai.evaluation.result"}
    by_name = {str(r.attributes["gen_ai.evaluation.name"]): r for r in records if r.attributes}
    assert set(by_name) == {name for name, _ in trail.ASSERTIONS}
    failed = by_name["completed"]
    assert failed.attributes is not None
    assert failed.attributes["gen_ai.evaluation.score.value"] == 0.0
    assert failed.attributes["gen_ai.evaluation.score.label"] == "fail"
    assert failed.body == "completed: fail"
    passed = by_name["no tool errors"]
    assert passed.attributes is not None
    assert passed.attributes["gen_ai.evaluation.score.label"] == "pass"
    assert all(r.attributes and r.attributes["vcs.ref.head.revision"] == COMMIT for r in records)


class _Collector(BaseHTTPRequestHandler):
    received: list[ExportLogsServiceRequest] = []  # noqa: RUF012 - shared with the test

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/v1/logs":
            _Collector.received.append(ExportLogsServiceRequest.FromString(body))
        self.send_response(200)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def collector() -> Generator[str]:
    _Collector.received = []
    server = HTTPServer(("127.0.0.1", 0), _Collector)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_trail_sends_the_events_over_otlp_before_it_exits(
    tmp_path: Path, collector: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", collector)
    monkeypatch.setenv("GIT_COMMIT", COMMIT)

    assert trail.main(_trajectories(tmp_path)) == 0

    records = [
        record
        for request in _Collector.received
        for resource in request.resource_logs
        for scope in resource.scope_logs
        for record in scope.log_records
    ]
    assert len(records) == len(trail.ASSERTIONS)
    assert {r.event_name for r in records} == {"gen_ai.evaluation.result"}
    for record in records:
        attributes = {a.key: a.value for a in record.attributes}
        assert attributes["vcs.ref.head.revision"].string_value == COMMIT
        assert attributes["gen_ai.evaluation.score.value"].double_value == 1.0
    services = {
        a.value.string_value
        for request in _Collector.received
        for resource in request.resource_logs
        for a in resource.resource.attributes
        if a.key == "service.name"
    }
    assert services == {"trail"}


def test_the_dashboard_reads_the_attributes_trail_sends() -> None:
    """Loki keeps OTLP attributes as structured metadata, with dots turned into underscores."""
    dashboard = json.loads((ROOT / "ops" / "grafana" / "agent-stack.json").read_text())
    loki = [
        p
        for p in dashboard["panels"]
        if p.get("datasource", {}).get("type") == "loki"
        and 'service_name="trail"' in p["targets"][0]["expr"]
    ]
    assert {p["type"] for p in loki} == {"timeseries", "logs"}
    sent = next(trail.evaluation_events({"t.json": {"completed": True}}, COMMIT))
    label = {key: key.replace(".", "_") for key in sent}
    score = next(p for p in loki if p["type"] == "timeseries")["targets"][0]["expr"]
    assert f"unwrap {label['gen_ai.evaluation.score.value']}" in score
    assert f"by ({label['vcs.ref.head.revision']})" in score
    for panel in loki:
        assert f'{label["gen_ai.evaluation.name"]} != ""' in panel["targets"][0]["expr"]
        assert '{service_name="trail"}' in panel["targets"][0]["expr"]
