// Builds docs/walkthrough.mp4: captioned scenes made from the tour's real artifacts
// (docs/examples, docs/screenshots), rendered with Playwright and joined with ffmpeg.
// Usage: node demo/walkthrough/render.mjs   (needs playwright and ffmpeg)
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { scenes } from "./scenes.mjs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const work = mkdtempSync(join(tmpdir(), "walkthrough-"));
const escape = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function html(scene, index) {
  const body = scene.image
    ? `<img src="file://${resolve(scene.image)}" style="${scene.imageStyle ?? ""}">`
    : `<pre>${escape(scene.text ?? "")}</pre>`;
  return `<!doctype html><meta charset="utf-8"><style>
    body{margin:0;width:1280px;height:720px;background:#0f1115;color:#e6e6e6;
      font-family:ui-sans-serif,system-ui,sans-serif;display:flex;flex-direction:column}
    header{padding:26px 48px 8px;font-size:30px;font-weight:600;color:#f0f0f0}
    header small{display:block;font-size:15px;font-weight:400;color:#c7a35a;margin-top:4px}
    main{flex:1;overflow:hidden;padding:8px 48px;display:flex;align-items:flex-start;justify-content:center}
    pre{margin:0;font:15px/1.38 ui-monospace,SFMono-Regular,Menlo,monospace;color:#d4d4d4;
      background:#161a20;border:1px solid #262b33;border-radius:8px;padding:16px 20px;width:100%;
      box-sizing:border-box;max-height:500px;overflow:hidden;white-space:pre}
    img{max-width:100%;max-height:500px;border-radius:8px;border:1px solid #262b33;object-fit:cover;object-position:top}
    footer{background:#000a;padding:18px 48px 26px;font-size:22px;line-height:1.35;color:#fff}
  </style>
  <header>${escape(scene.title)}<small>🧱 Stack · ${index + 1} / ${scenes.length}</small></header>
  <main>${body}</main><footer>${escape(scene.caption)}</footer>`;
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const list = [];
for (const [i, scene] of scenes.entries()) {
  const file = join(work, `scene-${String(i).padStart(2, "0")}.html`);
  writeFileSync(file, html(scene, i));
  await page.goto(`file://${file}`);
  const png = file.replace(".html", ".png");
  await page.screenshot({ path: png });
  list.push(`file '${png}'\nduration ${scene.seconds}`);
}
await browser.close();
// The concat demuxer needs the last file repeated for its duration to count.
list.push(`file '${join(work, `scene-${String(scenes.length - 1).padStart(2, "0")}.png`)}'`);
writeFileSync(join(work, "list.txt"), list.join("\n") + "\n");
execFileSync("ffmpeg", ["-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
  "-i", join(work, "list.txt"), "-vf", "fps=24,format=yuv420p", "-c:v", "libx264",
  "-preset", "veryslow", "-crf", "28", "-movflags", "+faststart", "docs/walkthrough.mp4"]);
const total = scenes.reduce((sum, s) => sum + s.seconds, 0);
console.log(`docs/walkthrough.mp4: ${scenes.length} scenes, ${total} s`);
