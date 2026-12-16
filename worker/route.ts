// Which requests the public /live/ endpoint forwards to the stub stack, and the limits on them.
// Pure functions only, so they run under `node --test` without the Workers runtime.

export const LIVE_PREFIX = "/live/";

/** The port each service stub listens on inside the container (`python -m stack_stubs all`). */
export const PORTS = { tape: 8080, ledger: 8001, gatekeeper: 8002, shootout: 8000 } as const;
export type Service = keyof typeof PORTS;

/** A tour run request is a few hundred bytes; anything far larger is refused. */
export const MAX_BODY_BYTES = 16 * 1024;

/** How long one forwarded request may take, a cold start of the container included. */
export const TIMEOUT_MS = 120_000;

/** Which rate limit a request counts against: runs are expensive, health probes are not. */
export type Limit = "runs" | "probes";

export type Route =
  | { kind: "forward"; service: Service; port: number; path: string; limit: Limit }
  | { kind: "reject"; status: 404 | 405; message: string };

interface Allowed {
  method: "GET" | "POST";
  service: Service;
  path: string;
  limit: Limit;
}

// Only what `stack tour --no-traces` needs: each service's health and Shootout's runs.
// Approvals, MCP and the replay API stay private to the container.
const ALLOWED: readonly Allowed[] = [
  ...(Object.keys(PORTS) as Service[]).map((service): Allowed => ({
    method: "GET",
    service,
    path: "/healthz",
    limit: "probes",
  })),
  { method: "POST", service: "shootout", path: "/runs", limit: "runs" },
];

export function route(method: string, pathname: string): Route {
  if (!pathname.startsWith(LIVE_PREFIX)) {
    return { kind: "reject", status: 404, message: "not a live endpoint" };
  }
  const rest = pathname.slice(LIVE_PREFIX.length);
  const slash = rest.indexOf("/");
  const service = slash < 0 ? rest : rest.slice(0, slash);
  const path = slash < 0 ? "/" : rest.slice(slash);
  const matches = ALLOWED.filter((a) => a.service === service && a.path === path);
  const allowed = matches.find((a) => a.method === method);
  if (allowed) {
    const port = PORTS[allowed.service];
    return { kind: "forward", service: allowed.service, port, path, limit: allowed.limit };
  }
  if (matches.length > 0) {
    const methods = matches.map((a) => a.method).join(", ");
    return { kind: "reject", status: 405, message: `${pathname} accepts ${methods}` };
  }
  return { kind: "reject", status: 404, message: `${pathname} is not open to the public` };
}

/** The rate limit key: one client, by the address Cloudflare saw. */
export function clientKey(headers: Headers, limit: Limit): string {
  return `${limit}:${headers.get("cf-connecting-ip") ?? "unknown"}`;
}

/** Only these request headers reach the stubs; cookies and the rest are dropped. */
export function forwardedHeaders(headers: Headers): Headers {
  const kept = new Headers();
  for (const name of ["content-type", "accept"]) {
    const value = headers.get(name);
    if (value !== null) kept.set(name, value);
  }
  return kept;
}

/** The body, or null when it is larger than `max` bytes. Stops reading as soon as it is. */
export async function readCapped(
  body: ReadableStream<Uint8Array> | null,
  declaredLength: string | null,
  max: number = MAX_BODY_BYTES,
): Promise<Uint8Array | null> {
  if (declaredLength !== null && Number(declaredLength) > max) return null;
  if (body === null) return new Uint8Array();
  const reader = body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > max) {
      await reader.cancel();
      return null;
    }
    chunks.push(value);
  }
  const joined = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    joined.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return joined;
}

/** A JSON error the CLI can show as the reason a check failed. */
export function problem(status: number, message: string, headers: HeadersInit = {}): Response {
  return Response.json({ detail: message }, { status, headers });
}

/** `work`, or a 504 when it takes longer than `ms`. */
export async function withTimeout(
  work: Promise<Response>,
  ms: number = TIMEOUT_MS,
): Promise<Response> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<Response>((resolve) => {
    timer = setTimeout(() => {
      resolve(problem(504, `the stack did not answer within ${String(ms / 1000)} s`));
    }, ms);
  });
  try {
    return await Promise.race([work, timeout]);
  } finally {
    clearTimeout(timer);
  }
}
