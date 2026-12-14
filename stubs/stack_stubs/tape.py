"""Stub of llm-replay-proxy: an OpenAI-compatible endpoint that replays a cassette.

Replay is strict: a request whose canonical body is not in the cassette gets 404.
TAPE_MODE=record appends each new interaction to the cassette. The answer comes from a real
OpenAI-compatible provider when TAPE_UPSTREAM_URL and TAPE_UPSTREAM_KEY are set, otherwise from
a deterministic local responder.
"""

import hashlib
import json
import logging
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from stack_stubs.telemetry import server_span

log = logging.getLogger("stack_stubs.tape")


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


Responder = Callable[[ChatRequest], dict[str, Any]]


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


class _Choice(BaseModel):
    message: Message


class _Completion(BaseModel):
    """The part of a provider's answer the stack reads; anything else is kept as sent."""

    choices: list[_Choice] = Field(min_length=1)


class UpstreamError(Exception):
    """The provider refused or answered something that is not a chat completion."""


class Upstream:
    """Forwards a request to a real OpenAI-compatible provider while recording.

    The client keeps asking for its own model name (the cassette is keyed by the request), and
    the provider is asked for ``model``. The recorded answer reports the requested name, so a
    replay looks the same to the client; the provider's own name stays in ``upstream_model``.
    The API key is sent in the header only and never written to the cassette.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.url = f"{base_url.rstrip('/')}/chat/completions"
        self._key = api_key
        self.model = model
        self._client = client or httpx.Client(timeout=120)

    def __call__(self, body: ChatRequest) -> dict[str, Any]:
        payload = {**body.model_dump(), "model": self.model or body.model}
        try:
            response = self._client.post(
                self.url, json=payload, headers={"authorization": f"Bearer {self._key}"}
            )
        except httpx.HTTPError as e:
            raise UpstreamError(f"provider unreachable: {type(e).__name__}") from e
        if response.is_error:
            raise UpstreamError(f"provider answered {response.status_code}")
        try:
            completion: dict[str, Any] = response.json()
            _Completion.model_validate(completion)
        except (ValueError, ValidationError) as e:
            raise UpstreamError("provider answer is not a chat completion") from e
        return {
            **completion,
            "model": body.model,
            "upstream_model": completion.get("model", payload["model"]),
        }


def responder_from_env() -> Responder:
    url, key = os.environ.get("TAPE_UPSTREAM_URL"), os.environ.get("TAPE_UPSTREAM_KEY")
    if url and key:
        return Upstream(url, key, os.environ.get("TAPE_UPSTREAM_MODEL") or None)
    return respond


def create_app(cassette_path: Path, record: bool, responder: Responder = respond) -> FastAPI:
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
            fields = {"request_sha256": key[:12], "mode": "record" if record else "replay"}
            if key in cassette.interactions:
                log.info("chat replayed", extra={"fields": fields})
                stats["replayed"] += 1
                return cassette.interactions[key]["response"]
            if not record:
                log.warning("no recording", extra={"fields": fields})
                stats["misses"] += 1
                raise HTTPException(404, f"no recording for request {key[:12]}")
            try:
                response = responder(body)
            except UpstreamError as e:
                raise HTTPException(502, str(e)) from e
            cassette.interactions[key] = {
                "request_sha256": key,
                "request": body.model_dump(),
                "response": response,
            }
            cassette.save()
            log.info("chat recorded", extra={"fields": fields})
            stats["recorded"] += 1
            return response

    return app


def app_from_env() -> FastAPI:
    path = Path(os.environ.get("TAPE_CASSETTE", "/cassettes/tour.json"))
    record = os.environ.get("TAPE_MODE", "replay") == "record"
    return create_app(path, record, responder_from_env() if record else respond)
