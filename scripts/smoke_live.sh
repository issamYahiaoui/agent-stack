#!/usr/bin/env bash
# The tour against the live stack on Cloudflare: every check except Beacon's traces.
# Usage: scripts/smoke_live.sh https://agent-stack.mr-issam-yahiaoui.workers.dev
# A fresh deploy can take minutes to provision the container, so the health checks wait.
set -euo pipefail
url="${1%/}"
[ -n "$url" ] || { echo "smoke_live: no URL" >&2; exit 1; }
cd "$(dirname "$0")/.."
export STACK_TAPE_URL="$url/live/tape"
export STACK_LEDGER_URL="$url/live/ledger"
export STACK_GATEKEEPER_URL="$url/live/gatekeeper"
export STACK_SHOOTOUT_URL="$url/live/shootout"
export STACK_TRAJECTORIES_DIR="${STACK_TRAJECTORIES_DIR:-out/live}"
export STACK_WAIT_SECONDS="${STACK_WAIT_SECONDS:-600}"
uv run stack --no-color tour --no-traces --report "$STACK_TRAJECTORIES_DIR/tour.json"
