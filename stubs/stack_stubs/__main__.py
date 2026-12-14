"""python -m stack_stubs <role> [--port N] | trail <dir>"""

import argparse
import sys
from pathlib import Path

import uvicorn

from agent_stack.adapters.logs import configure_logging
from stack_stubs import telemetry

ROLES = ("tape", "ledger", "gatekeeper", "shootout", "trail")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="stack_stubs")
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("directory", nargs="?", default="/trajectories")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    configure_logging(args.role)
    if args.role == "trail":
        from stack_stubs.trail import main as trail  # noqa: PLC0415 - role-specific import

        return trail(Path(args.directory))
    telemetry.setup(args.role)
    uvicorn.run(
        _app_factory(args.role),
        host="0.0.0.0",
        port=args.port,
        factory=True,
        log_level="warning",
        log_config=None,  # uvicorn's own records go through the JSON lines set up above
        access_log=False,  # each route logs its own line, inside its trace
    )
    return 0


def _app_factory(role: str) -> str:
    return {
        "tape": "stack_stubs.tape:app_from_env",
        "ledger": "stack_stubs.ledger:create_app",
        "gatekeeper": "stack_stubs.gatekeeper:create_app",
        "shootout": "stack_stubs.shootout:create_app",
    }[role]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
