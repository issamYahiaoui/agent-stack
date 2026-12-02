# 1. Contract stubs stand in for the private siblings

Status: accepted

## Context

The stack wires published sibling images together, but the siblings are private and their
images cannot be pulled here or in CI without credentials. A compose file nobody can run is
not verifiable, and the definition of done asks for `docker compose up` to work from a clean
clone.

## Decision

`docker-compose.yml` references the sibling images by name. `compose.stubs.yml` overrides
each sibling with a small stub (`stubs/stack_stubs`) that implements the contract the stack
relies on, and nothing more: Tape replays a cassette, Ledger serves two MCP tools, Gatekeeper
ranks three documents, Shootout runs a scripted agent with Countersign and Tailor inside,
Trail asserts on trajectories. The stubs are an adapter-pattern stand-in, not a second
implementation of the siblings.

## Consequences

- CI runs the full composed stack, smoke test and tour on every pull request with no secrets.
- The interface assumptions are written down once, in `docs/contracts.md`, and every one is
  marked PLACEHOLDER until checked against the sibling.
- The stubs can drift from the real siblings. The contract test (`make contract`, and the
  CI job of the same name when the `GHCR_TOKEN` secret is set) runs the tour against the real
  images and maps each passing check to the assumption IDs in `docs/contracts.md`, so a
  confirmed assumption can lose its PLACEHOLDER mark.
