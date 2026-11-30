# Spec: agent-stack

Read `STANDARDS.md` first; it applies to everything here.

## `agent-stack` — 🧱 Stack

**Pitch.** The whole series running together from one compose file.

**Scope (wave 4, after the others exist).**
- One `docker compose up`: the shootout agent using Ledger's memory over MCP and Gatekeeper's retriever as a tool, destructive calls behind Countersign, context fitted by Tailor, tests replayed from Tape, everything visible in Beacon's dashboards, evaluated by Trail.
- A short written tour: one request followed through every component, with screenshots.
- A table mapping each component to its repo.

**Milestones**
- [ ] M1 Compose file wiring the published images; smoke test
- [ ] M2 Enable the optional adapters between siblings; end-to-end test
- [ ] M3 Written tour with screenshots, README, logo and banner
