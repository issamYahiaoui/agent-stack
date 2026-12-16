// The live stack: the static site, plus /live/<service>/... forwarded to the contract stubs
// running in one Cloudflare Container. Only the tour's own endpoints are open, rate limited per
// client, with a capped body and a time limit. The stubs replay a cassette, so no request
// reaches a model provider and nothing spends tokens.
import { Container, getContainer, switchPort } from "@cloudflare/containers";

import {
  clientKey,
  forwardedHeaders,
  type Limit,
  problem,
  PORTS,
  readCapped,
  route,
  withTimeout,
} from "./route.ts";

export class LiveStack extends Container {
  override defaultPort = PORTS.shootout;
  override requiredPorts = Object.values(PORTS);
  override sleepAfter = "5m";
  // Everything the stubs talk to is inside the container; nothing goes out.
  override enableInternet = false;
  override envVars = { COUNTERSIGN_APPROVER: "auto" };
}

export interface Env {
  ASSETS: Fetcher;
  LIVE_STACK: DurableObjectNamespace<LiveStack>;
  LIVE_RUNS_LIMIT: RateLimit;
  LIVE_PROBES_LIMIT: RateLimit;
}

/** Every client shares one stack: the stubs keep no state between runs that matters. */
const INSTANCE = "tour";

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (!url.pathname.startsWith("/live/")) return env.ASSETS.fetch(request);

    const target = route(request.method, url.pathname);
    if (target.kind === "reject") return problem(target.status, target.message);

    const limiter = limiterFor(env, target.limit);
    const { success } = await limiter.limit({ key: clientKey(request.headers, target.limit) });
    if (!success) return problem(429, "too many requests, try again in a minute", retryLater);

    const body =
      request.method === "POST"
        ? await readCapped(request.body, request.headers.get("content-length"))
        : undefined;
    if (body === null) return problem(413, "request body too large");

    url.pathname = target.path;
    url.search = "";
    const forwarded = new Request(url, {
      method: request.method,
      headers: forwardedHeaders(request.headers),
      body,
    });
    const stack = getContainer(env.LIVE_STACK, INSTANCE);
    return withTimeout(stack.fetch(switchPort(forwarded, target.port)));
  },
} satisfies ExportedHandler<Env>;

const retryLater = { "retry-after": "60" };

function limiterFor(env: Env, limit: Limit): RateLimit {
  return limit === "runs" ? env.LIVE_RUNS_LIMIT : env.LIVE_PROBES_LIMIT;
}
