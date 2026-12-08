import pytest

from agent_stack.adapters.fakes import FakeClock, FakeEvaluationStore
from agent_stack.application.evaluations import check_evaluations
from agent_stack.cli.main import main
from agent_stack.domain.evaluations import EvaluationResult, evaluations_check, mean_score

COMMIT = "0123456789abcdef"


def _result(name: str, ok: bool) -> EvaluationResult:
    return EvaluationResult(name, 1.0 if ok else 0.0, "pass" if ok else "fail", COMMIT)


def test_events_that_all_passed_pass_the_check_with_the_score() -> None:
    check = evaluations_check([_result("completed", True), _result("cited", True)], COMMIT)
    assert check.passed
    assert check.detail == "2 events for commit 0123456789ab, score 1.00"


def test_no_events_for_the_commit_fails() -> None:
    check = evaluations_check([], COMMIT)
    assert not check.passed
    assert check.detail == f"no gen_ai.evaluation.result events for commit {COMMIT}"


def test_a_failed_assertion_fails_the_check_and_is_named() -> None:
    results = [_result("completed", True), _result("cited", False), _result("cited", False)]
    check = evaluations_check(results, COMMIT)
    assert not check.passed
    assert check.detail.endswith("score 0.33; failed: cited")
    assert mean_score([]) == 0.0


def test_the_use_case_waits_until_the_events_are_stored() -> None:
    store = FakeEvaluationStore(COMMIT, stored_after=3)
    clock = FakeClock()
    report = check_evaluations(store, COMMIT, clock, wait_seconds=10)
    assert report.passed
    assert store.polls == 4
    assert clock.t == 3


def test_the_use_case_gives_up_after_the_wait() -> None:
    clock = FakeClock()
    report = check_evaluations(FakeEvaluationStore("other"), COMMIT, clock, wait_seconds=5)
    assert not report.passed
    assert clock.t == 5


def test_the_use_case_reports_a_failed_assertion() -> None:
    store = FakeEvaluationStore(COMMIT, failed=frozenset({"completed"}))
    assert not check_evaluations(store, COMMIT, FakeClock()).passed


def test_stack_evals_takes_the_commit_from_git_commit(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GIT_COMMIT", COMMIT)
    assert main(["--no-color", "evals", "--fake"]) == 0
    assert "3 events for commit 0123456789ab, score 1.00" in capsys.readouterr().out
