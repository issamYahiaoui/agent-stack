# 8. Trail's score goes to Beacon as evaluation events

Status: accepted

## Context

Trail printed its score to stdout and set compose's exit code. That answers "did this run
pass" but not "how has the score moved across commits", and the score sat apart from the
traces of the run it scored. The OpenTelemetry GenAI semantic conventions (v0.1.0, the
version this repo pins) define a `gen_ai.evaluation.result` event for exactly this.

## Decision

Trail sends one `gen_ai.evaluation.result` event per assertion per trajectory, over OTLP to
Beacon, with `gen_ai.evaluation.name`, `gen_ai.evaluation.score.value` (1 or 0),
`gen_ai.evaluation.score.label` (`pass` or `fail`) and the commit as `vcs.ref.head.revision`
(OpenTelemetry's VCS attribute). The commit comes from `GIT_COMMIT`, which `make` sets from
git. Events are log records, so Beacon keeps them in Loki, where OTLP attributes become
structured metadata (dots turn into underscores). The dashboard plots the mean score per
commit over time and lists every event.

`stack evals` reads the events back through Grafana's Loki data source and fails when the
current commit has none or any of them failed. CI runs it after `make up-stubs`. Beacon has
to outlive Trail for that, so `make up` and `make up-stubs` start the services in the
background and run the tour and Trail as separate foreground steps; the services keep running
until `make down`.

## Consequences

- Quality sits beside latency and tokens in the same Grafana, per commit.
- One event per assertion is more rows than one per run, but it shows which assertion moved.
- The dashboard queries depend on Loki's naming of OTLP attributes. A test keeps the queries
  and the attribute names Trail sends in step.
- Whether the real Trail image sends these events, with these names, is unverified until the
  contract test runs against it (`trail-events` in `docs/contracts.md`).
