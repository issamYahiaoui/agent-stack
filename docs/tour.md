# The tour: one request through every component

This page follows a single request from `docker compose up` to Trail's score. Everything
shown here was produced by the stack in this repo with the contract stubs in place of the
siblings (`make up-stubs`); the files are in [`docs/examples/`](examples/) and the
screenshots in [`docs/screenshots/`](screenshots/). The same page is a 104-second video:
[`docs/walkthrough.mp4`](walkthrough.mp4).

## 0. Start

```bash
make up-stubs        # or `make up` with the published sibling images
```

Compose starts Beacon, Tape, Ledger, Gatekeeper and Shootout. The `stack` service (this
repo's CLI) waits for them, sends the tour request, checks the result and exits. When it
exits successfully, the `trail` job scores the trajectory it wrote. The services keep
running, so Grafana stays open for the traces; `make down` stops them.

## 1. Smoke test

`stack` polls each long-running service's health endpoint until all answer 200 or two
minutes pass. Countersign and Tailor are libraries inside Shootout, so they have no health
endpoint; their part is checked from the trajectory.

```text
tour
  PASS  tape         healthy
                     http://tape:8080/healthz -> 200
  PASS  shootout     healthy
  ...
  PASS  beacon       healthy
                     http://beacon:3000/api/health -> 200
```

## 2. The request

`stack` opens a root span, `stack tour`, and sends `POST /runs` to Shootout with the W3C
`traceparent` header, so every span the request causes lands in one trace:

```json
{"task_id": "stack-tour", "harness": "baseline", "context_budget": 2048,
 "prompt": "What did we decide about the retry policy? Answer from memory and the docs, and forget the outdated note about it."}
```

## 3. Ledger: memory over MCP

Shootout's first tool call is `recall`, sent to Ledger over MCP (streamable HTTP). The run
id travels in the MCP request `_meta`, so each run sees its own copy of the memory and a
replayed run starts from the same state.

```json
{"name": "recall", "arguments": {"query": "What did we decide about the retry policy?"},
 "result": {"memories": [{"id": "m-12", "text": "Retry policy decided 2026-10-02: exponential backoff, at most 3 attempts.", "score": 2},
                         {"id": "m-7",  "text": "Retry policy: no retries at all (superseded by m-12).", "score": 2}, "..."]}}
```

## 4. Gatekeeper: the retriever as a tool

```json
{"name": "retrieve", "arguments": {"query": "What did we decide about the retry policy?", "k": 2},
 "result": {"chunks": [{"id": "c-1", "source": "docs/retries.md", "score": 0.25,
                        "text": "Retry policy: exponential backoff starting at 200 ms, at most 3 attempts."}]}}
```

## 5. Countersign: the destructive call

The agent wants to forget m-7. `forget` is destructive, so Countersign previews it, signs the
exact arguments, gets an approval (the demo policy approves automatically; in production a
person does), and checks the signature again before Ledger runs the call. Changing the
arguments between preview and execution fails the call.

With `COUNTERSIGN_APPROVER=manual` the approval comes from you. The run stops here and the
tour prints:

```text
countersign: waiting for approval of forget {"memory_id": "m-7", "reason": "superseded"}
  approve:  stack approve 3f9c1a7e52d0
  refuse:   stack refuse 3f9c1a7e52d0
```

`stack approve` lets the call run and the stamp below says `"approver": "manual (stack
approve)"`. `stack refuse` (or no answer within `COUNTERSIGN_APPROVAL_TIMEOUT`) stops it before
Ledger; the step records `"status": "refused"` with the reason, m-7 stays in memory, and the
countersign check fails: `destructive calls without a verified approval: forget (refused:
refused with stack refuse)`.

```json
{"name": "forget", "arguments": {"memory_id": "m-7", "reason": "superseded"},
 "result": {"forgotten": "m-7", "reason": "superseded",
            "countersign": {"status": "approved", "verified": true, "approver": "auto (demo policy)", "token_sha256": "..."}}}
```

## 6. Tailor and Tape: the LLM call

Tailor fits the memories and chunks into the 2048-token budget, removing whole records when
it must and saying how many it removed. Shootout then calls the model through its base URL
(contract C4), which points at Tape. Tape answers from the cassette in
[`cassettes/tour.json`](../cassettes/tour.json), so the run spends no tokens and two runs
give byte-identical answers. An unknown request gets a 404 instead of a live call.
Where the recorded answer came from is in
[`cassettes/tour.meta.json`](../cassettes/tour.meta.json); `make record` replaces both from a
real provider (ADR 10).

```json
{"model": "tour-model", "usage": {"input_tokens": 132, "output_tokens": 36},
 "final_answer": "Retries use exponential backoff capped at 3 attempts (memories m-12, m-3; sources docs/retries.md). The outdated note was forgotten after approval."}
```

## 7. The checks

Shootout returns the run as a C1 trajectory ([full file](examples/stack-tour.json)).
`stack` validates it against the contract and checks each component's part, then sends the
same request again and compares the two runs:

```text
  PASS  shootout     run completed
  PASS  ledger       memory recalled over MCP
  PASS  gatekeeper   retriever used as a tool
  PASS  countersign  destructive call approved
  PASS  tailor       context fitted to budget
  PASS  tape         replayed deterministically
  PASS  trail        trajectory written for evaluation
  PASS  beacon       trace visible in Beacon
  PASS  beacon       metrics in Beacon
14/14 checks passed
```

The [full output](examples/tour-output.txt) has the detail line under each check.

## 8. Beacon: the trace

The last check reads the trace back from Tempo inside Beacon and looks for the GenAI span
names: `invoke_agent baseline`, `execute_tool recall`, `execute_tool retrieve` and
`chat tour-model`. The MCP spans come from the MCP SDK itself and the HTTP server spans from
FastAPI; only the GenAI spans are written by hand, in the stubs.

![The tour request as one trace: stack, shootout, ledger, gatekeeper and tape](screenshots/trace.png)

The provisioned dashboard ([`ops/grafana/agent-stack.json`](../ops/grafana/agent-stack.json))
lists runs, tool calls and LLM calls by those names, with token counts from the
`gen_ai.usage.*` attributes:

![Agent Stack dashboard in Grafana](screenshots/dashboard.png)

The last tour check reads Beacon's metrics. Tempo inside Beacon turns every span it receives
into span metrics: a call count and a latency histogram per span name and status. The first
row of the dashboard reads them: `invoke_agent` latency as p50 and p95 per harness, and the
share of `execute_tool` spans with an error status. A tool call that fails, or that Countersign
refuses, is an error span, so it counts. The numbers are counted since Beacon started.

![invoke_agent latency, p50 and p95, after one tour](screenshots/metrics.png)

```text
  PASS  beacon       metrics in Beacon
                     invoke_agent baseline: 2 runs, p50 96 ms, p95 125 ms; tool error rate 0% over 6 calls
```

The check notes how many runs Beacon had counted before the tour and waits (up to a minute;
Tempo writes every 15 seconds) until the tour's two runs are added, so numbers from an earlier
tour cannot pass it. [ADR 11](adr/0011-span-metrics.md) explains why the metrics come from the
spans.

## 9. Trail: the score

`trail` reads the trajectories from a shared volume and asserts what the agent did:

```text
  PASS  stack-tour.json  completed
  PASS  stack-tour.json  no tool errors
  PASS  stack-tour.json  recalled before answering
  PASS  stack-tour.json  answer cites a retrieved source
  PASS  stack-tour.json  destructive calls approved
  PASS  stack-tour.json  at most 6 steps
trail: 1/1 trajectories passed, score 1.00
trail: sent 6 gen_ai.evaluation.result events for commit f2c539eba1c9
```

`make up` exits with Trail's exit code, so the whole tour is one pass or fail.

## 10. Beacon: the score over time

Trail also sends each assertion to Beacon as an OpenTelemetry `gen_ai.evaluation.result` event,
with the score (1 or 0), a `pass` or `fail` label and the commit it ran on
(`vcs.ref.head.revision`, from `GIT_COMMIT`). The last two dashboard panels read them from
Loki: the mean score per commit over time, and the events themselves. Here are three runs of
the same commit:

![Trail's score per commit over time in Grafana](screenshots/scores.png)

Beacon keeps running after Trail exits, so the events can be read back from the terminal:

```bash
make evals    # `stack evals` for this commit
```

```text
evals
  PASS  trail  evaluation events in Beacon
               6 events for commit f2c539eba1c9, score 1.00
1/1 checks passed
```

## 11. Two harnesses, side by side

Shootout's point is running one task through several harnesses. `make compare` sends the same
tour request through `baseline` and `pydantic-ai` (set `HARNESSES` for others). The smoke test
runs once; each harness then gets every tour check, its own trace and its own trajectory file,
`stack-tour.<harness>.json`:

```bash
make compare    # stack tour --harness baseline --harness pydantic-ai
```

A failed check shows `FAIL` in that harness's column and its reason under the table, so a
harness Shootout does not know reads like this:

```text
  shootout     run completed                      PASS      FAIL
  x, shootout, run completed: http://shootout:8000/runs: HTTP 422: {"detail":"unknown harness 'x'; ..."}
checks passed: smoke 5/5, baseline 9/9, x 0/1
```

The stub Shootout runs one scripted plan whatever the harness, so with the stubs both columns
pass the same way. Against the real Shootout image each harness takes its own path, and the
table shows where they differ.

## 12. Logs: every service under one trace id

Every service and the `stack` CLI log JSON lines to stderr, one object per line. Each line has
`time`, `level`, `service`, `logger`, `message`, `trace_id` and `span_id`, then its own fields.
A line written while serving the tour carries the tour's trace id; a line written outside a
request has `"trace_id": null`. These are the tour's lines from `make dev` and `make tour`,
trimmed to a few keys:

```text
{"service": "stack",      "message": "trace started",      "trace_id": "2087dd481a39a26a12b15ebef0535458", "span": "stack tour"}
{"service": "ledger",     "message": "memories recalled",  "trace_id": "2087dd481a39a26a12b15ebef0535458", "tool": "recall", "memories": 3}
{"service": "gatekeeper", "message": "chunks retrieved",   "trace_id": "2087dd481a39a26a12b15ebef0535458", "k": 2, "chunks": ["c-1"]}
{"service": "ledger",     "message": "memory forgotten",   "trace_id": "2087dd481a39a26a12b15ebef0535458", "memory_id": "m-7", "removed": true}
{"service": "tape",       "message": "chat replayed",      "trace_id": "2087dd481a39a26a12b15ebef0535458", "mode": "replay"}
{"service": "shootout",   "message": "agent run finished", "trace_id": "2087dd481a39a26a12b15ebef0535458", "steps": 3}
{"service": "stack",      "message": "agent run finished", "trace_id": "2087dd481a39a26a12b15ebef0535458", "duration_ms": 283}
```

Ledger is called over MCP, so Shootout passes the trace context in the request's `_meta`.

With the stack in compose the same lines also go to Beacon's Loki. The last dashboard panel
shows them; open a line and the `trace_id` field links to the trace in Tempo. To check from the
terminal that every service's lines arrived under one trace id:

```bash
make logs
```

```text
  PASS  stack  lines under 1 trace id(s)
  PASS  tape  lines under 1 trace id(s)
  PASS  ledger  lines under 1 trace id(s)
  PASS  gatekeeper  lines under 1 trace id(s)
  PASS  shootout  lines under 1 trace id(s)
  PASS  grafana  trace_id links to Tempo
  PASS  all  one trace id shared by every service
```

The report on stdout does not change. To see only the report in a terminal, set
`STACK_LOG_LEVEL=warning` or send stderr elsewhere (`make tour 2>/dev/null`).

## Live: the same tour on Cloudflare

The stub stack also runs in one Cloudflare Container behind the project site, so the tour can
be sent through it without Docker:

```bash
make live-tour       # scripts/smoke_live.sh https://agent-stack.mr-issam-yahiaoui.workers.dev
```

It sets each `STACK_*_URL` to `/live/<service>` on the site and runs `stack tour --no-traces`.
The checks are the ones above except Beacon's trace check, since there is no Grafana in the
container. The site's Worker forwards only each service's `GET /healthz` and Shootout's
`POST /runs`; everything else under `/live/` answers 404. See
[ADR 13](adr/0013-live-stack-on-cloudflare-containers.md) for the limits.
