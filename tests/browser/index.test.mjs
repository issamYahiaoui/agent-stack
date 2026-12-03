// Browser test of the index page: the project filter, the map and the theme switch.
// Serves site/dist (run `make site` first), or tests a deployed site when SITE_URL is set.
// Usage: node --test tests/browser/   or   SITE_URL=https://... node --test tests/browser/
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { extname, join, normalize } from "node:path";
import { after, before, describe, test } from "node:test";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const DIST = new URL("../../site/dist/", import.meta.url).pathname;
const PROJECTS = JSON.parse(await readFile(new URL("../../site/projects.json", import.meta.url)));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };

function serve() {
  const server = createServer(async (request, response) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
    const file = join(DIST, path.endsWith("/") ? `${path}index.html` : path);
    try {
      const body = await readFile(extname(file) ? file : `${file}.html`);
      response.writeHead(200, { "content-type": TYPES[extname(file) || ".html"] ?? "application/octet-stream" });
      response.end(body);
    } catch {
      response.writeHead(404).end();
    }
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(server)));
}

let server;
let browser;
let base = process.env.SITE_URL?.replace(/\/$/, "");

before(async () => {
  if (!base) {
    server = await serve();
    base = `http://127.0.0.1:${server.address().port}`;
  }
  browser = await chromium.launch();
});

after(async () => {
  await browser?.close();
  server?.close();
});

async function open(viewport = { width: 1440, height: 900 }) {
  const context = await browser.newContext({ viewport, reducedMotion: "reduce" });
  // The "updated" pills come from the GitHub API; the page must work without them.
  await context.route("https://api.github.com/**", (route) => route.abort());
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error));
  await page.goto(`${base}/`);
  return { page, context, errors };
}

const visibleRows = (page) => page.locator(".row:visible");

describe("index page", () => {
  test("lists every project with its playground link and no script errors", async () => {
    const { page, context, errors } = await open();
    assert.equal(await visibleRows(page).count(), PROJECTS.length);
    for (const project of PROJECTS) {
      const row = page.locator(`[id="${project.repo}"]`);
      assert.equal(await row.locator("h3").textContent(), project.name);
      const link = row.getByRole("link", { name: new RegExp(`^(Try it|Open): ${project.name}$`) });
      if (project.try) assert.equal(await link.getAttribute("href"), project.try);
      else assert.equal(await link.count(), 0);
    }
    assert.deepEqual(errors, []);
    await context.close();
  });

  test("the filter shows one group at a time, and All shows every project", async () => {
    const { page, context } = await open();
    const all = page.getByRole("button", { name: "All", exact: true });
    for (const group of ["Build", "Test", "Voice", "Run"]) {
      const chip = page.getByRole("group", { name: "Filter by purpose" }).getByRole("button", { name: group });
      await chip.click();
      const expected = PROJECTS.filter((p) => p.group === group).map((p) => p.repo);
      const shown = await visibleRows(page).evaluateAll((rows) => rows.map((r) => r.id));
      assert.deepEqual(shown, expected, group);
      assert.equal(await chip.getAttribute("aria-pressed"), "true");
      assert.equal(await all.getAttribute("aria-pressed"), "false");
      assert.equal(await page.locator("#count").textContent(), `${expected.length} projects shown`);
    }
    await all.click();
    assert.equal(await visibleRows(page).count(), PROJECTS.length);
    await context.close();
  });

  test("picking a project on the map lights its links and jumps to its row", async () => {
    const { page, context } = await open();
    const map = page.locator("svg.map");
    const node = map.locator('a[data-node="agent-harness-shootout"]');
    await node.focus();
    assert.match(await map.getAttribute("class"), /\bpicked\b/);
    const lit = await map.locator("a.on").evaluateAll((nodes) => nodes.map((n) => n.dataset.node).sort());
    const near = new Set(["agent-harness-shootout"]);
    for (const p of PROJECTS) {
      if (p.feeds.includes("agent-harness-shootout")) near.add(p.repo);
      if (p.repo === "agent-harness-shootout") for (const f of p.feeds) near.add(f);
    }
    assert.deepEqual(lit, [...near].sort());
    for (const path of await map.locator("path.on:not(.pulse)").all()) {
      assert.ok((await path.getAttribute("data-ends")).split(" ").includes("agent-harness-shootout"));
    }
    await node.blur();
    assert.doesNotMatch(await map.getAttribute("class"), /\bpicked\b/);
    assert.equal(await map.locator("a.on").count(), 0);

    // A row hidden by the filter comes back when its node is picked.
    await page.getByRole("button", { name: "Voice" }).click();
    assert.ok(await page.locator('[id="agent-harness-shootout"]').isHidden());
    await node.click();
    await page.waitForURL(/#agent-harness-shootout$/);
    assert.ok(await page.locator('[id="agent-harness-shootout"]').isVisible());
    assert.equal(await visibleRows(page).count(), PROJECTS.length);
    await context.close();
  });

  test("the theme switch is an icon, starts dark, and remembers light", async () => {
    const { page, context } = await open();
    const root = page.locator("html");
    const button = page.locator("header button.theme");
    assert.equal(await button.getAttribute("aria-label"), "Light theme");
    assert.equal((await button.textContent()).trim(), "");
    assert.notEqual(await root.getAttribute("data-theme"), "light");
    const dark = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);

    await button.click();
    assert.equal(await root.getAttribute("data-theme"), "light");
    assert.equal(await button.getAttribute("aria-pressed"), "true");
    assert.notEqual(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), dark);
    await page.reload();
    assert.equal(await root.getAttribute("data-theme"), "light");

    await page.locator("header button.theme").click();
    assert.equal(await root.getAttribute("data-theme"), "dark");
    await page.reload();
    assert.notEqual(await root.getAttribute("data-theme"), "light");
    await context.close();
  });

  test("a phone gets no sideways scroll and keeps the filter usable", async () => {
    const { page, context } = await open({ width: 375, height: 812 });
    const width = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    assert.ok(width[0] <= width[1], `page is ${width[0]}px wide on a ${width[1]}px screen`);
    await page.getByRole("button", { name: "Run" }).click();
    const expected = PROJECTS.filter((p) => p.group === "Run").length;
    assert.equal(await visibleRows(page).count(), expected);
    await context.close();
  });
});
