# 13. The stub stack runs live on Cloudflare Containers, behind one Worker

Status: accepted

## Context

The Cloudflare site showed recordings of the stack: the demo, the walkthrough, screenshots. A
visitor could not send a request through the stack without cloning the repo and running
Docker. The tour only needs four HTTP services, and with the contract stubs they replay a
cassette, so they spend no tokens and need no secrets.

## Decision

- One container image runs all four service stubs: `python -m stack_stubs all` starts Tape,
  Ledger, Gatekeeper and Shootout on their usual ports (8080, 8001, 8002, 8000), wired to each
  other over localhost, and exits if any of them does. It is the existing stubs image with the
  cassette copied in and `all` as its default command, so compose and the live stack run the
  same code.
- The site's Worker (`worker/index.ts`) keeps serving the static files and forwards
  `/live/<service>/...` to that container through a Durable Object (`LiveStack`, from
  `@cloudflare/containers`). Only the paths the tour needs are open: `GET /healthz` on each
  service and `POST /runs` on Shootout. Approvals, MCP and the replay API return 404.
- Limits on the public endpoint: two rate limits per client address (10 runs and 120 health
  probes a minute), a 16 KiB body cap, a 120 s time limit per request, and cookies and other
  headers are dropped before forwarding. The container has no internet access.
- One `lite` instance (`max_instances: 1`) shared by everyone; it sleeps after five minutes
  without requests. The stubs keep each run's memory apart by run id, so visitors do not see
  each other's state.
- The release job deploys it with the site, then runs `stack tour --no-traces` against the live
  URL (`scripts/smoke_live.sh`) and fails if any check does.

## Consequences

- `stack tour --no-traces` works against the live URL from anywhere, with the same checks as
  locally except Beacon's traces: there is no Grafana in the container.
- The first request after a quiet period waits for the container to start, usually a few
  seconds; a fresh deploy can take minutes to provision, which the smoke test waits for.
- Countersign is on `auto` live. Manual approval would let one visitor hold another's run.
- The routing rules are pure functions in `worker/route.ts` with their own tests; CI also runs
  the stubs image with `all` and sends the tour through it, and checks the Worker bundles
  (`wrangler deploy --dry-run`).
- Containers need a Workers paid plan on the Cloudflare account. The deploy fails loudly
  without one, and the failure is reported on the release.
