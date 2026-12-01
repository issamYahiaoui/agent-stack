# 4. Deterministic replays: Tape for the model, per-run memory sessions

Status: accepted

## Context

The tour checks that Tape replays the LLM call by running the same request twice and
comparing the trajectories. The first run deletes a memory (the countersigned `forget`), so a
second run against shared memory would see different tool results, send a different prompt,
and miss the cassette.

## Decision

Shootout passes the run id to Ledger in the MCP request `_meta` (`{"session": run_id}`), and
Ledger scopes memory by session. The tool arguments the model sees stay identical across runs.
Tape matches requests by the SHA-256 of the canonical JSON body and returns 404 on a miss, so
an unrecorded request fails loudly instead of calling a provider.

## Consequences

- Two runs give identical steps, answer and usage; ids and timings are excluded from the
  comparison (`Trajectory.replay_signature`).
- Re-recording the cassette is `scripts/run_stubs.sh record` followed by one tour.
- The session key is a PLACEHOLDER assumption about Ledger (see `docs/contracts.md`).
