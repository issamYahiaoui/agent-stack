from dataclasses import replace

from agent_stack.adapters.fakes import tour_trajectory
from agent_stack.domain.tour import TourTask, check_replay, check_tour
from agent_stack.domain.trajectory import StopReason, Trajectory, Usage

TASK = TourTask()


def _failed(trajectory: Trajectory) -> set[str]:
    return {c.component for c in check_tour(trajectory, TASK) if not c.passed}


def test_the_reference_trajectory_passes_every_check() -> None:
    assert _failed(tour_trajectory(TASK, "r1")) == set()


def test_a_run_without_memory_recall_fails_ledger() -> None:
    t = tour_trajectory(TASK, "r1")
    t = replace(t, steps=tuple(s for s in t.steps if s.name != TASK.memory_tool))
    assert _failed(t) == {"ledger"}


def test_a_retrieval_with_no_chunks_fails_gatekeeper() -> None:
    t = tour_trajectory(TASK, "r1")
    steps = tuple(
        replace(s, result={"chunks": []}) if s.name == TASK.retriever_tool else s for s in t.steps
    )
    assert _failed(replace(t, steps=steps)) == {"gatekeeper"}


def test_an_unapproved_destructive_call_fails_countersign() -> None:
    t = tour_trajectory(TASK, "r1")
    steps = tuple(
        replace(s, result={"forgotten": "m-7"}) if s.name == "forget" else s for s in t.steps
    )
    assert _failed(replace(t, steps=steps)) == {"countersign"}


def test_an_approval_that_was_not_verified_fails_countersign() -> None:
    t = tour_trajectory(TASK, "r1")
    stamp = {"countersign": {"status": "approved", "verified": False}}
    steps = tuple(replace(s, result=stamp) if s.name == "forget" else s for s in t.steps)
    assert _failed(replace(t, steps=steps)) == {"countersign"}


def test_no_destructive_call_at_all_fails_countersign() -> None:
    t = tour_trajectory(TASK, "r1")
    t = replace(t, steps=tuple(s for s in t.steps if s.name != "forget"))
    assert _failed(t) == {"countersign"}


def test_a_prompt_over_budget_fails_tailor() -> None:
    t = replace(tour_trajectory(TASK, "r1"), usage=Usage(input_tokens=TASK.context_budget + 1))
    assert _failed(t) == {"tailor"}


def test_a_run_that_hit_the_step_limit_fails_shootout() -> None:
    t = replace(tour_trajectory(TASK, "r1"), stop_reason=StopReason.STEP_LIMIT)
    assert _failed(t) == {"shootout"}


def test_replay_ignores_ids_and_timings() -> None:
    first = tour_trajectory(TASK, "r1")
    second = replace(tour_trajectory(TASK, "r2"), duration_ms=999)
    assert check_replay(first, second).passed


def test_replay_fails_when_the_answer_changes() -> None:
    first = tour_trajectory(TASK, "r1")
    second = replace(first, final_answer="something else")
    check = check_replay(first, second)
    assert not check.passed
    assert check.component == "tape"


def test_a_refused_destructive_call_fails_countersign_and_says_why() -> None:
    t = tour_trajectory(TASK, "r1")
    stamp = {"countersign": {"status": "refused", "verified": False, "reason": "refused by Ada"}}
    steps = tuple(replace(s, result=stamp) if s.name == "forget" else s for s in t.steps)
    check = next(c for c in check_tour(replace(t, steps=steps), TASK) if not c.passed)
    assert check.component == "countersign"
    assert check.detail.endswith("forget (refused: refused by Ada)")


def test_the_countersign_check_names_the_approver() -> None:
    check = next(
        c for c in check_tour(tour_trajectory(TASK, "r1"), TASK) if c.component == "countersign"
    )
    assert check.detail.endswith("verified by fake")
