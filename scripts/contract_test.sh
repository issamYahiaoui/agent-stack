#!/usr/bin/env bash
# Contract test: run the real stack (`make up`, published sibling images), then report which
# PLACEHOLDER assumptions in docs/contracts.md the run confirms. Exits 0 only when every tour
# check and Trail pass. Needs a registry login that can pull the sibling images.
#   scripts/contract_test.sh [output directory]
set -uo pipefail

out="${1:-out/contract}"
mkdir -p "$out"

# Pull first, so a missing image or a bad login fails here with a clear message.
if ! docker compose pull --ignore-buildable --quiet; then
  echo "contract test: could not pull the sibling images (check the registry login)" >&2
  exit 1
fi
docker compose images --format json > "$out/images.json" 2>/dev/null || true

make up
trail_exit=$?

stack_container="$(docker compose ps --all --quiet stack)"
if [ -z "$stack_container" ] || ! docker cp "$stack_container:/work/out/tour.json" "$out/tour.json"; then
  echo "contract test: the stack service wrote no tour report" >&2
  exit 1
fi

# Trail's gen_ai.evaluation.result events for this commit, read back from Beacon.
make evals
evals_exit=$?

args=()
[ "$trail_exit" -eq 0 ] && args+=(--trail-passed)
[ "$evals_exit" -eq 0 ] && args+=(--evals-passed)
uv run stack contracts "$out/tour.json" "${args[@]}" > "$out/contracts.md"
result=$?
cat "$out/contracts.md"
exit "$result"
