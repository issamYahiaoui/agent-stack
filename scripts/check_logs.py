"""`make logs`: after a tour, every service's JSON log lines are in Beacon's Loki with a trace
id, and Grafana turns that trace id into a link to the trace in Tempo.

BEACON_URL (default http://localhost:3000) points at Beacon's Grafana.
"""

import json
import os
import sys
import time

import httpx
from pydantic import BaseModel, ValidationError

SERVICES = ("stack", "tape", "ledger", "gatekeeper", "shootout")
WAIT_SECONDS = 60.0


class _Stream(BaseModel):
    stream: dict[str, str]
    values: list[tuple[str, str]]


class _Data(BaseModel):
    result: list[_Stream]


class LokiResponse(BaseModel):
    data: _Data

    def trace_ids(self) -> set[str]:
        return {s.stream["trace_id"] for s in self.data.result if s.stream.get("trace_id")}


class _DerivedField(BaseModel):
    name: str = ""
    matcherRegex: str = ""  # noqa: N815 - Grafana's field name
    datasourceUid: str = ""  # noqa: N815 - Grafana's field name


class _JsonData(BaseModel):
    derivedFields: list[_DerivedField] = []  # noqa: N815 - Grafana's field name


class LokiDatasource(BaseModel):
    jsonData: _JsonData = _JsonData()  # noqa: N815 - Grafana's field name

    def links_trace_id_to_tempo(self) -> bool:
        return any(
            f.datasourceUid == "tempo" and "trace_id" in (f.matcherRegex, f.name)
            for f in self.jsonData.derivedFields
        )


def query(service: str) -> str:
    return f'{{service_name={json.dumps(service)}}} | trace_id != ""'


def traced_lines(client: httpx.Client, beacon: str, service: str) -> set[str]:
    """Trace ids of the service's log lines in the last hour; empty while none are stored."""
    url = f"{beacon}/api/datasources/proxy/uid/loki/loki/api/v1/query_range"
    params = {"query": query(service), "since": "1h", "limit": "100"}
    try:
        response = client.get(url, params=params, timeout=5.0)
        response.raise_for_status()
        return LokiResponse.model_validate_json(response.content).trace_ids()
    except (httpx.HTTPError, ValidationError):
        return set()


def trace_link(client: httpx.Client, beacon: str) -> bool:
    try:
        response = client.get(f"{beacon}/api/datasources/uid/loki", timeout=5.0)
        response.raise_for_status()
        return LokiDatasource.model_validate_json(response.content).links_trace_id_to_tempo()
    except (httpx.HTTPError, ValidationError):
        return False


def main() -> int:
    beacon = os.environ.get("BEACON_URL", "http://localhost:3000").rstrip("/")
    deadline = time.monotonic() + WAIT_SECONDS
    found: dict[str, set[str]] = {}
    with httpx.Client() as client:
        while True:
            found = {s: traced_lines(client, beacon, s) for s in SERVICES}
            if all(found.values()) or time.monotonic() >= deadline:
                break
            time.sleep(2)
        linked = trace_link(client, beacon)
    for service, ids in found.items():
        print(f"  {'PASS' if ids else 'FAIL'}  {service}  lines under {len(ids)} trace id(s)")
    print(f"  {'PASS' if linked else 'FAIL'}  grafana  trace_id links to Tempo")
    sets = list(found.values())
    shared: set[str] = sets[0].intersection(*sets[1:]) if all(sets) else set()
    print(f"  {'PASS' if shared else 'FAIL'}  all  one trace id shared by every service")
    return 0 if shared and linked else 1


if __name__ == "__main__":
    sys.exit(main())
