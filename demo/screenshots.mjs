// Screenshots for docs/tour.md from a running stack (`make up-stubs` in another terminal,
// or `docker compose ... up -d`). Reads the trace id from docs/examples/tour-output.txt.
// Usage: node demo/screenshots.mjs [grafana-url]
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const grafana = process.argv[2] ?? "http://localhost:3000";
const output = readFileSync("docs/examples/tour-output.txt", "utf8");
const traceId = output.match(/trace ([0-9a-f]{32})/)[1];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1250 } });
await page.goto(`${grafana}/login`);
await page.fill("input[name=user]", "admin");
await page.fill("input[name=password]", "admin");
await page.click("button[type=submit]");
await page.waitForTimeout(2000);
const skip = page.getByRole("button", { name: /skip/i });
if (await skip.count()) await skip.click();

await page.goto(`${grafana}/d/agent-stack?orgId=1&kiosk`, { waitUntil: "networkidle" });
await page.waitForTimeout(4000);
await page.screenshot({ path: "docs/screenshots/dashboard.png", clip: { x: 0, y: 0, width: 1440, height: 1015 } });

const left = encodeURIComponent(JSON.stringify({
  datasource: "tempo",
  queries: [{ refId: "A", datasource: { type: "tempo", uid: "tempo" }, queryType: "traceql", query: traceId }],
  range: { from: "now-1h", to: "now" },
}));
await page.goto(`${grafana}/explore?orgId=1&left=${left}&kiosk`, { waitUntil: "networkidle" });
await page.waitForTimeout(5000);
await page.getByText("Service & Operation").scrollIntoViewIfNeeded();
await page.waitForTimeout(800);
await page.screenshot({ path: "docs/screenshots/trace.png" });
await browser.close();
