"""The tour: one request followed through every component, and what it must show."""

from collections.abc import Sized
from dataclasses import dataclass
from typing import cast

from agent_stack.domain.checks import Check
from agent_stack.domain.trajectory import Step, StopReason, Trajectory


@dataclass(frozen=True, slots=True)
class TourTask:
    """The request the tour sends, and the tool names the stack is expected to use."""

    task_id: str = "stack-tour"
    harness: str = "baseline"
    prompt: str = (
        "What did we decide about the retry policy? "
        "Answer from memory and the docs, and forget the outdated note about it."
    )
    memory_tool: str = "recall"
    retriever_tool: str = "retrieve"
    destructive_tools: tuple[str, ...] = ("forget",)
    context_budget: int = 2048


def check_tour(trajectory: Trajectory, task: TourTask) -> tuple[Check, ...]:
    return (
        _completed(trajectory),
        _memory(trajectory, task),
        _retriever(trajectory, task),
        _countersigned(trajectory, task),
        _context_fitted(trajectory, task),
    )


def check_replay(first: Trajectory, second: Trajectory) -> Check:
    same = first.replay_signature() == second.replay_signature()
    detail = (
        "two runs produced the same steps, answer and usage"
        if same
        else "two runs differ: the LLM calls are not being replayed"
    )
    return Check("tape", "replayed deterministically", same, detail)


def _completed(t: Trajectory) -> Check:
    ok = t.stop_reason is StopReason.COMPLETED and bool(t.final_answer.strip())
    return Check(
        "shootout",
        "run completed",
        ok,
        f"stop_reason={t.stop_reason}, {len(t.steps)} steps, {len(t.final_answer)} chars of answer",
    )


def _memory(t: Trajectory, task: TourTask) -> Check:
    calls = t.calls(task.memory_tool)
    ok = any(c.error is None and _non_empty(c.result) for c in calls)
    return Check(
        "ledger", "memory recalled over MCP", ok, f"{len(calls)} call(s) to {task.memory_tool}"
    )


def _retriever(t: Trajectory, task: TourTask) -> Check:
    calls = t.calls(task.retriever_tool)
    chunks = sum(len(_chunks(c.result)) for c in calls if c.error is None)
    return Check(
        "gatekeeper",
        "retriever used as a tool",
        chunks > 0,
        f"{len(calls)} call(s) to {task.retriever_tool}, {chunks} chunk(s) cited",
    )


def _countersigned(t: Trajectory, task: TourTask) -> Check:
    destructive = [s for s in t.steps if s.name in task.destructive_tools]
    unsigned = [_unsigned(s) for s in destructive if not _approved(s.result)]
    ok = bool(destructive) and not unsigned
    if ok:
        stamps = (field(s.result, "countersign") for s in destructive)
        by = ", ".join(sorted({str(field(stamp, "approver")) for stamp in stamps}))
        detail = f"{len(destructive)} destructive call(s), all approved and verified by {by}"
    else:
        detail = "destructive calls without a verified approval: " + (
            ", ".join(unsigned) or "none made"
        )
    return Check("countersign", "destructive call approved", ok, detail)


def _context_fitted(t: Trajectory, task: TourTask) -> Check:
    used = t.usage.input_tokens
    ok = 0 < used <= task.context_budget
    return Check(
        "tailor",
        "context fitted to budget",
        ok,
        f"{used} input tokens against a budget of {task.context_budget}",
    )


def field(value: object, key: str) -> object:
    """Read a key from a JSON object; anything else has no fields."""
    if isinstance(value, dict):
        return cast(dict[str, object], value).get(key)
    return None


def _non_empty(result: object) -> bool:
    if isinstance(result, dict | list | str):
        return len(cast(Sized, result)) > 0
    return result is not None


def _chunks(result: object) -> list[object]:
    chunks = field(result, "chunks")
    return cast(list[object], chunks) if isinstance(chunks, list) else []


def _unsigned(step: Step) -> str:
    stamp = field(step.result, "countersign")
    if field(stamp, "status") == "refused":
        return f"{step.name} (refused: {field(stamp, 'reason') or 'no reason given'})"
    return step.name


def _approved(result: object) -> bool:
    stamp = field(result, "countersign")
    return field(stamp, "status") == "approved" and field(stamp, "verified") is True
