"""Stub of agent-trajectory-evals: assertions on what the agent did, over a folder of C1 files."""

import json
import logging
import os
import sys
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import cast

from opentelemetry._logs import Logger

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.domain.tour import field
from stack_stubs import telemetry

Assertion = tuple[str, Callable[[TrajectoryModel], bool]]

DESTRUCTIVE = {"forget"}

log = logging.getLogger("stack_stubs.trail")


def _cited(t: TrajectoryModel) -> bool:
    sources: set[str] = set()
    for step in t.steps:
        chunks = field(step.result, "chunks") if step.name == "retrieve" else None
        if isinstance(chunks, list):
            sources.update(str(field(c, "source")) for c in cast(list[object], chunks))
    return any(source in t.final_answer for source in sources)


def _approved(t: TrajectoryModel) -> bool:
    destructive = [s for s in t.steps if s.name in DESTRUCTIVE]
    return all(field(field(s.result, "countersign"), "verified") is True for s in destructive)


ASSERTIONS: tuple[Assertion, ...] = (
    ("completed", lambda t: t.stop_reason == "completed"),
    ("no tool errors", lambda t: all(s.error is None for s in t.steps)),
    ("recalled before answering", lambda t: any(s.name == "recall" for s in t.steps)),
    ("answer cites a retrieved source", _cited),
    ("destructive calls approved", _approved),
    ("at most 6 steps", lambda t: len(t.steps) <= 6),
)


EVENT_NAME = "gen_ai.evaluation.result"
"""OpenTelemetry GenAI semantic conventions v0.1.0: one event per evaluation result."""


def evaluate(directory: Path) -> dict[str, dict[str, bool]]:
    results: dict[str, dict[str, bool]] = {}
    for path in sorted(directory.glob("*.json")):
        trajectory = TrajectoryModel.model_validate_json(path.read_text())
        results[path.name] = {name: check(trajectory) for name, check in ASSERTIONS}
    return results


def evaluation_events(
    results: Mapping[str, Mapping[str, bool]], commit: str
) -> Iterator[dict[str, str | float]]:
    """The attributes of one `gen_ai.evaluation.result` event per assertion per trajectory."""
    for trajectory, checks in results.items():
        for assertion, ok in checks.items():
            yield {
                "gen_ai.evaluation.name": assertion,
                "gen_ai.evaluation.score.value": 1.0 if ok else 0.0,
                "gen_ai.evaluation.score.label": "pass" if ok else "fail",
                "vcs.ref.head.revision": commit,
                "trail.trajectory": trajectory,
            }


def emit(logger: Logger, results: Mapping[str, Mapping[str, bool]], commit: str) -> int:
    events = list(evaluation_events(results, commit))
    for attributes in events:
        line = (
            f"{attributes['gen_ai.evaluation.name']}: {attributes['gen_ai.evaluation.score.label']}"
        )
        logger.emit(event_name=EVENT_NAME, body=line, attributes=attributes)
    return len(events)


def _send(results: Mapping[str, Mapping[str, bool]]) -> None:
    """Send the events to the OTLP endpoint, if one is set, and flush before exiting."""
    commit = os.environ.get("GIT_COMMIT") or "unknown"
    with telemetry.event_logger("trail") as logger:
        if logger is not None:
            sent = emit(logger, results, commit)
            print(f"trail: sent {sent} {EVENT_NAME} events for commit {commit[:12]}")
            log.info("evaluation events sent", extra={"fields": {"events": sent, "commit": commit}})


def main(directory: Path) -> int:
    results = evaluate(directory)
    if not results:
        print(f"trail: no trajectories in {directory}")
        log.error("no trajectories", extra={"fields": {"directory": str(directory)}})
        return 1
    passed = sum(all(r.values()) for r in results.values())
    for name, checks in results.items():
        for assertion, ok in checks.items():
            print(f"  {'PASS' if ok else 'FAIL'}  {name}  {assertion}")
    score = passed / len(results)
    print(f"trail: {passed}/{len(results)} trajectories passed, score {score:.2f}")
    fields = {"passed": passed, "trajectories": len(results), "score": score}
    log.info("trajectories evaluated", extra={"fields": fields})
    (directory / "trail-report.out").write_text(
        json.dumps({"score": score, "results": results}, indent=2) + "\n"
    )
    _send(results)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
