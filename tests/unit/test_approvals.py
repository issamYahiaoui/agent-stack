from agent_stack.adapters.fakes import FakeApprovals, FakeClock
from agent_stack.application.approvals import announce_pending, decide
from agent_stack.cli.render import pending_text
from agent_stack.domain.approvals import PendingApproval

HELD = PendingApproval("abcdef0123456789", "forget", {"memory_id": "m-7"})
DOWN = PendingApproval("unreachable", "forget")


def test_a_decision_is_reported_as_a_check() -> None:
    approvals = FakeApprovals()
    check = decide(approvals, "abcdef01", approve=False)
    assert check.passed and check.name == "call refused"
    assert check.detail == 'forget {"memory_id": "m-7"}'
    assert approvals.decisions == [("abcdef01", False)]


def test_a_decision_nobody_waits_for_fails() -> None:
    check = decide(FakeApprovals(), "ffffffff", approve=True)
    assert not check.passed and "no call is waiting" in check.detail


def _announced(polls: list[tuple[PendingApproval, ...]]) -> list[str]:
    seen: list[str] = []
    rounds = len(polls)
    clock = FakeClock()
    announce_pending(
        FakeApprovals(polls),
        lambda p: seen.append(p.short_token),
        clock=clock,
        stop=lambda: clock.now() >= rounds * 0.5,
    )
    return seen


def test_each_waiting_call_is_announced_once_while_it_waits() -> None:
    assert _announced([(), (HELD,), (HELD,), (HELD,)]) == ["abcdef012345"]


def test_the_same_call_waiting_again_is_announced_again() -> None:
    assert _announced([(HELD,), (), (HELD,)]) == ["abcdef012345", "abcdef012345"]


def test_the_same_call_held_again_between_polls_is_announced_again() -> None:
    again = PendingApproval(HELD.token, HELD.tool, HELD.arguments, seq=2)
    assert _announced([(HELD,), (again,)]) == ["abcdef012345", "abcdef012345"]


def test_an_unreachable_queue_does_not_stop_the_watch() -> None:
    assert _announced([(DOWN,), (HELD,)]) == ["abcdef012345"]


def test_the_pending_call_is_shown_with_both_commands() -> None:
    text = pending_text(HELD)
    assert 'forget {"memory_id": "m-7"}' in text
    assert "stack approve abcdef012345" in text and "stack refuse abcdef012345" in text
