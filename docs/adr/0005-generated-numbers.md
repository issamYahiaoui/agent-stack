# 5. Numbers are generated from committed results

Status: accepted

## Context

STANDARDS.md 4.13 asks for a "By the numbers" table that comes from scripts and a CI job that
fails when the README is out of date. Wall-clock numbers differ on every machine and run, so
"regenerate and diff" would fail on every CI run.

## Decision

`make bench` and `make stats` write raw results to `bench/results/*.json` with the commit,
machine and date. `scripts/stats.py render` writes the README table from those files only.
CI runs `make stats-check`, which fails if the README table differs from what the committed
JSON renders to, and runs `make bench stats` again to upload fresh results as an artifact.

The benchmark separates the stack's own overhead from the services': a fake Shootout with a
fixed 10 ms delay gives the checking overhead, and a real HTTP and MCP round trip through the
stubs gives the request latency. Both use 5 warm-up and 50 measured runs on a monotonic
clock, reported as p50 and p95.

## Consequences

- No number in the README is typed by hand, and every one names its command.
- The committed numbers come from one machine; CI artifacts show the spread on others.
