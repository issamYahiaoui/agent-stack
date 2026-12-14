"""Stub of agent-harness-shootout: a scripted agent that returns a C1 trajectory.

Plan: recall from Ledger over MCP, retrieve from Gatekeeper, forget outdated memories
through Countersign, fit the context with Tailor, answer through Tape (contract C4).
"""

import logging
import os
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from mcp import Client
from mcp_types import RequestParamsMeta
from opentelemetry.trace import SpanKind

from agent_stack.adapters.contracts import ApprovalDecision, RunRequest
from stack_stubs.approvals import (
    AmbiguousTokenError,
    ManualApprover,
    UnknownTokenError,
    approver_from,
)
from stack_stubs.countersign import Countersign, NotApprovedError
from stack_stubs.tailor import fit
from stack_stubs.telemetry import mark_error, outgoing_headers, server_span, tracer

log = logging.getLogger("stack_stubs.shootout")

SYSTEM = "Answer from the memories and documents in the context. Cite their ids."

HARNESSES = ("baseline", "pydantic-ai", "langgraph", "openai-agents", "claude-agent-sdk")
"""Shootout's harness names (PLACEHOLDER, see docs/contracts.md). The stub runs the same
scripted plan for each; it only refuses a name Shootout would not know."""


@dataclass(frozen=True, slots=True)
class Settings:
    ledger_mcp_url: str
    gatekeeper_url: str
    llm_base_url: str
    llm_api_key: str
    model: str
    approver: str = "auto"
    approval_timeout_seconds: float = 300.0

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            ledger_mcp_url=os.environ.get("LEDGER_MCP_URL", "http://ledger:8000/mcp"),
            gatekeeper_url=os.environ.get("GATEKEEPER_URL", "http://gatekeeper:8000"),
            llm_base_url=os.environ.get("LLM_BASE_URL", "http://tape:8080/v1"),
            llm_api_key=os.environ.get("LLM_API_KEY", "replay"),
            model=os.environ.get("LLM_MODEL", "tour-model"),
            approver=os.environ.get("COUNTERSIGN_APPROVER", "auto"),
            approval_timeout_seconds=float(os.environ.get("COUNTERSIGN_APPROVAL_TIMEOUT", "300")),
        )


@dataclass
class Recorder:
    steps: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])

    async def tool(
        self,
        name: str,
        arguments: dict[str, Any],
        call: Callable[[], Awaitable[dict[str, Any]]],
    ) -> dict[str, Any]:
        start = time.perf_counter()
        error: str | None = None
        result: dict[str, Any] = {}
        with tracer().start_as_current_span(
            f"execute_tool {name}",
            attributes={"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name},
        ) as span:
            try:
                result = await call()
            except NotApprovedError as exc:
                error = str(exc)
                log.warning("tool call refused", extra={"fields": {"tool": name, "error": error}})
                result = {"countersign": exc.stamp} if exc.stamp else {}
                mark_error(span, exc)
            except httpx.HTTPError as exc:
                error = str(exc)
                log.error("tool call failed", extra={"fields": {"tool": name, "error": error}})
                mark_error(span, exc)
        self.steps.append(
            {
                "index": len(self.steps),
                "type": "tool_call",
                "name": name,
                "arguments": arguments,
                "result": result,
                "error": error,
                "duration_ms": round((time.perf_counter() - start) * 1000),
            }
        )
        return result


async def run_agent(
    body: RunRequest, settings: Settings, countersign: Countersign, http: httpx.AsyncClient
) -> dict[str, Any]:
    started = time.perf_counter()
    run_id = uuid.uuid4().hex
    query = body.prompt.split("?")[0] + "?"
    rec = Recorder()
    async with Client(settings.ledger_mcp_url) as ledger:

        async def mcp(tool: str, args: dict[str, Any]) -> dict[str, Any]:
            # The W3C trace context rides in `_meta`, so Ledger logs under this trace.
            meta = RequestParamsMeta(session=run_id, **outgoing_headers())
            result = await ledger.call_tool(tool, args, meta=meta)
            return dict(result.structured_content or {})

        memories = (
            await rec.tool("recall", {"query": query}, lambda: mcp("recall", {"query": query}))
        ).get("memories", [])

        async def gatekeeper() -> dict[str, Any]:
            response = await http.post(
                f"{settings.gatekeeper_url}/retrieve",
                json={"query": query, "k": 2},
                headers=outgoing_headers(),
            )
            response.raise_for_status()
            return dict(response.json())

        chunks = await rec.tool("retrieve", {"query": query, "k": 2}, gatekeeper)
        outdated = [m for m in memories if "superseded" in m["text"]]
        if "forget" in body.prompt.lower():
            for memory in outdated:
                args = {"memory_id": memory["id"], "reason": "superseded"}
                preview = countersign.preview("forget", args)
                await rec.tool(
                    "forget",
                    args,
                    lambda a=args, p=preview: countersign.execute(
                        p, a, lambda approved: mcp("forget", approved)
                    ),
                )

    current = [m for m in memories if m not in outdated]
    records = [*current, *chunks.get("chunks", [])]
    fitted = fit(SYSTEM, body.prompt, records, body.context_budget)
    completion = await _chat(http, settings, fitted.messages)
    usage = completion.get("usage", {})
    fields = {"harness": body.harness, "run_id": run_id, "steps": len(rec.steps)}
    log.info("agent run finished", extra={"fields": fields})
    return {
        "schema_version": "1",
        "run_id": run_id,
        "task_id": body.task_id,
        "harness": body.harness,
        "model": completion.get("model", settings.model),
        "steps": rec.steps,
        "final_answer": completion["choices"][0]["message"]["content"],
        "stop_reason": "completed",
        "usage": {
            "input_tokens": usage.get("prompt_tokens", fitted.tokens),
            "output_tokens": usage.get("completion_tokens", 0),
            "cached_tokens": 0,
            "cost_usd": 0.0,
        },
        "duration_ms": round((time.perf_counter() - started) * 1000),
    }


async def _chat(
    http: httpx.AsyncClient, settings: Settings, messages: list[dict[str, str]]
) -> dict[str, Any]:
    attributes = {"gen_ai.operation.name": "chat", "gen_ai.request.model": settings.model}
    with tracer().start_as_current_span(
        f"chat {settings.model}", kind=SpanKind.CLIENT, attributes=attributes
    ) as span:
        response = await http.post(
            f"{settings.llm_base_url}/chat/completions",
            json={"model": settings.model, "messages": messages, "temperature": 0.0},
            headers={"authorization": f"Bearer {settings.llm_api_key}", **outgoing_headers()},
        )
        response.raise_for_status()
        completion: dict[str, Any] = response.json()
        usage = completion.get("usage", {})
        span.set_attribute("gen_ai.usage.input_tokens", usage.get("prompt_tokens", 0))
        span.set_attribute("gen_ai.usage.output_tokens", usage.get("completion_tokens", 0))
        return completion


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="shootout (stub)")
    config = settings or Settings.from_env()
    approver = approver_from(config.approver, config.approval_timeout_seconds)
    countersign = Countersign(
        secret=os.environ.get("COUNTERSIGN_SECRET", "stub-secret").encode(),
        approver=approver,
    )

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/approvals")
    def approvals() -> dict[str, Any]:
        """Destructive calls waiting for a person (always empty with the auto approver)."""
        pending = approver.pending() if isinstance(approver, ManualApprover) else []
        return {"approver": approver.name, "pending": pending}

    @app.post("/approvals/{token}")
    def decide(token: str, body: ApprovalDecision) -> dict[str, Any]:
        if not isinstance(approver, ManualApprover):
            raise HTTPException(409, "COUNTERSIGN_APPROVER is auto: nothing waits for a person")
        try:
            return approver.resolve(token, body.approve)
        except UnknownTokenError as exc:
            raise HTTPException(404, str(exc)) from exc
        except AmbiguousTokenError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/runs")
    async def runs(body: RunRequest, request: Request) -> dict[str, Any]:
        if body.harness not in HARNESSES:
            raise HTTPException(
                422, f"unknown harness {body.harness!r}; known: {', '.join(HARNESSES)}"
            )
        attributes = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": body.harness}
        with server_span(f"invoke_agent {body.harness}", request.headers, **attributes):
            async with httpx.AsyncClient(timeout=30.0) as http:
                try:
                    return await run_agent(body, config, countersign, http)
                except httpx.HTTPError as exc:
                    log.error("agent run failed", extra={"fields": {"error": str(exc)}})
                    raise HTTPException(502, f"upstream failed: {exc}") from exc

    return app
