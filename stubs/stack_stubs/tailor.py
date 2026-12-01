"""Stub of llm-context-fit: drop whole tool records, lowest ranked first, until the prompt fits."""

import json
import math
from dataclasses import dataclass
from typing import Any


def tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


@dataclass(frozen=True, slots=True)
class Fitted:
    messages: list[dict[str, str]]
    kept: int
    removed: int
    tokens: int


def fit(system: str, user: str, records: list[dict[str, Any]], budget: int) -> Fitted:
    """Records are ranked best first; each one stays valid JSON or is removed whole."""
    kept = list(records)
    while True:
        context = "\n".join(json.dumps(r, sort_keys=True) for r in kept)
        removed = len(records) - len(kept)
        note = f"\n[context-fit: {removed} record(s) removed]" if removed else ""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{user}\n\nContext:\n{context}{note}"},
        ]
        used = sum(tokens(m["content"]) for m in messages)
        if used <= budget or not kept:
            return Fitted(messages, len(kept), removed, used)
        kept.pop()
