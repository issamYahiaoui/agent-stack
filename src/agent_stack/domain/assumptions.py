"""The PLACEHOLDER assumptions about the siblings, and which tour checks confirm each one.

`docs/contracts.md` lists the same IDs. A check only confirms an assumption when the tour ran
against the real sibling images; against the stubs it confirms the stubs.
"""

from dataclasses import dataclass

from agent_stack.domain.checks import Report

TRAIL_EXIT = ("trail", "exit code 0")
"""Not a tour check: Trail runs after the tour, so its exit code is passed in separately."""

TRAIL_EVENTS = ("trail", "evaluation events in Beacon")
"""Not a tour check either: `stack evals` reads them after Trail has run."""


@dataclass(frozen=True, slots=True)
class Assumption:
    id: str
    statement: str
    confirmed_by: tuple[tuple[str, str], ...]
    """(component, check name) pairs; every one must pass."""


ASSUMPTIONS: tuple[Assumption, ...] = (
    Assumption(
        "tape-service",
        "Tape image serves `GET /healthz` on port 8080",
        (("tape", "healthy"),),
    ),
    Assumption(
        "tape-replay",
        "Tape replays `TAPE_CASSETTE` in `TAPE_MODE=replay` behind `/v1/chat/completions`",
        (("tape", "replayed deterministically"), ("shootout", "run completed")),
    ),
    Assumption(
        "ledger-service",
        "Ledger image serves `GET /healthz` on port 8000 with `DATABASE_URL` set",
        (("ledger", "healthy"),),
    ),
    Assumption(
        "ledger-recall",
        "Ledger serves MCP at `/mcp` with a `recall(query)` tool",
        (("ledger", "memory recalled over MCP"),),
    ),
    Assumption(
        "ledger-forget",
        "Ledger's `forget(memory_id, reason)` tool is the destructive call",
        (("countersign", "destructive call approved"),),
    ),
    Assumption(
        "gatekeeper-service",
        "Gatekeeper image serves `GET /healthz` on port 8000 with `QDRANT_URL` set",
        (("gatekeeper", "healthy"),),
    ),
    Assumption(
        "gatekeeper-retrieve",
        "Gatekeeper's `POST /retrieve {query, k}` returns `{chunks: [...]}`, used as `retrieve`",
        (("gatekeeper", "retriever used as a tool"),),
    ),
    Assumption(
        "shootout-service",
        "Shootout image serves `GET /healthz` on port 8000",
        (("shootout", "healthy"),),
    ),
    Assumption(
        "shootout-runs",
        "Shootout's `POST /runs` returns a C1 trajectory",
        (("shootout", "run completed"), ("trail", "trajectory written for evaluation")),
    ),
    Assumption(
        "countersign-stamp",
        "`COUNTERSIGN_*` turn Countersign on; the step result carries "
        '`countersign: {status: "approved", verified: true}`',
        (("countersign", "destructive call approved"),),
    ),
    Assumption(
        "tailor-usage",
        "`CONTEXT_FIT_ENABLED` turns Tailor on; `usage.input_tokens` is the fitted prompt size",
        (("tailor", "context fitted to budget"),),
    ),
    Assumption(
        "shootout-trace",
        "Shootout continues the caller's W3C trace context",
        (("beacon", "trace visible in Beacon"),),
    ),
    Assumption(
        "beacon-service",
        "Beacon image serves `GET /api/health` on 3000 and OTLP/HTTP on 4318",
        (("beacon", "healthy"),),
    ),
    Assumption(
        "beacon-tempo",
        "Beacon serves the Tempo API `GET /api/v2/traces/{id}` on 3200",
        (("beacon", "trace visible in Beacon"),),
    ),
    Assumption(
        "beacon-span-metrics",
        "Beacon's Tempo writes span metrics (`traces_spanmetrics_*`) to Prometheus, read through "
        "the Grafana data source `prometheus`",
        (("beacon", "metrics in Beacon"),),
    ),
    Assumption(
        "trail-run",
        "Trail runs once as `run /trajectories` and exits 0 when every trajectory passes",
        (TRAIL_EXIT,),
    ),
    Assumption(
        "trail-events",
        "Trail sends one `gen_ai.evaluation.result` event per assertion over OTLP, with the "
        "commit from `GIT_COMMIT` as `vcs.ref.head.revision`; Beacon keeps them in Loki",
        (TRAIL_EVENTS,),
    ),
)


@dataclass(frozen=True, slots=True)
class Verdict:
    assumption: Assumption
    confirmed: bool


def verdicts(report: Report, trail_passed: bool, evals_passed: bool = False) -> tuple[Verdict, ...]:
    """Each assumption is confirmed when every check it names is present and passed."""
    passed = {(c.component, c.name) for c in report.checks if c.passed}
    if trail_passed:
        passed.add(TRAIL_EXIT)
    if evals_passed:
        passed.add(TRAIL_EVENTS)
    return tuple(Verdict(a, all(k in passed for k in a.confirmed_by)) for a in ASSUMPTIONS)
