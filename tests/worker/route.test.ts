import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  clientKey,
  forwardedHeaders,
  MAX_BODY_BYTES,
  PORTS,
  problem,
  readCapped,
  route,
  withTimeout,
} from "../../worker/route.ts";

function stream(...chunks: Uint8Array[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

describe("route", () => {
  it("forwards each service's health check to its port", () => {
    for (const [service, port] of Object.entries(PORTS)) {
      assert.deepEqual(route("GET", `/live/${service}/healthz`), {
        kind: "forward",
        service,
        port,
        path: "/healthz",
        limit: "probes",
      });
    }
  });

  it("forwards a tour run to Shootout under the runs limit", () => {
    assert.deepEqual(route("POST", "/live/shootout/runs"), {
      kind: "forward",
      service: "shootout",
      port: 8000,
      path: "/runs",
      limit: "runs",
    });
  });

  it("refuses the wrong method with 405", () => {
    assert.deepEqual(route("GET", "/live/shootout/runs"), {
      kind: "reject",
      status: 405,
      message: "/live/shootout/runs accepts POST",
    });
    assert.equal(route("DELETE", "/live/tape/healthz").kind, "reject");
  });

  it("keeps everything else private", () => {
    for (const path of [
      "/live/shootout/approvals",
      "/live/shootout/approvals/abcdefgh",
      "/live/ledger/mcp",
      "/live/tape/v1/chat/completions",
      "/live/beacon/api/health",
      "/live/shootout",
      "/live/",
      "/live/shootout/runs/../approvals",
      "/stack",
    ]) {
      const result = route("POST", path);
      assert.ok(result.kind === "reject" && result.status === 404, path);
    }
  });
});

describe("clientKey", () => {
  it("keys each limit by the client address", () => {
    const headers = new Headers({ "cf-connecting-ip": "203.0.113.7" });
    assert.equal(clientKey(headers, "runs"), "runs:203.0.113.7");
    assert.equal(clientKey(headers, "probes"), "probes:203.0.113.7");
    assert.equal(clientKey(new Headers(), "runs"), "runs:unknown");
  });
});

describe("forwardedHeaders", () => {
  it("keeps the content type and drops cookies and authorization", () => {
    const kept = forwardedHeaders(
      new Headers({ "content-type": "application/json", cookie: "a=b", authorization: "x" }),
    );
    assert.deepEqual([...kept.keys()], ["content-type"]);
  });
});

describe("readCapped", () => {
  it("returns a body within the cap", async () => {
    const body = await readCapped(stream(new TextEncoder().encode('{"a":1}')), null);
    assert.equal(new TextDecoder().decode(body ?? undefined), '{"a":1}');
  });

  it("joins chunks in order", async () => {
    const body = await readCapped(stream(Uint8Array.of(1, 2), Uint8Array.of(3)), null);
    assert.deepEqual(body, Uint8Array.of(1, 2, 3));
  });

  it("refuses a declared length over the cap without reading", async () => {
    assert.equal(await readCapped(null, String(MAX_BODY_BYTES + 1)), null);
  });

  it("refuses a streamed body that grows past the cap", async () => {
    const half = new Uint8Array(MAX_BODY_BYTES / 2 + 1);
    assert.equal(await readCapped(stream(half, half), null), null);
  });

  it("treats no body as empty", async () => {
    assert.deepEqual(await readCapped(null, null), new Uint8Array());
  });
});

describe("withTimeout", () => {
  it("passes a prompt response through", async () => {
    const response = await withTimeout(Promise.resolve(new Response("ok")), 1000);
    assert.equal(await response.text(), "ok");
  });

  it("answers 504 when the stack is too slow", async () => {
    const never = new Promise<Response>(() => undefined);
    const response = await withTimeout(never, 10);
    assert.equal(response.status, 504);
    const { detail } = await response.json<{ detail: string }>();
    assert.match(detail, /0.01 s/);
  });
});

describe("problem", () => {
  it("is JSON with a detail the CLI can show", async () => {
    const response = problem(429, "slow down", { "retry-after": "60" });
    assert.equal(response.status, 429);
    assert.equal(response.headers.get("retry-after"), "60");
    assert.deepEqual(await response.json(), { detail: "slow down" });
  });
});
