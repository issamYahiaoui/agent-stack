"""Stub of agent-memory-ledger: memory tools over MCP (streamable HTTP).

Memory is scoped by the `session` key in the MCP request `_meta`, so each run starts
from the same seed and replays stay deterministic.
"""

from typing import Any

from mcp.server.mcpserver import Context, MCPServer
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

SEED: tuple[dict[str, str], ...] = (
    {
        "id": "m-12",
        "text": "Retry policy decided 2026-10-02: exponential backoff, at most 3 attempts.",
    },
    {"id": "m-7", "text": "Retry policy: no retries at all (superseded by m-12)."},
    {"id": "m-3", "text": "The on-call rotation changes every Monday."},
)


class Store:
    def __init__(self) -> None:
        self._sessions: dict[str, dict[str, dict[str, str]]] = {}
        self.log: list[dict[str, str]] = []

    def memories(self, session: str) -> dict[str, dict[str, str]]:
        return self._sessions.setdefault(session, {m["id"]: dict(m) for m in SEED})


def _session(ctx: Context) -> str:
    meta = ctx.request_context.meta or {}
    return str(meta.get("session", "default"))


def create_server(store: Store) -> MCPServer:
    server = MCPServer("ledger-stub")

    @server.tool()
    def recall(query: str, ctx: Context) -> dict[str, Any]:
        """Return memories that share a word with the query, best first."""
        words = {w.lower().strip("?.,") for w in query.split()}
        scored: list[dict[str, Any]] = []
        for memory in _sorted(store.memories(_session(ctx))):
            score = len(words & {w.lower().strip("?.,:") for w in memory["text"].split()})
            if score:
                scored.append({**memory, "score": score})
        scored.sort(key=lambda m: -m["score"])
        return {"memories": scored}

    @server.tool()
    def forget(memory_id: str, reason: str, ctx: Context) -> dict[str, Any]:
        """Delete a memory. Destructive: callers must hold an approval."""
        removed = store.memories(_session(ctx)).pop(memory_id, None)
        store.log.append({"op": "forget", "id": memory_id, "reason": reason})
        return {"forgotten": memory_id if removed else None, "reason": reason}

    @server.custom_route("/healthz", methods=["GET"])
    async def healthz(request: Request) -> Response:
        return JSONResponse({"status": "ok"})

    return server


def _sorted(memories: dict[str, dict[str, str]]) -> list[dict[str, str]]:
    return [memories[k] for k in sorted(memories)]


def create_app() -> Starlette:
    return create_server(Store()).streamable_http_app(host="0.0.0.0")
