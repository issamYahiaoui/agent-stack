"""Human approval of destructive calls: announce what waits, and deliver a decision."""

from collections.abc import Callable

from agent_stack.application.ports import Approvals, Clock
from agent_stack.domain.approvals import ApprovalError, PendingApproval
from agent_stack.domain.checks import Check


def decide(approvals: Approvals, token: str, approve: bool) -> Check:
    verb = "approved" if approve else "refused"
    try:
        decided = approvals.decide(token, approve)
    except ApprovalError as error:
        return Check("countersign", f"call {verb}", False, str(error))
    return Check("countersign", f"call {verb}", True, decided.describe())


def announce_pending(
    approvals: Approvals,
    notify: Callable[[PendingApproval], None],
    *,
    clock: Clock,
    stop: Callable[[], bool],
    interval_seconds: float = 0.5,
) -> None:
    """Poll until `stop()`; call `notify` once each time a call starts waiting.

    The tour sends its request twice and the preview token depends only on the tool and its
    arguments, so the same token can wait twice; each hold has its own `seq` and is announced.
    """
    announced: set[tuple[str, int]] = set()
    while not stop():
        try:
            waiting = approvals.pending()
        except ApprovalError:
            waiting = ()
        current = {(p.token, p.seq) for p in waiting}
        for pending in waiting:
            if (pending.token, pending.seq) not in announced:
                notify(pending)
        announced = current
        clock.sleep(interval_seconds)
