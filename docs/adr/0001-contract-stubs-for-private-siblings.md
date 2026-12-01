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
- The stubs can drift from the real siblings. Backlog item 1 replaces this risk with a
  contract test run against the real images when registry credentials are present.
