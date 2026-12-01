# 2. One trace per tour, read back from Tempo

Status: accepted

## Context

"Everything visible in Beacon's dashboards" needs a check, not a screenshot. The check has
to find the tour's spans among everything else in Tempo.

## Decision

The `stack` CLI opens a root span (`stack tour`) with the OpenTelemetry SDK and sends W3C
trace context to Shootout. After the run it polls Tempo's `GET /api/v2/traces/{id}` for that
trace id until the GenAI spans are there: `invoke_agent {harness}`, `execute_tool {tool}` and
`chat {model}`. Span names and attributes follow the OpenTelemetry GenAI semantic conventions,
pinned to release v0.1.0 of `open-telemetry/semantic-conventions-genai` (still experimental).

Spans an SDK produces are not written by hand: the MCP SDK emits the MCP client and server
spans, FastAPI the HTTP server spans. Only the stubs write GenAI spans by hand, because the
stubs have no agent SDK.

## Consequences

- A tour fails when telemetry is broken, not only when the agent is.
- The check depends on Tempo's HTTP API, which Beacon exposes on port 3200.
- `stack tour --no-traces` runs without Beacon, for the README demo and local work.
