"""Stub of rag-pr-gate: a keyword retriever over three documents."""

import logging
from typing import Any

from fastapi import FastAPI, Request

from agent_stack.adapters.contracts import Chunk, RetrieveRequest, RetrieveResponse
from stack_stubs.telemetry import server_span

log = logging.getLogger("stack_stubs.gatekeeper")

CORPUS: tuple[Chunk, ...] = (
    Chunk(
        id="c-1",
        source="docs/retries.md",
        score=0.0,
        text="Retry policy: exponential backoff starting at 200 ms, at most 3 attempts.",
    ),
    Chunk(
        id="c-2",
        source="docs/timeouts.md",
        score=0.0,
        text="Every outbound call has a 10 second timeout.",
    ),
    Chunk(
        id="c-3",
        source="docs/oncall.md",
        score=0.0,
        text="On-call hands over every Monday at 09:00.",
    ),
)


def _words(text: str) -> set[str]:
    return {w.lower().strip("?.,:") for w in text.split()}


def retrieve(body: RetrieveRequest) -> RetrieveResponse:
    query = _words(body.query)
    scored = [
        c.model_copy(update={"score": round(len(query & _words(c.text)) / len(query), 3)})
        for c in CORPUS
    ]
    hits = sorted((c for c in scored if c.score > 0), key=lambda c: (-c.score, c.id))
    return RetrieveResponse(chunks=hits[: body.k])


def create_app() -> FastAPI:
    app = FastAPI(title="gatekeeper (stub)")

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        return {"status": "ok", "documents": len(CORPUS)}

    @app.post("/retrieve")
    def retrieve_route(body: RetrieveRequest, request: Request) -> RetrieveResponse:
        with server_span("retrieve", request.headers):
            response = retrieve(body)
            fields = {"k": body.k, "chunks": [c.id for c in response.chunks]}
            log.info("chunks retrieved", extra={"fields": fields})
            return response

    return app
