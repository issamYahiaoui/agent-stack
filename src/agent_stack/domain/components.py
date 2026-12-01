"""The series and the place each repo takes in the stack."""

from dataclasses import dataclass
from enum import StrEnum

OWNER = "issamYahiaoui"


class Role(StrEnum):
    SERVICE = "service"
    JOB = "job"
    LIBRARY = "library"
    OUTSIDE = "outside"


@dataclass(frozen=True, slots=True)
class Component:
    key: str
    emoji: str
    name: str
    repo: str
    role: Role
    part: str
    service: str | None = None
    health_path: str | None = None

    @property
    def url(self) -> str:
        return f"https://github.com/{OWNER}/{self.repo}"

    @property
    def image(self) -> str:
        return f"ghcr.io/{OWNER.lower()}/{self.repo}"


SERIES: tuple[Component, ...] = (
    Component(
        "tape",
        "📼",
        "Tape",
        "llm-replay-proxy",
        Role.SERVICE,
        "Every LLM call goes through it; tests replay a recorded cassette.",
        service="tape",
        health_path="/healthz",
    ),
    Component(
        "once", "🧰", "Once", "tool-once", Role.LIBRARY, "Defines the memory tools inside Ledger."
    ),
    Component(
        "shootout",
        "🤺",
        "Shootout",
        "agent-harness-shootout",
        Role.SERVICE,
        "Runs the agent and returns a C1 trajectory.",
        service="shootout",
        health_path="/healthz",
    ),
    Component(
        "trail",
        "👣",
        "Trail",
        "agent-trajectory-evals",
        Role.JOB,
        "Scores the trajectories the run wrote.",
        service="trail",
    ),
    Component(
        "ledger",
        "📒",
        "Ledger",
        "agent-memory-ledger",
        Role.SERVICE,
        "Memory over MCP: recall before answering, forget on request.",
        service="ledger",
        health_path="/healthz",
    ),
    Component(
        "callsift",
        "🎧",
        "Callsift",
        "callsift",
        Role.OUTSIDE,
        "Batch call classification; no agent request passes through it.",
    ),
    Component(
        "gatekeeper",
        "🚧",
        "Gatekeeper",
        "rag-pr-gate",
        Role.SERVICE,
        "The retriever the agent calls as a tool.",
        service="gatekeeper",
        health_path="/healthz",
    ),
    Component(
        "countersign",
        "✍️",
        "Countersign",
        "agent-tool-confirm",
        Role.LIBRARY,
        "Inside Shootout: destructive tool calls need a signed approval.",
    ),
    Component(
        "stopwatch",
        "⏱️",
        "Stopwatch",
        "voice-latency-bench",
        Role.OUTSIDE,
        "Voice benchmark; the stack has no voice path yet.",
    ),
    Component(
        "caller",
        "📞",
        "Caller",
        "voice-agent-evals",
        Role.OUTSIDE,
        "Voice regression tests; the stack has no voice path yet.",
    ),
    Component(
        "beacon",
        "🔦",
        "Beacon",
        "agent-observability-grafana",
        Role.SERVICE,
        "Collector and dashboards; every component sends OTLP here.",
        service="beacon",
        health_path="/api/health",
    ),
    Component(
        "tailor",
        "✂️",
        "Tailor",
        "llm-context-fit",
        Role.LIBRARY,
        "Inside Shootout: fits the prompt into the token budget.",
    ),
    Component(
        "thrift",
        "🧹",
        "Thrift",
        "prompt-cache-lint",
        Role.OUTSIDE,
        "Offline CI lint over Tape cassettes, not a runtime component.",
    ),
    Component(
        "verdict",
        "⚖️",
        "Verdict",
        "llm-decide",
        Role.OUTSIDE,
        "Used by Trail as a judge when real providers are configured.",
    ),
    Component(
        "opendoor",
        "🚪",
        "Open Door",
        "ai-crawl-readiness",
        Role.OUTSIDE,
        "Website crawler audit; unrelated to the agent request path.",
    ),
)


def by_key(key: str) -> Component:
    for component in SERIES:
        if component.key == key:
            return component
    raise KeyError(key)


def probed() -> tuple[Component, ...]:
    """Components with a long-running service and a health endpoint."""
    return tuple(c for c in SERIES if c.role is Role.SERVICE)
