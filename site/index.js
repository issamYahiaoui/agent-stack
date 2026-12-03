// Theme, project filter, map highlight and motion. The page reads fully without any of it.
const root = document.documentElement;
const theme = document.querySelector(".theme");
const name = () => (theme.textContent = root.dataset.theme === "light" ? "Dark" : "Light");
theme.hidden = false;
name();
theme.addEventListener("click", () => {
  root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
  try {
    localStorage.theme = root.dataset.theme;
  } catch {
    // Storage is blocked: the choice lasts until the page closes.
  }
  name();
  if (canvas) paint();
});

const chips = [...document.querySelectorAll(".chip")];
const rows = [...document.querySelectorAll(".row")];
const show = (chip) => {
  for (const c of chips) c.setAttribute("aria-pressed", String(c === chip));
  for (const r of rows) r.hidden = chip.textContent !== "All" && r.dataset.group !== chip.textContent;
  document.getElementById("count").textContent = `${rows.filter((r) => !r.hidden).length} projects shown`;
};
for (const chip of chips) chip.addEventListener("click", () => show(chip));

const map = document.querySelector(".map");
const light = (id) => {
  const near = new Set([id]);
  for (const path of map.querySelectorAll("path")) {
    const ends = path.dataset.ends.split(" ");
    path.classList.toggle("on", ends.includes(id));
    if (ends.includes(id)) for (const end of ends) near.add(end);
  }
  map.classList.toggle("picked", Boolean(id));
  for (const node of map.querySelectorAll("a")) node.classList.toggle("on", near.has(node.dataset.node));
};
for (const node of map?.querySelectorAll("a") ?? []) {
  for (const type of ["mouseenter", "focus"]) node.addEventListener(type, () => light(node.dataset.node));
  for (const type of ["mouseleave", "blur"]) node.addEventListener(type, () => light(""));
  node.addEventListener("click", () => show(chips[0])); // a filtered-out row must be visible to jump to
}

// Motion. Ambient motion runs only on screen, stops with the button, and never starts under reduced motion.
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const canvas = document.querySelector(".ink canvas");
const still = document.querySelector(".still");
const drops = [];
const RAMP = " .·:-=+*#%@";
const CELL = 14;
let clock = 0;

function paint() {
  const { clientWidth: w, clientHeight: h } = canvas;
  const scale = Math.min(devicePixelRatio, 2);
  if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) {
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
  }
  const pen = canvas.getContext("2d");
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.clearRect(0, 0, w, h);
  pen.font = `${CELL}px "JetBrains Mono", monospace`;
  pen.textBaseline = "top";
  pen.letterSpacing = "0.01px"; // any spacing turns ligatures off, so "==" stays two characters
  pen.fillStyle = getComputedStyle(canvas).color;
  const step = pen.measureText("0").width;
  for (let y = 0; y < h; y += CELL) {
    let line = "";
    for (let x = 0; x < w; x += step) {
      // Two folded waves make the wash; the edges thin out, as ink does on paper.
      const u = x / 90;
      const v = y / 70;
      const fold = Math.sin(u + Math.sin(v * 1.3 + clock * 0.35) * 1.6 + clock * 0.2);
      const wave = Math.sin(v * 1.1 - u * 0.6 + fold * 1.8 - clock * 0.3);
      const edge = Math.min(1, 4 * (x / w) * (1 - x / w) * 1.3) * Math.min(1, 4 * (y / h) * (1 - y / h) * 1.3);
      let ink = (0.36 + 0.4 * wave) * edge;
      for (const drop of drops) {
        const age = clock - drop.born;
        const ring = (Math.hypot(x - drop.x, y - drop.y) - age * 70) / 26;
        ink += Math.exp(-ring * ring) * (1 - age / 2.5) * 0.8;
      }
      line += RAMP[Math.max(0, Math.min(RAMP.length - 1, Math.round(ink * (RAMP.length - 1))))];
    }
    pen.fillText(line, 0, y);
  }
}

if (canvas) {
  const shown = new Set();
  let on = !reduced.matches;
  let frame = 0;
  let last = 0;
  try {
    if (localStorage.motion === "off") on = false;
  } catch {
    // Storage is blocked: motion starts on.
  }
  const tick = (now) => {
    frame = requestAnimationFrame(tick);
    if (now - last < 50) return; // 20 frames a second is enough for characters
    clock += Math.min(now - last, 100) / 1000;
    last = now;
    while (drops.length && clock - drops[0].born > 2.5) drops.shift();
    paint();
  };
  const sync = () => {
    cancelAnimationFrame(frame);
    root.dataset.motion = on ? "on" : "off";
    still.textContent = on ? "Pause motion" : "Play motion";
    still.hidden = reduced.matches;
    map.classList.toggle("live", on && shown.has(map));
    if (on && shown.has(canvas)) frame = requestAnimationFrame(tick);
  };
  still.addEventListener("click", () => {
    on = !on;
    try {
      localStorage.motion = on ? "on" : "off";
    } catch {
      // Storage is blocked: the choice lasts until the page closes.
    }
    sync();
  });
  reduced.addEventListener("change", () => {
    on = on && !reduced.matches; // a pause outlives the system setting
    sync();
  });
  const splash = (event) => {
    const last = drops.at(-1);
    if (!on || (event.type === "pointermove" && last && clock - last.born < 0.25)) return;
    const box = canvas.getBoundingClientRect();
    drops.push({ x: event.clientX - box.left, y: event.clientY - box.top, born: clock });
    if (drops.length > 10) drops.shift();
  };
  for (const type of ["pointermove", "pointerdown"]) canvas.addEventListener(type, splash);

  // A dot travels each line, from a project to the one that uses it.
  map.querySelectorAll("path").forEach((path, i) => {
    const pulse = path.cloneNode();
    pulse.classList.add("pulse");
    pulse.setAttribute("pathLength", "100");
    pulse.style.animationDelay = `${-i * 0.7}s`;
    path.after(pulse);
  });
  const watch = new IntersectionObserver((entries) => {
    for (const e of entries) shown[e.isIntersecting ? "add" : "delete"](e.target);
    sync();
  });
  watch.observe(canvas);
  watch.observe(map);
  new ResizeObserver(paint).observe(canvas);
  document.fonts.ready.then(paint);
  sync();

  // A name decodes under the mouse.
  for (const row of rows) {
    const title = row.querySelector("h3");
    const word = title.textContent;
    let timer = 0;
    row.addEventListener("mouseenter", () => {
      if (!on) return;
      let done = 0;
      clearInterval(timer);
      timer = setInterval(() => {
        done += 0.5;
        title.textContent = [...word].map((c, i) => (i < done || c === " " ? c : "01<>/{}=+*"[Math.floor(Math.random() * 10)])).join("");
        if (done >= word.length) clearInterval(timer);
      }, 30);
    });
  }
}

// When each project last changed, from GitHub. Without an answer the pill is simply not there.
if (rows.length) {
  fetch("https://api.github.com/users/issamYahiaoui/repos?per_page=100&sort=pushed")
    .then((answer) => (answer.ok ? answer.json() : []))
    .then((repos) => {
      const ago = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
      for (const repo of repos) {
        const list = document.getElementById(repo.name)?.querySelector(".tags");
        if (!list) continue;
        const hours = (new Date(repo.pushed_at) - Date.now()) / 3.6e6;
        const pill = document.createElement("li");
        pill.className = "tag when";
        pill.textContent = `updated ${hours > -24 ? ago.format(Math.round(hours), "hour") : ago.format(Math.round(hours / 24), "day")}`;
        list.append(pill);
      }
    })
    .catch(() => {});
}
