"""The contract stubs, each on its own."""

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from agent_stack.adapters.contracts import RetrieveRequest, TrajectoryModel
from agent_stack.adapters.fakes import tour_trajectory
from agent_stack.domain.tour import TourTask
from stack_stubs import gatekeeper, ledger, shootout, tailor, tape, trail
from stack_stubs.approvals import (
    AmbiguousTokenError,
    AutoApprover,
    ManualApprover,
    Pending,
    UnknownTokenError,
    approver_from,
)
from stack_stubs.countersign import Countersign, Decision, NotApprovedError, Preview


def test_tape_replays_known_requests_and_refuses_unknown_ones(tmp_path: Path) -> None:
    cassette = tmp_path / "c.json"
    body = {"model": "m", "messages": [{"role": "user", "content": "hi m-1 docs/a.md"}]}
    recorder = TestClient(tape.create_app(cassette, record=True))
    recorded = recorder.post("/v1/chat/completions", json=body).json()
    player = TestClient(tape.create_app(cassette, record=False))
    assert player.post("/v1/chat/completions", json=body).json() == recorded
    miss = player.post("/v1/chat/completions", json={**body, "model": "other"})
    assert miss.status_code == 404
    assert player.get("/healthz").json()["misses"] == 1


def test_gatekeeper_ranks_by_overlap_and_respects_k() -> None:
    hits = gatekeeper.retrieve(RetrieveRequest(query="retry policy timeout", k=1)).chunks
    assert [h.id for h in hits] == ["c-1"]
    client = TestClient(gatekeeper.create_app())
    assert client.post("/retrieve", json={"query": ""}).status_code == 422


def test_ledger_scopes_memory_by_session_over_mcp() -> None:
    async def scenario() -> tuple[Any, Any]:
        async with Client(ledger.create_server(ledger.Store())) as client:
            await client.call_tool(
                "forget", {"memory_id": "m-7", "reason": "x"}, meta={"session": "a"}
            )
            a = await client.call_tool("recall", {"query": "retry policy"}, meta={"session": "a"})
            b = await client.call_tool("recall", {"query": "retry policy"}, meta={"session": "b"})
            return a.structured_content, b.structured_content

    a, b = asyncio.run(scenario())
    assert [m["id"] for m in a["memories"]] == ["m-12"]
    assert [m["id"] for m in b["memories"]] == ["m-12", "m-7"]


class _Fixed:
    name = "test"

    def __init__(self, approve: bool) -> None:
        self._approve = approve

    async def decide(self, preview: Preview) -> Decision:
        return Decision(self._approve, "fixed")


def _countersign(approve: bool) -> Countersign:
    return Countersign(b"k", _Fixed(approve))


async def _echo(args: dict[str, Any]) -> dict[str, Any]:
    return {"done": args}


def test_countersign_stamps_an_approved_call() -> None:
    cs = _countersign(True)
    preview = cs.preview("forget", {"memory_id": "m-7"})
    result = asyncio.run(cs.execute(preview, {"memory_id": "m-7"}, _echo))
    assert result["countersign"]["verified"] is True


def test_countersign_refuses_changed_arguments() -> None:
    cs = _countersign(True)
    preview = cs.preview("forget", {"memory_id": "m-7"})
    with pytest.raises(NotApprovedError, match="changed"):
        asyncio.run(cs.execute(preview, {"memory_id": "m-12"}, _echo))


def test_countersign_refuses_without_approval() -> None:
    cs = _countersign(False)
    preview = cs.preview("forget", {"memory_id": "m-7"})
    with pytest.raises(NotApprovedError, match="refused") as refused:
        asyncio.run(cs.execute(preview, {"memory_id": "m-7"}, _echo))
    assert refused.value.stamp is not None
    assert refused.value.stamp["status"] == "refused"
    assert refused.value.stamp["verified"] is False


def test_approver_from_the_environment_value() -> None:
    assert isinstance(approver_from("auto", 1), AutoApprover)
    assert isinstance(approver_from("manual", 1), ManualApprover)
    with pytest.raises(ValueError, match="auto or manual"):
        approver_from("yes", 1)


def _held_forget(
    approver: ManualApprover, decide: Callable[[ManualApprover], Any]
) -> tuple[dict[str, Any], list[Any]]:
    """Run a countersigned forget while `decide(approver)` plays the person; returns both."""
    cs = Countersign(b"k", approver)
    seen: list[Any] = []

    async def scenario() -> dict[str, Any]:
        preview = cs.preview("forget", {"memory_id": "m-7"})
        call = asyncio.create_task(cs.execute(preview, {"memory_id": "m-7"}, _echo))
        while not approver.pending() and not call.done():
            await asyncio.sleep(0)
        seen.append(approver.pending())
        seen.append(decide(approver))
        try:
            return await call
        except NotApprovedError as error:
            return {"error": str(error), "countersign": error.stamp}

    return asyncio.run(scenario()), seen


def test_manual_approver_holds_the_call_until_approved() -> None:
    result, (pending, decided) = _held_forget(
        ManualApprover(5), lambda a: a.resolve(a.pending()[0]["token"][:8], True)
    )
    assert pending[0]["seq"] == 1
    assert pending[0]["tool"] == "forget" and pending[0]["arguments"] == {"memory_id": "m-7"}
    assert decided["decision"] == "approved"
    assert result["done"] == {"memory_id": "m-7"}
    assert result["countersign"]["status"] == "approved"
    assert result["countersign"]["approver"] == "manual (stack approve)"


def test_manual_approver_refusal_never_runs_the_call() -> None:
    result, (_, decided) = _held_forget(
        ManualApprover(5), lambda a: a.resolve(a.pending()[0]["token"], False)
    )
    assert decided["decision"] == "refused"
    assert "done" not in result
    assert result["countersign"]["status"] == "refused"
    assert result["countersign"]["reason"] == "refused with stack refuse"


def test_manual_approver_refuses_when_nobody_decides() -> None:
    result, (_, decided) = _held_forget(ManualApprover(0.05), lambda _a: None)
    assert decided is None
    assert result["countersign"]["reason"] == "no decision within 0.05 s"


def test_manual_approver_rejects_unknown_short_and_ambiguous_tokens() -> None:
    approver = ManualApprover(5)

    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        for token in ("abcdef0011", "abcdef0022"):
            preview = Preview("forget", {}, token)
            approver._pending[token] = Pending(preview, loop.create_future())  # pyright: ignore[reportPrivateUsage]
        with pytest.raises(UnknownTokenError, match="at least 8"):
            approver.resolve("abc", True)
        with pytest.raises(UnknownTokenError, match="no call"):
            approver.resolve("ffffffff", True)
        with pytest.raises(AmbiguousTokenError):
            approver.resolve("abcdef00", True)
        assert approver.resolve("abcdef0022", False)["decision"] == "refused"
        assert [p["token"] for p in approver.pending()] == ["abcdef0011"]

    asyncio.run(scenario())


def test_shootout_approvals_endpoints() -> None:
    settings = shootout.Settings("http://l/mcp", "http://g", "http://t/v1", "k", "m", "manual", 1)
    client = TestClient(shootout.create_app(settings))
    assert client.get("/approvals").json() == {
        "approver": "manual (stack approve)",
        "pending": [],
    }
    assert client.post("/approvals/abcdef0011", json={"approve": True}).status_code == 404
    assert client.post("/approvals/abcdef0011", json={}).status_code == 422
    auto = TestClient(shootout.create_app(shootout.Settings("a", "b", "c", "d", "e")))
    assert auto.get("/approvals").json()["pending"] == []
    assert auto.post("/approvals/abcdef0011", json={"approve": True}).status_code == 409


@pytest.mark.parametrize("harness", ["nope", "Baseline", ""])
def test_shootout_refuses_a_harness_it_does_not_know(harness: str) -> None:
    client = TestClient(shootout.create_app(shootout.Settings("a", "b", "c", "d", "e")))
    body = {"task_id": "t", "harness": harness, "prompt": "p", "context_budget": 10}
    response = client.post("/runs", json=body)
    assert response.status_code == 422
    assert "pydantic-ai" in response.json()["detail"]


def test_shootout_knows_baseline_and_a_second_harness() -> None:
    assert {"baseline", "pydantic-ai"} <= set(shootout.HARNESSES)


def test_tailor_removes_whole_records_lowest_ranked_first() -> None:
    records = [{"id": f"r{i}", "text": "x" * 200} for i in range(5)]
    fitted = tailor.fit("sys", "question", records, budget=150)
    assert fitted.tokens <= 150
    assert fitted.removed > 0
    content = fitted.messages[1]["content"]
    assert '"id": "r0"' in content and '"id": "r4"' not in content
    assert f"{fitted.removed} record(s) removed" in content


def test_trail_scores_a_folder_of_trajectories(tmp_path: Path) -> None:
    good = tour_trajectory(TourTask(), "r1")
    model = TrajectoryModel.from_domain(good)
    model.final_answer += " (docs/retries.md)"
    (tmp_path / "ok.json").write_text(model.model_dump_json())
    assert trail.main(tmp_path) == 0
    assert (tmp_path / "trail-report.out").exists()


def test_trail_fails_on_an_empty_folder(tmp_path: Path) -> None:
    assert trail.main(tmp_path) == 1


def _provider(seen: list[httpx.Request], status: int = 200, body: object = None) -> httpx.Client:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        payload = json.loads(request.content)
        answer = body if body is not None else {**tape.respond(tape.ChatRequest(**payload))}
        return httpx.Response(status, json=answer)

    return httpx.Client(transport=httpx.MockTransport(handle))


def test_tape_records_from_a_real_provider_and_replays_without_it(tmp_path: Path) -> None:
    cassette, seen = tmp_path / "c.json", list[httpx.Request]()
    body = {"model": "tour-model", "messages": [{"role": "user", "content": "m-1 docs/a.md"}]}
    upstream = tape.Upstream("https://llm.test/v1/", "sk-secret", "real-model", _provider(seen))
    recorded = (
        TestClient(tape.create_app(cassette, record=True, responder=upstream))
        .post("/v1/chat/completions", json=body)
        .json()
    )
    assert str(seen[0].url) == "https://llm.test/v1/chat/completions"
    assert seen[0].headers["authorization"] == "Bearer sk-secret"
    assert json.loads(seen[0].content)["model"] == "real-model"
    assert recorded["model"] == "tour-model" and recorded["upstream_model"] == "real-model"
    assert "sk-secret" not in cassette.read_text()
    player = TestClient(tape.create_app(cassette, record=False))
    assert player.post("/v1/chat/completions", json=body).json() == recorded


@pytest.mark.parametrize(
    ("status", "answer", "reason"),
    [
        (401, {"error": "bad key"}, "provider answered 401"),
        (200, {"choices": []}, "not a chat completion"),
    ],
)
def test_tape_records_nothing_when_the_provider_fails(
    tmp_path: Path, status: int, answer: object, reason: str
) -> None:
    cassette = tmp_path / "c.json"
    upstream = tape.Upstream("https://llm.test/v1", "k", client=_provider([], status, answer))
    client = TestClient(tape.create_app(cassette, record=True, responder=upstream))
    body = {"model": "m", "messages": [{"role": "user", "content": "hi"}]}
    miss = client.post("/v1/chat/completions", json=body)
    assert miss.status_code == 502 and reason in miss.json()["detail"]
    assert not cassette.exists()


def test_tape_forwards_only_when_recording_with_both_url_and_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAPE_UPSTREAM_URL", "https://llm.test/v1")
    monkeypatch.delenv("TAPE_UPSTREAM_KEY", raising=False)
    assert tape.responder_from_env() is tape.respond
    monkeypatch.setenv("TAPE_UPSTREAM_KEY", "k")
    assert isinstance(tape.responder_from_env(), tape.Upstream)
