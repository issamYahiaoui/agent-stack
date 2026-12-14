"""Log lines in Beacon: the dashboard panel, and how `make logs` reads Loki and Grafana."""

import json
from pathlib import Path

import check_logs

ROOT = Path(__file__).parents[2]

# The Loki data source as grafana/otel-lgtm provisions it.
OTEL_LGTM_LOKI = {
    "uid": "loki",
    "type": "loki",
    "jsonData": {
        "derivedFields": [
            {
                "name": "trace_id",
                "matcherType": "label",
                "matcherRegex": "trace_id",
                "url": "${__value.raw}",
                "datasourceUid": "tempo",
                "urlDisplayLabel": "Trace: ${__value.raw}",
            }
        ]
    },
}


def test_the_dashboard_shows_every_services_log_lines_with_a_trace_id() -> None:
    dashboard = json.loads((ROOT / "ops" / "grafana" / "agent-stack.json").read_text())
    [panel] = [p for p in dashboard["panels"] if "linked to its trace" in p["title"]]
    assert panel["type"] == "logs"
    assert panel["datasource"]["uid"] == "loki"
    assert panel["options"]["enableLogDetails"], "the trace link sits in the line's details"
    [expr] = [t["expr"] for t in panel["targets"]]
    assert '| trace_id != ""' in expr
    for service in check_logs.SERVICES:
        assert service in expr


def test_the_check_reads_trace_ids_from_loki_streams() -> None:
    body = {
        "data": {
            "result": [
                {"stream": {"service_name": "tape", "trace_id": "a" * 32}, "values": [["1", "x"]]},
                {"stream": {"service_name": "tape", "trace_id": "b" * 32}, "values": [["2", "y"]]},
                {"stream": {"service_name": "tape"}, "values": [["3", "no trace"]]},
            ]
        }
    }
    found = check_logs.LokiResponse.model_validate(body).trace_ids()
    assert found == {"a" * 32, "b" * 32}


def test_the_check_queries_one_service_for_lines_with_a_trace_id() -> None:
    assert check_logs.query("ledger") == '{service_name="ledger"} | trace_id != ""'


def test_grafana_links_trace_id_to_tempo_as_otel_lgtm_provisions_it() -> None:
    assert check_logs.LokiDatasource.model_validate(OTEL_LGTM_LOKI).links_trace_id_to_tempo()
    assert not check_logs.LokiDatasource.model_validate({"jsonData": {}}).links_trace_id_to_tempo()
