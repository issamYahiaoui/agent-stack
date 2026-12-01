"""The contract stubs, each on its own."""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from agent_stack.adapters.contracts import RetrieveRequest, TrajectoryModel
from agent_stack.adapters.fakes import tour_trajectory
from agent_stack.domain.tour import TourTask
from stack_stubs import gatekeeper, ledger, tailor, tape, trail
from stack_stubs.countersign import Countersign, NotApprovedError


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


def _countersign(approve: bool) -> Countersign:
    return Countersign(b"k", lambda _p: approve, "test")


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
    with pytest.raises(NotApprovedError, match="refused"):
        asyncio.run(cs.execute(preview, {"memory_id": "m-7"}, _echo))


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
