"""Stub of llm-replay-proxy: an OpenAI-compatible endpoint that replays a cassette.

Replay is strict: a request whose canonical body is not in the cassette gets 404.
TAPE_MODE=record answers from a deterministic local responder and appends to the cassette.
"""

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from stack_stubs.telemetry import server_span


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[Message] = Field(min_length=1)
    temperature: float = 0.0


def request_key(body: ChatRequest) -> str:
    canonical = json.dumps(body.model_dump(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class Cassette:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.interactions: dict[str, dict[str, Any]] = {}
        if path.exists():
            data = json.loads(path.read_text())
            self.interactions = {i["request_sha256"]: i for i in data["interactions"]}

    def save(self) -> None:
        body = {
            "version": 1,
            "interactions": sorted(self.interactions.values(), key=lambda i: i["request_sha256"]),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(body, indent=2) + "\n")


def respond(body: ChatRequest) -> dict[str, Any]:
    """Deterministic stand-in for a real provider, used only when recording."""
    text = " ".join(m.content for m in body.messages)
    memories = sorted(set(re.findall(r"\bm-\d+\b", text)))
    sources = sorted(set(re.findall(r"docs/[\w./-]+\.md", text)))
    answer = (
        f"Retries use exponential backoff capped at 3 attempts "
        f"(memories {', '.join(memories)}; sources {', '.join(sources)}). "
        f"The outdated note was forgotten after approval."
    )
    prompt_tokens = sum(len(m.content) for m in body.messages) // 4
    return {
        "id": "chatcmpl-tape",
        "object": "chat.completion",
        "model": body.model,
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": answer},
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": len(answer) // 4,
            "total_tokens": prompt_tokens + len(answer) // 4,
        },
    }


def create_app(cassette_path: Path, record: bool) -> FastAPI:
    app = FastAPI(title="tape (stub)")
    cassette = Cassette(cassette_path)
    stats = {"replayed": 0, "recorded": 0, "misses": 0}

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        return {
            "status": "ok",
            "mode": "record" if record else "replay",
            "interactions": len(cassette.interactions),
            **stats,
        }

    @app.post("/v1/chat/completions")
    def chat(body: ChatRequest, request: Request) -> dict[str, Any]:
        key = request_key(body)
        with server_span("tape replay", request.headers, **{"tape.request_sha256": key}):
            if key in cassette.interactions:
                stats["replayed"] += 1
                return cassette.interactions[key]["response"]
            if not record:
                stats["misses"] += 1
                raise HTTPException(404, f"no recording for request {key[:12]}")
            response = respond(body)
            cassette.interactions[key] = {
                "request_sha256": key,
                "request": body.model_dump(),
                "response": response,
            }
            cassette.save()
            stats["recorded"] += 1
            return response

    return app


def app_from_env() -> FastAPI:
    path = Path(os.environ.get("TAPE_CASSETTE", "/cassettes/tour.json"))
    return create_app(path, os.environ.get("TAPE_MODE", "replay") == "record")
