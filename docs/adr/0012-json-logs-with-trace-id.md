# 12. Log lines are JSON with the trace id, sent to Loki over OTLP

Status: accepted

## Context

Traces show what a request did and metrics show how often and how long. Logs are the third
signal, and the stack had none: the stubs printed nothing while serving a request, and the CLI
wrote only its report. When a check fails, the useful question is "what did each service say
while handling this request", which needs every log line to carry the request's trace id.

## Decision

Every process in the stack logs through the Python standard library, set up once by
`agent_stack.adapters.logs.configure_logging(service)`:

- One JSON object per line on stderr. Every line has `time`, `level`, `service`, `logger`,
  `message`, `trace_id` and `span_id`, in that order, then the record's own fields (passed as
  `extra={"fields": {...}}`). Outside a trace the two ids are `null`, never missing, so a line
  can always be parsed the same way.
- The ids come from the current OpenTelemetry span, so a line written while serving the tour
  carries the tour's trace id with no extra code at the call site.
- With `OTEL_EXPORTER_OTLP_ENDPOINT` set, the same records also go to Beacon through the
  OpenTelemetry Logs API. Loki keeps the record's trace id beside the line, and Grafana's Loki
  data source turns it into a link to the trace in Tempo. The handler is a few lines over the
  Logs API: the SDK's own `LoggingHandler` is deprecated, and its replacement package pins a
  newer semantic-conventions release than the SDK this repo uses.
- The CLI keeps its report on stdout and logs to stderr, so `stack tour > report.txt` still
  captures the report alone. `STACK_LOG_LEVEL` sets the level.
- Uvicorn's access log is off: it is written outside the request's span, so its lines would
  have no trace id. Each route logs its own line inside its span instead. HTTP client libraries
  log warnings only.
- Ledger is reached over MCP, not plain HTTP, so Shootout puts the W3C trace context
  (`traceparent`) in the request's `_meta`, next to the session key. Ledger joins that trace
  for its log lines without opening a span of its own, so the trace keeps the same spans.

## Consequences

- One query, `{service_name=~"stack|tape|ledger|gatekeeper|shootout"} | trace_id != ""`, shows
  what every service logged, and each line links to its trace. It is the last dashboard panel.
- `make logs` checks after a run that every service's lines are in Loki, that one trace id is
  shared by all of them, and that Grafana links `trace_id` to Tempo; CI runs it after the tour.
- The real sibling images log in their own format. The dashboard and `make logs` find their
  lines only if they also send logs over OTLP with the trace context, which is unverified until
  the contract test runs against them.
- Prompts, completions and secrets are not logged: the fields are ids, counts and names.
