# 3. Beacon is always on in this repo

Status: accepted

## Context

The sibling projects put the local observability stack behind the `obs` compose profile and
keep telemetry off unless it is up. This repo's scope is the opposite case: the request must
be visible in Beacon's dashboards, and the tour checks it.

## Decision

Beacon is a regular service in `docker-compose.yml`, not a profile. Every service gets
`OTEL_EXPORTER_OTLP_ENDPOINT=http://beacon:4318`. `docker compose --profile obs up` still
works and starts the same services. Prompts and completions are not recorded in span
attributes, and no secret is.

## Consequences

- One command shows everything, which is the point of this repo.
- The stack needs Grafana LGTM's memory (about 1 GB) even when nobody looks at the dashboards.
