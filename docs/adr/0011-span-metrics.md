# 11. Agent metrics come from Tempo's span metrics

Status: accepted

## Context

The dashboard showed traces only. A trace answers "what did this request do", not "how long do
agent runs take" or "how often do tool calls fail". Those are metrics: run latency as p50 and
p95, and the share of tool calls that fail.

There are two ways to get them. Each service could record OpenTelemetry metrics next to its
spans, or Beacon could derive them from the spans it already receives. Beacon is built on
`grafana/otel-lgtm`, whose Tempo runs the metrics generator with the span-metrics processor
and writes `traces_spanmetrics_calls_total` and `traces_spanmetrics_latency_bucket` to its
Prometheus, labelled with `span_name` and `status_code`.

## Decision

Use the span metrics. The GenAI span names already say what each span is
(`invoke_agent {agent}`, `execute_tool {tool}`), so:

- run latency is `histogram_quantile` over `traces_spanmetrics_latency_bucket` for
  `span_name=~"invoke_agent .*"`, per harness;
- the tool error rate is the `execute_tool` spans with `status_code="STATUS_CODE_ERROR"` over
  all `execute_tool` spans.

A failed tool call therefore has to be an error span. The stub Shootout sets the span status
to `ERROR` and `error.type` to the exception's type when a tool call fails or Countersign
refuses it, as the GenAI conventions ask.

The panels and the tour's check read the cumulative counters, counted since Beacon started,
not `rate()` or `increase()`. Tempo does not write a zero before a series' first value, so a
window function over a fresh series reads 0 after the first tour; the cumulative values are
right from the first run.

`stack tour` gains the check `metrics in Beacon`. It reads how many `invoke_agent` runs Beacon
has counted for the harness before the tour, then waits (up to 60 seconds; Tempo writes every
15 seconds) until the count has grown by the tour's two runs and tool calls are counted. A
count left over from an earlier tour does not pass.

## Consequences

- Nothing in any service changes to get the metrics; any span Beacon receives is counted, from
  the stubs or the real images.
- The numbers cover everything since Beacon started, not a sliding window. For a stack that
  runs a tour and stops, that is the useful view; for a long-running stack a windowed query
  can be added next to it.
- Time to first token and token counts are not span metrics; they need OpenTelemetry metrics
  from the services and are not on the dashboard yet.
- That the real Beacon image keeps Tempo's metrics generator on, and exposes Prometheus as the
  Grafana data source `prometheus`, is unverified until the contract test runs against it
  (`beacon-span-metrics` in `docs/contracts.md`).
