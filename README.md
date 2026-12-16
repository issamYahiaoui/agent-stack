<p align="center">
  <img src="assets/banner-light.svg#gh-light-mode-only" alt="Stack: the whole series running together from one compose file" width="100%">
  <img src="assets/banner-dark.svg#gh-dark-mode-only" alt="Stack: the whole series running together from one compose file" width="100%">
</p>

# 🧱 Stack

The whole agent series running together from one compose file, with one request followed through every component and checked.

[![CI](https://github.com/issamYahiaoui/agent-stack/actions/workflows/ci.yml/badge.svg)](https://github.com/issamYahiaoui/agent-stack/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

<img src="assets/demo.gif" alt="stack tour: health checks for Tape, Shootout, Ledger and Gatekeeper, then checks that memory was recalled over MCP, the retriever was used, the destructive call was approved, the context fit the budget and the run replayed identically. 11 of 11 checks pass." width="100%">

Still image: [`assets/demo.png`](assets/demo.png). Walkthrough video (104 s, captioned): [`docs/walkthrough.mp4`](docs/walkthrough.mp4).
Try it in your browser: [every project and its playground](https://agent-stack.mr-issam-yahiaoui.workers.dev), and [this stack's page](https://agent-stack.mr-issam-yahiaoui.workers.dev/stack), deployed by CI to Cloudflare Workers after each release.
Run the tour against the live stack, no Docker needed on your side: `make live-tour` (see [The live stack](#the-live-stack)).

## Quickstart

```bash
git clone https://github.com/issamYahiaoui/agent-stack && cd agent-stack
make up-stubs   # every sibling replaced by its contract stub; exits with Trail's result
open http://localhost:3000/d/agent-stack   # Grafana: admin / admin
```

The services keep running after Trail's result, so the dashboard stays up; `make down` stops them.

`make up` runs the same stack with the published sibling images instead, and `make contract` runs it and reports which of the assumptions in [`docs/contracts.md`](docs/contracts.md) the real images confirm. Every image is pinned to a released version (never `latest`), so one checkout always runs one exact stack; override any sibling with its `*_IMAGE` variable in `.env`.

> [!WARNING]
> The sibling images are private and were not pulled while building this repo. Their ports, environment variables and endpoints are assumptions listed in [`docs/contracts.md`](docs/contracts.md); every one is marked PLACEHOLDER. CI runs the stack with the contract stubs, and runs the contract test against the real images only when the `GHCR_TOKEN` secret is set.

## Headline number

The time one request takes through the composed stack: Shootout calls Ledger over MCP, Gatekeeper over HTTP, Countersign before the destructive call, Tailor before the model, and the model through Tape. It is the "One request through the stub stack" row below, measured against the stubs, so it is the cost of the wiring (HTTP, MCP sessions, trace propagation), not of the siblings' own work. Reproduce it with `make bench`.

## By the numbers

<!-- NUMBERS:START -->
| Metric | Value | How it was measured |
|---|---|---|
| Source lines (CLI, stubs, scripts) | 1963 Python, 61 Shell, 16 Dockerfile | `scc src stubs scripts`, code lines only |
| Test lines | 437 Python | `scc tests` |
| Tests | 58 tests, 96.1% line coverage of `agent_stack`, 5.8 s | `pytest --cov`, wall time includes the subprocess end-to-end test |
| Runtime dependencies | 5 | `[project].dependencies` in pyproject.toml |
| Docker images | `agent-stack:local` 214.1 MB, `agent-stack-stubs:local` 257.1 MB | `docker image inspect`, uncompressed |
| Tour check overhead | p50 0.581 ms, p95 0.692 ms | fake Shootout with a fixed 10 ms delay subtracted, 50 runs after 5 warm-up |
| One request through the stub stack | p50 85.149 ms, p95 121.972 ms | `POST /runs`: MCP recall, retrieve, countersigned forget, replayed chat; 50 runs after 5 warm-up |
| Cold start, `up` to a passing smoke test | p50 4.87 s, p95 5.61 s | `make bench-compose`: stub stack from stopped, images already local, 30 runs after 2 warm-up |

Stats at commit `3a0322f`; benchmark at commit `00cdf9b` on Intel(R) Xeon(R) Processor @ 2.30GHz x4, Linux, Python 3.12.3, 2026-12-01; cold start at commit `2319882` on Intel(R) Xeon(R) Processor @ 2.30GHz x4, Linux, Python 3.12.3, Docker 29.9.3, 2026-12-15. Raw results: [`bench/results/`](bench/results/). Regenerate with `make bench bench-compose stats`.
<!-- NUMBERS:END -->

## Components

<!-- COMPONENTS:START -->
| Component | Repo | In the stack as | What it does here |
|---|---|---|---|
| 📼 Tape | [`llm-replay-proxy`](https://github.com/issamYahiaoui/llm-replay-proxy) | service in compose (`tape`) | Every LLM call goes through it; tests replay a recorded cassette. |
| 🧰 Once | [`tool-once`](https://github.com/issamYahiaoui/tool-once) | library inside a service | Defines the memory tools inside Ledger. |
| 🤺 Shootout | [`agent-harness-shootout`](https://github.com/issamYahiaoui/agent-harness-shootout) | service in compose (`shootout`) | Runs the agent and returns a C1 trajectory. |
| 👣 Trail | [`agent-trajectory-evals`](https://github.com/issamYahiaoui/agent-trajectory-evals) | one-shot job in compose (`trail`) | Scores the trajectories the run wrote. |
| 📒 Ledger | [`agent-memory-ledger`](https://github.com/issamYahiaoui/agent-memory-ledger) | service in compose (`ledger`) | Memory over MCP: recall before answering, forget on request. |
| 🎧 Callsift | [`callsift`](https://github.com/issamYahiaoui/callsift) | not on the request path | Batch call classification; no agent request passes through it. |
| 🚧 Gatekeeper | [`rag-pr-gate`](https://github.com/issamYahiaoui/rag-pr-gate) | service in compose (`gatekeeper`) | The retriever the agent calls as a tool. |
| ✍️ Countersign | [`agent-tool-confirm`](https://github.com/issamYahiaoui/agent-tool-confirm) | library inside a service | Inside Shootout: destructive tool calls need a signed approval. |
| ⏱️ Stopwatch | [`voice-latency-bench`](https://github.com/issamYahiaoui/voice-latency-bench) | not on the request path | Voice benchmark; the stack has no voice path yet. |
| 📞 Caller | [`voice-agent-evals`](https://github.com/issamYahiaoui/voice-agent-evals) | not on the request path | Voice regression tests; the stack has no voice path yet. |
| 🔦 Beacon | [`agent-observability-grafana`](https://github.com/issamYahiaoui/agent-observability-grafana) | service in compose (`beacon`) | Collector and dashboards; every component sends OTLP here. |
| ✂️ Tailor | [`llm-context-fit`](https://github.com/issamYahiaoui/llm-context-fit) | library inside a service | Inside Shootout: fits the prompt into the token budget. |
| 🧹 Thrift | [`prompt-cache-lint`](https://github.com/issamYahiaoui/prompt-cache-lint) | not on the request path | Offline CI lint over Tape cassettes, not a runtime component. |
| ⚖️ Verdict | [`llm-decide`](https://github.com/issamYahiaoui/llm-decide) | not on the request path | Used by Trail as a judge when real providers are configured. |
| 🚪 Open Door | [`ai-crawl-readiness`](https://github.com/issamYahiaoui/ai-crawl-readiness) | not on the request path | Website crawler audit; unrelated to the agent request path. |
<!-- COMPONENTS:END -->

Generated by `stack components --markdown`; a test fails if this table and the code disagree.

## How it works

```mermaid
flowchart LR
  STACK[stack CLI] -- "POST /runs + traceparent" --> SHOOT[Shootout<br/>Countersign + Tailor inside]
  SHOOT -- "MCP: recall, forget" --> LEDGER[Ledger] --> PG[(Postgres)]
  SHOOT -- "POST /retrieve" --> GATE[Gatekeeper] --> QD[(Qdrant)]
  SHOOT -- "chat completions (C4)" --> TAPE[Tape<br/>cassette replay]
  SHOOT -- "C1 trajectory" --> STACK
  STACK -- "trajectory file" --> TRAIL[Trail]
  SHOOT & LEDGER & GATE & TAPE & STACK -. "OTLP (C5)" .-> BEACON[Beacon<br/>Tempo + Grafana]
  STACK -- "GET /api/v2/traces/id" --> BEACON
  TRAIL -. "gen_ai.evaluation.result events" .-> BEACON
```

1. `docker compose up` starts every service. The `stack` service waits until each health endpoint answers.
2. `stack` opens a root span and sends the tour request to Shootout, twice.
3. It validates both responses against contract C1 and checks each component's part: memory recalled over MCP, a retrieved chunk cited, every destructive call approved and verified, the prompt within budget, the two runs identical.
4. It reads the trace back from Beacon's Tempo and checks for the GenAI spans, then checks that Beacon counted the tour's runs in its span metrics: `invoke_agent` latency (p50, p95) and the `execute_tool` error rate, both on the dashboard.
5. It writes the trajectory to a shared volume; the `trail` job scores it, and `make up` exits with Trail's exit code.
6. Trail sends one `gen_ai.evaluation.result` event per assertion to Beacon, tagged with the git commit. The dashboard plots the score per commit over time, and `make evals` checks that the events arrived.
7. Every service and the CLI log JSON lines to stderr, each with the trace id of the request it was serving, and send them to Beacon's Loki. The last dashboard panel shows them, each line linked to its trace; `make logs` checks they arrived.

The full walk-through, with the real payloads and screenshots: [`docs/tour.md`](docs/tour.md).

<!-- CASSETTE:START -->
The answer in [`cassettes/tour.json`](cassettes/tour.json) is synthetic: it was recorded on 2026-12-01 from the stub's deterministic responder, not a model. Re-record it from a real provider with `make record` (see Development).
<!-- CASSETTE:END -->

### Approving the destructive call yourself

By default a demo policy approves the `forget` call. To decide it yourself, start the stack in manual mode and answer from a second terminal:

```bash
COUNTERSIGN_APPROVER=manual make up-stubs                # the tour stops at the forget call
docker compose exec stack stack approve <token>          # or: stack refuse <token>
```

The tour prints the held call and both commands, with the token. It sends its request twice (the second run checks the replay), so it asks twice. `stack approvals` lists what is waiting; with no decision within `COUNTERSIGN_APPROVAL_TIMEOUT` seconds (300 by default) the call is refused. A refused call never reaches Ledger, and the tour's countersign check fails with the reason. From the host, `uv run stack approve <token>` works too, since Shootout's port 8000 is published.

### Comparing harnesses

Shootout runs the same task through several agent harnesses. With the stack up, `make compare` sends the tour through two of them and prints the checks side by side:

```bash
make compare                                     # baseline and pydantic-ai
make compare HARNESSES="baseline langgraph"      # any names Shootout knows
uv run stack tour --harness baseline --harness pydantic-ai   # the same, from the host
```

```text
                                                  baseline  pydantic-ai
  shootout     run completed                      PASS      PASS
  ledger       memory recalled over MCP           PASS      PASS
  countersign  destructive call approved          PASS      PASS
  ...
checks passed: smoke 5/5, baseline 9/9, pydantic-ai 9/9
```

Each harness gets its own trace and its own trajectory file, `stack-tour.<harness>.json`, so Trail can score both. A failed check prints its reason under the table. The stub Shootout runs the same scripted plan for every harness name, so with the stubs the columns agree by construction; the comparison means something with the real Shootout image.

### The live stack

The stub stack also runs on Cloudflare Containers, behind the site's Worker, so the tour can be sent through it from any machine with Python:

```bash
make live-tour       # the tour against https://agent-stack.mr-issam-yahiaoui.workers.dev/live/
```

```text
  PASS  ledger       memory recalled over MCP
  PASS  gatekeeper   retriever used as a tool
  PASS  countersign  destructive call approved
  ...
11/11 checks passed
```

Every check runs except Beacon's traces, since there is no Grafana in the container. Only the tour's own endpoints are public: each service's `GET /healthz` under `/live/<service>/` and Shootout's `POST /live/shootout/runs`, rate limited per client (10 runs a minute), with a 16 KiB body cap. The stubs replay the cassette, so no request reaches a model provider. The first request after a quiet period waits a few seconds for the container to start. The release job runs the same command after each deploy and fails if a check does.

## Design decisions and tradeoffs

- **Contract stubs instead of waiting for the siblings** ([ADR 1](docs/adr/0001-contract-stubs.md)). The stack runs in CI today; the price is that the stubs can drift from the real services until a contract test runs against the real images.
- **One trace per tour, checked** ([ADR 2](docs/adr/0002-one-trace-per-tour.md)). Broken telemetry fails the tour. GenAI conventions pinned to semantic-conventions-genai v0.1.0.
- **Beacon always on** ([ADR 3](docs/adr/0003-beacon-always-on.md)). It departs from the `obs` profile rule because observability is this repo's subject.
- **Deterministic replays** ([ADR 4](docs/adr/0004-deterministic-replays.md)). Tape refuses unrecorded requests, and Ledger scopes memory per run through MCP `_meta`, so the same request twice gives the same trajectory.
- **Generated numbers** ([ADR 5](docs/adr/0005-generated-numbers.md)). The table renders from committed JSON; CI fails when they disagree.
- **Pinned images** ([ADR 6](docs/adr/0006-pinned-images.md)). Each sibling runs at a released `0.x.y` tag, so a stack that passed once passes again; the price is a manual bump, in three files that a test keeps in step.
- **A person can approve the destructive call** ([ADR 7](docs/adr/0007-manual-approval.md)). With `COUNTERSIGN_APPROVER=manual` the tour pauses on `forget` until `stack approve <token>` or `stack refuse <token>`; a refusal fails the countersign check. The default stays `auto` so CI and `make up-stubs` need nobody at the keyboard.
- **The score as evaluation events** ([ADR 8](docs/adr/0008-evaluation-events.md)). Trail's result lands in Beacon beside the traces, one event per assertion with the commit attached, so the dashboard shows quality over time. The price is one more Loki query to keep in step with the attribute names, which a test does.
- **Harnesses side by side** ([ADR 9](docs/adr/0009-harness-comparison.md)). `--harness` repeats; the smoke test runs once and each harness runs the full set of tour checks in its own trace. The default stays `baseline`, so the tour, its recordings and Trail's score per commit keep one meaning.
- **Recording from a real provider** ([ADR 10](docs/adr/0010-recording-from-a-provider.md)). `make record` re-records the cassette through Tape and installs it only if a strict replay passes every check and Trail. The client keeps asking for `tour-model`, so replays and traces do not change shape; the provider's model name is kept beside the answer.
- **Metrics from the spans** ([ADR 11](docs/adr/0011-span-metrics.md)). Run latency and tool error rate come from the span metrics Beacon's Tempo derives from the GenAI spans, so no service records metrics of its own. The price: the numbers are counted since Beacon started, not over a sliding window, and time to first token and token counts are not covered.
- **JSON logs with the trace id** ([ADR 12](docs/adr/0012-json-logs-with-trace-id.md)). Each line carries the id of the trace it was written in, taken from the current span, so the lines of every service for one request are one Loki query away and link to the trace. The CLI keeps its report on stdout and logs to stderr. The price: Shootout has to carry the trace context to Ledger in the MCP `_meta`, and the real images' lines show up only if they send logs over OTLP too.
- **The stub stack live on Cloudflare Containers** ([ADR 13](docs/adr/0013-live-stack-on-cloudflare-containers.md)). One container runs the four service stubs; the site's Worker forwards only the tour's endpoints to it, rate limited, with a body cap and a time limit. The price: no Beacon live, Countersign stays on `auto`, and a cold start adds a few seconds to the first request.
- **Ports and adapters.** `domain` (trajectory, tour checks) has no I/O; `application` runs the smoke test and the tour through ports; `adapters` hold HTTP, Tempo, files, OpenTelemetry and the fakes; `cli` is the transport.

## Comparison

| | What it is | Where this repo differs |
|---|---|---|
| [OpenTelemetry Demo](https://github.com/open-telemetry/opentelemetry-demo) | A many-service shop instrumented end to end, to show OpenTelemetry. | Agent-specific: MCP, tool approval, replayed LLM calls, GenAI span names, and a pass or fail check of one request instead of a load generator. Much smaller. |
| [grafana/docker-otel-lgtm](https://github.com/grafana/docker-otel-lgtm) | Collector, Tempo, Loki, Prometheus and Grafana in one image. | Used here as Beacon's base. This repo adds the services that produce the telemetry and the check that reads it back. |
| [Langfuse self-hosting](https://github.com/langfuse/langfuse) | An LLM observability platform with its own compose file. | Langfuse is the observability product; this repo is a reference wiring of small single-purpose pieces on plain OpenTelemetry. |

## When not to use this

- As a production deployment. It is a reference wiring: one replica per service, auto-approved destructive calls by default (`COUNTERSIGN_APPROVER=auto`), approval endpoints without authentication in manual mode, default Grafana credentials, a demo HMAC secret.
- To measure the siblings. The benchmark measures the wiring around stubs; each sibling measures itself in its own repo.
- If you only need one piece. Every sibling works alone; this repo adds nothing to a single component.
- On a machine with under about 3 GB of free memory: Grafana LGTM alone wants about 1 GB.

## Contributing

Bug reports and ideas are welcome in [issues](https://github.com/issamYahiaoui/agent-stack/issues). Changes per release are in [`CHANGELOG.md`](CHANGELOG.md).

## Development

```bash
uv sync                 # Python 3.12, dev tools included
make lint typecheck test
make dev                # the stubs as local processes; then `make tour` in another shell
make bench stats        # regenerate the numbers above
make bench-compose      # the cold start row: 30 runs of `up` to a passing smoke test
make up-stubs evals     # the stack with stubs, then Trail's evaluation events read back from Beacon
make logs               # with the stack up: every service's log lines in Loki, under one trace id
make compare            # with the stack up: the tour through two harnesses, side by side
make contract           # real sibling images (after `docker login ghcr.io`): which PLACEHOLDERs hold
make site links browser # the Cloudflare site, its playground links, and the index page in Chromium
make live-tour LIVE_URL=https://...  # the tour against another deployment of the Worker
make record PROVIDER_BASE_URL=https://api.openai.com/v1 LLM_API_KEY=... PROVIDER_MODEL=gpt-4o-mini
                        # re-record the cassette from a real provider, then replay-check it
```

## License

MIT, see [LICENSE](LICENSE).

<!-- SERIES:START -->
## Part of a series

Small, measured pieces of the agent stack. Each works alone and plugs into the next.

| | Repo | What it is |
|---|---|---|
| 📼 Tape | [`llm-replay-proxy`](https://github.com/issamYahiaoui/llm-replay-proxy) | Record real LLM API traffic once, replay it byte for byte in tests, in any language. |
| 🧰 Once | [`tool-once`](https://github.com/issamYahiaoui/tool-once) | Define an agent tool once in TypeScript; use it in every SDK and over MCP. |
| 🤺 Shootout | [`agent-harness-shootout`](https://github.com/issamYahiaoui/agent-harness-shootout) | The same ten agent tasks run through five harnesses, with trajectories, tokens, latency and success side by side. |
| 👣 Trail | [`agent-trajectory-evals`](https://github.com/issamYahiaoui/agent-trajectory-evals) | pytest assertions for what an agent did, not just what it said, with the score change posted on every pull request. |
| 📒 Ledger | [`agent-memory-ledger`](https://github.com/issamYahiaoui/agent-memory-ledger) | A memory service for agents where every write records why it happened and every recall shows its score. |
| 🎧 Callsift | [`callsift`](https://github.com/issamYahiaoui/callsift) | Classify call recordings into a strict QA schema using several engines fused by deterministic rules, with reproducible evals. |
| 🚧 Gatekeeper | [`rag-pr-gate`](https://github.com/issamYahiaoui/rag-pr-gate) | A RAG service where no retrieval change merges without its effect on recall and citation correctness showing up on the pull request. |
| ✍️ Countersign | [`agent-tool-confirm`](https://github.com/issamYahiaoui/agent-tool-confirm) | Human approval for destructive agent tool calls, as a small library: the model cannot change the arguments between preview and execution. |
| ⏱️ Stopwatch | [`voice-latency-bench`](https://github.com/issamYahiaoui/voice-latency-bench) | How much latency does your voice agent framework add, and how do Arabic and English compare? |
| 📞 Caller | [`voice-agent-evals`](https://github.com/issamYahiaoui/voice-agent-evals) | Regression tests for voice agents with pre-recorded callers, so the same call is placed the same way every time. |
| 🔦 Beacon | [`agent-observability-grafana`](https://github.com/issamYahiaoui/agent-observability-grafana) | One Grafana stack for agents built on any SDK: collector rules that normalise each SDK's telemetry to the OpenTelemetry GenAI conventions, and dashboards built only on those names. |
| ✂️ Tailor | [`llm-context-fit`](https://github.com/issamYahiaoui/llm-context-fit) | Fit a conversation into a token budget without breaking it: tool results are cut by whole records, stay valid JSON, and say how much was removed. |
| 🧹 Thrift | [`prompt-cache-lint`](https://github.com/issamYahiaoui/prompt-cache-lint) | Find what breaks your prompt cache, offline, in CI, and put a price on it. |
| ⚖️ Verdict | [`llm-decide`](https://github.com/issamYahiaoui/llm-decide) | Ask a model a typed question and get probabilities, not prose. |
| 🚪 Open Door | [`ai-crawl-readiness`](https://github.com/issamYahiaoui/ai-crawl-readiness) | Can AI crawlers and answer engines actually read your site? One binary, one score, with evidence. |
| **🧱 Stack** | [`agent-stack`](https://github.com/issamYahiaoui/agent-stack) | The whole series running together from one compose file. |
<!-- SERIES:END -->
