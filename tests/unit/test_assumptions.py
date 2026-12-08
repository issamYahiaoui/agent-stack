import re
from pathlib import Path

from agent_stack.adapters.files import read_report
from agent_stack.cli.main import main
from agent_stack.domain.assumptions import ASSUMPTIONS, TRAIL_EVENTS, TRAIL_EXIT, verdicts
from agent_stack.domain.checks import Check, Report

ROOT = Path(__file__).parents[2]


def _checks_named() -> set[tuple[str, str]]:
    return {pair for a in ASSUMPTIONS for pair in a.confirmed_by}


def _report(failing: frozenset[tuple[str, str]] = frozenset()) -> Report:
    pairs = sorted(_checks_named() - {TRAIL_EXIT, TRAIL_EVENTS})
    return Report("tour", tuple(Check(c, n, (c, n) not in failing, "") for c, n in pairs))


def test_every_assumption_confirmed_when_tour_trail_and_evals_pass() -> None:
    assert all(v.confirmed for v in verdicts(_report(), trail_passed=True, evals_passed=True))


def test_a_failing_check_leaves_only_its_assumptions_unconfirmed() -> None:
    result = verdicts(
        _report(frozenset({("gatekeeper", "retriever used as a tool")})),
        trail_passed=True,
        evals_passed=True,
    )
    assert [v.assumption.id for v in result if not v.confirmed] == ["gatekeeper-retrieve"]


def test_trail_assumption_needs_trail_exit() -> None:
    result = verdicts(_report(), trail_passed=False, evals_passed=True)
    assert [v.assumption.id for v in result if not v.confirmed] == ["trail-run"]


def test_trail_events_assumption_needs_stack_evals() -> None:
    result = verdicts(_report(), trail_passed=True)
    assert [v.assumption.id for v in result if not v.confirmed] == ["trail-events"]


def test_a_missing_check_does_not_confirm() -> None:
    assert not any(v.confirmed for v in verdicts(Report("tour", ()), trail_passed=False))


def test_assumptions_name_checks_the_fake_tour_runs(tmp_path: Path) -> None:
    assert main(["--no-color", "tour", "--fake", "--report", str(tmp_path / "tour.json")]) == 0
    report = read_report(tmp_path / "tour.json")
    produced = {(c.component, c.name) for c in report.checks} | {TRAIL_EXIT, TRAIL_EVENTS}
    assert _checks_named() <= produced


def test_contracts_doc_lists_every_assumption_id_once() -> None:
    doc = (ROOT / "docs" / "contracts.md").read_text()
    rows = re.findall(r"^\| `([a-z-]+)` \| (PLACEHOLDER|verified) \|", doc, re.MULTILINE)
    assert sorted(i for i, _ in rows) == sorted(a.id for a in ASSUMPTIONS)
