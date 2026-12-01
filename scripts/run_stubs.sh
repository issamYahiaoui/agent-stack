#!/usr/bin/env bash
# Start every stub as a local process (no Docker). Ports match `stack` defaults.
# Usage: scripts/run_stubs.sh [record]   Stops all stubs on Ctrl-C.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=stubs
mode="${1:-replay}"
pids=()
trap 'kill "${pids[@]}" 2>/dev/null' EXIT INT TERM
TAPE_MODE="$mode" TAPE_CASSETTE=cassettes/tour.json uv run python -m stack_stubs tape --port 8080 & pids+=($!)
uv run python -m stack_stubs ledger --port 8001 & pids+=($!)
uv run python -m stack_stubs gatekeeper --port 8002 & pids+=($!)
LEDGER_MCP_URL=http://localhost:8001/mcp GATEKEEPER_URL=http://localhost:8002 \
  LLM_BASE_URL=http://localhost:8080/v1 uv run python -m stack_stubs shootout --port 8000 & pids+=($!)
wait
