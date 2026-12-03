// Theme, project filter and map highlight. The page reads fully without any of it.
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
