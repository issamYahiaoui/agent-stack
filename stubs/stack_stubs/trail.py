"""Stub of agent-trajectory-evals: assertions on what the agent did, over a folder of C1 files."""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.domain.tour import field

Assertion = tuple[str, Callable[[TrajectoryModel], bool]]

DESTRUCTIVE = {"forget"}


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


def evaluate(directory: Path) -> dict[str, dict[str, bool]]:
    results: dict[str, dict[str, bool]] = {}
    for path in sorted(directory.glob("*.json")):
        trajectory = TrajectoryModel.model_validate_json(path.read_text())
        results[path.name] = {name: check(trajectory) for name, check in ASSERTIONS}
    return results


def main(directory: Path) -> int:
    results = evaluate(directory)
    if not results:
        print(f"trail: no trajectories in {directory}")
        return 1
    passed = sum(all(r.values()) for r in results.values())
    for name, checks in results.items():
        for assertion, ok in checks.items():
            print(f"  {'PASS' if ok else 'FAIL'}  {name}  {assertion}")
    score = passed / len(results)
    print(f"trail: {passed}/{len(results)} trajectories passed, score {score:.2f}")
    (directory / "trail-report.out").write_text(
        json.dumps({"score": score, "results": results}, indent=2) + "\n"
    )
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
