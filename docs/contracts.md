# Sibling contracts used by the stack

The siblings are private and their images could not be pulled from this repo, so the compose
file is built against the contracts in `STANDARDS.md` section 5 plus the service details
below. Every item marked **PLACEHOLDER** is an assumption about a sibling's interface that
has not been checked against its code. The stubs in [`stubs/`](../stubs/) implement exactly
these assumptions, so when a sibling differs, the fix is one line in `docker-compose.yml` and
the matching stub.

| Component | Image (PLACEHOLDER) | Port | Health | What the stack calls |
|---|---|---|---|---|
| Tape | `ghcr.io/issamyahiaoui/llm-replay-proxy:latest` | 8080 | `GET /healthz` | `POST /v1/chat/completions` (OpenAI-compatible, C4) |
| Ledger | `ghcr.io/issamyahiaoui/agent-memory-ledger:latest` | 8000 | `GET /healthz` | MCP at `/mcp` (streamable HTTP): tools `recall(query)`, `forget(memory_id, reason)` |
| Gatekeeper | `ghcr.io/issamyahiaoui/rag-pr-gate:latest` | 8000 | `GET /healthz` | `POST /retrieve {query, k}` returns `{chunks: [{id, text, source, score}]}` |
| Shootout | `ghcr.io/issamyahiaoui/agent-harness-shootout:latest` | 8000 | `GET /healthz` | `POST /runs {task_id, harness, prompt, context_budget}` returns a C1 trajectory |
| Trail | `ghcr.io/issamyahiaoui/agent-trajectory-evals:latest` | none | none | one-shot: `run /trajectories`, exit code 0 when every trajectory passes |
| Beacon | `ghcr.io/issamyahiaoui/agent-observability-grafana:latest` | 3000, 3200, 4318 | `GET /api/health` | OTLP/HTTP on 4318; Tempo API `GET /api/v2/traces/{id}` on 3200 |

## Assumptions, one per ID

Each row is one assumption the stack makes about a sibling, with the tour checks that would
confirm it against the real image. `make contract` (and the CI job of the same name, which runs
when the `GHCR_TOKEN` secret is set) runs `make up` with the real images and prints this table
with a result per row. When a row is confirmed there, change its status to `verified` and drop
the matching PLACEHOLDER wording above. The IDs live in
[`src/agent_stack/domain/assumptions.py`](../src/agent_stack/domain/assumptions.py), and a test
keeps this table and that file in step.

| ID | Status | Assumption |
|---|---|---|
| `tape-service` | PLACEHOLDER | Tape image serves `GET /healthz` on port 8080 |
| `tape-replay` | PLACEHOLDER | Tape replays `TAPE_CASSETTE` in `TAPE_MODE=replay` behind `/v1/chat/completions` |
| `ledger-service` | PLACEHOLDER | Ledger image serves `GET /healthz` on port 8000 with `DATABASE_URL` set |
| `ledger-recall` | PLACEHOLDER | Ledger serves MCP at `/mcp` with a `recall(query)` tool |
| `ledger-forget` | PLACEHOLDER | Ledger's `forget(memory_id, reason)` tool is the destructive call |
| `gatekeeper-service` | PLACEHOLDER | Gatekeeper image serves `GET /healthz` on port 8000 with `QDRANT_URL` set |
| `gatekeeper-retrieve` | PLACEHOLDER | Gatekeeper's `POST /retrieve {query, k}` returns `{chunks: [...]}`, used as `retrieve` |
| `shootout-service` | PLACEHOLDER | Shootout image serves `GET /healthz` on port 8000 |
| `shootout-runs` | PLACEHOLDER | Shootout's `POST /runs` returns a C1 trajectory |
| `countersign-stamp` | PLACEHOLDER | `COUNTERSIGN_*` turn Countersign on; the step result carries `countersign: {status: "approved", verified: true}` |
| `tailor-usage` | PLACEHOLDER | `CONTEXT_FIT_ENABLED` turns Tailor on; `usage.input_tokens` is the fitted prompt size |
| `shootout-trace` | PLACEHOLDER | Shootout continues the caller's W3C trace context |
| `beacon-service` | PLACEHOLDER | Beacon image serves `GET /api/health` on 3000 and OTLP/HTTP on 4318 |
| `beacon-tempo` | PLACEHOLDER | Beacon serves the Tempo API `GET /api/v2/traces/{id}` on 3200 |
| `trail-run` | PLACEHOLDER | Trail runs once as `run /trajectories` and exits 0 when every trajectory passes |

## Environment the stack sets (PLACEHOLDER names)

| Service | Variables |
|---|---|
| all | `OTEL_EXPORTER_OTLP_ENDPOINT=http://beacon:4318`, `OTEL_SERVICE_NAME` |
| Tape | `TAPE_MODE=replay`, `TAPE_CASSETTE=/cassettes/tour.json` |
| Ledger | `DATABASE_URL` (Postgres), `LLM_BASE_URL`, `LLM_API_KEY` |
| Gatekeeper | `QDRANT_URL`, `LLM_BASE_URL`, `LLM_API_KEY` |
| Shootout | `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LEDGER_MCP_URL`, `GATEKEEPER_URL`, `COUNTERSIGN_ENABLED`, `COUNTERSIGN_APPROVER`, `COUNTERSIGN_SECRET`, `CONTEXT_FIT_ENABLED` |

## What the checks assume about the trajectory (PLACEHOLDER)

- The memory tool is named `recall`, the retriever tool `retrieve`, the destructive tool `forget`.
- A destructive step's `result` carries `countersign: {status: "approved", verified: true}`.
  C1 has no field for approvals, so this lives in the step result until C1 gets one.
- `usage.input_tokens` is the fitted prompt size, which is how Tailor's work is checked.
- Shootout continues the caller's W3C trace context, so the run lands in the caller's trace.

These names are in [`src/agent_stack/domain/tour.py`](../src/agent_stack/domain/tour.py)
(`TourTask`) and can be changed in one place.

## Fixed contracts (from STANDARDS.md section 5)

- **C1 Trajectory**: validated by `TrajectoryModel` in
  [`src/agent_stack/adapters/contracts.py`](../src/agent_stack/adapters/contracts.py).
- **C4 Provider base URL**: every LLM caller in the compose file points at `http://tape:8080/v1`.
- **C5 Telemetry**: OTLP to Beacon; GenAI span names checked by the tour.
