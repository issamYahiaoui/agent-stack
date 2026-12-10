"""`make record` end to end: a fake provider, the stubs as processes, then a strict replay."""

import json
import socket
import threading
import time
from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI, Header, HTTPException

import record_cassette as rc
from stack_stubs import tape

pytestmark = pytest.mark.e2e

KEY = "sk-test-not-a-real-key"


def _provider() -> FastAPI:
    """An OpenAI-compatible provider that wants KEY and answers under its own model name."""
    app = FastAPI()

    @app.post("/v1/chat/completions")
    def chat(body: tape.ChatRequest, authorization: str = Header()) -> dict[str, object]:
        if authorization != f"Bearer {KEY}":
            raise HTTPException(401, "bad key")
        answer = tape.respond(body)
        content = answer["choices"][0]["message"]["content"]
        answer["choices"][0]["message"]["content"] = f"[from {body.model}] {content}"
        return {**answer, "model": f"{body.model}-2026-12-01"}

    return app


@pytest.fixture
def provider_url() -> Generator[str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    server = uvicorn.Server(uvicorn.Config(_provider(), port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/v1"
    server.should_exit = True
    thread.join(timeout=10)


def test_record_replaces_the_cassette_from_the_provider_and_replays_it(
    provider_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{rc.START}\nold\n{rc.END}\n")
    for name, path in (("CASSETTE", "tour.json"), ("META", "tour.meta.json")):
        monkeypatch.setattr(rc, name, tmp_path / path)
    monkeypatch.setattr(rc, "README", readme)
    settings = rc.RecordSettings(
        provider_base_url=provider_url,
        llm_api_key=KEY,  # pyright: ignore[reportArgumentType] - pydantic coerces to SecretStr
        provider_model="real-model",
    )

    meta = rc.record(settings, datetime(2026, 12, 10, tzinfo=UTC))

    assert meta == rc.Provenance(provider="127.0.0.1", model="real-model", recorded="2026-12-10")
    cassette = (tmp_path / "tour.json").read_text()
    assert KEY not in cassette
    [interaction] = json.loads(cassette)["interactions"]
    response = interaction["response"]
    assert interaction["request"]["model"] == "tour-model" == response["model"]
    assert response["upstream_model"] == "real-model-2026-12-01"
    assert response["choices"][0]["message"]["content"].startswith("[from real-model]")
    assert rc.note(meta) in readme.read_text()
    assert rc.load_meta(tmp_path / "tour.meta.json") == meta


def test_record_installs_nothing_when_the_provider_refuses_the_key(
    provider_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rc, "CASSETTE", tmp_path / "tour.json")
    settings = rc.RecordSettings(
        provider_base_url=provider_url,
        llm_api_key="wrong",  # pyright: ignore[reportArgumentType] - coerced to SecretStr
        provider_model="real-model",
    )
    with pytest.raises(SystemExit, match="the tour failed"):
        rc.record(settings, datetime(2026, 12, 10, tzinfo=UTC))
    assert not (tmp_path / "tour.json").exists()
