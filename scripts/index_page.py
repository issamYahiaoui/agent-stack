"""The index page: every project in site/projects.json, with a map of how they connect."""

import html
import json
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).parents[1]
OWNER = "https://github.com/issamYahiaoui"
GROUPS = ("Build", "Test", "Voice", "Run")

HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<script>try{{if(localStorage.theme==='light')document.documentElement.dataset.theme='light'}}catch{{}}</script>
<link rel="icon" href="/logo.svg">
<link rel="stylesheet" href="/ink.css"></head>
<body><a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap"><a class="brand" href="/">Issam .Y</a>
<nav aria-label="Main"><a href="/#map">How they connect</a><a href="/#projects">Projects</a>
<a href="{owner}" data-keep>GitHub</a></nav>
<button class="theme" type="button" aria-label="Light theme" hidden></button></div></header>
"""

FOOT = """<footer class="foot"><div class="wrap"><span>Open source by Issam Yahiaoui</span>
<a href="/ui">Interface blocks</a>
<a href="{owner}">github.com/issamYahiaoui</a></div></footer>
<script src="/ink.js"></script>
<script src="/index.js"></script></body></html>
"""


# The functional form, because "try" is a Python keyword.
Project = TypedDict(
    "Project",
    {
        "repo": str,
        "name": str,
        "group": str,
        "tags": list[str],
        "icon": str,
        "text": str,
        "try": str | None,
        "feeds": list[str],
    },
)


def load() -> list[Project]:
    return json.loads((ROOT / "site" / "projects.json").read_text())


def head(title: str, description: str) -> str:
    return HEAD.format(title=title, description=html.escape(description), owner=OWNER)


def foot() -> str:
    return FOOT.format(owner=OWNER)


def _row(project: Project) -> str:
    live = project["try"]
    source = f"{OWNER}/{project['repo']}"
    name = html.escape(project["name"])
    label = "Open" if live and live.startswith("/") else "Try it"
    link = f'<a class="btn arrow" href="{live}" aria-label="{label}: {name}">{label}</a>'
    tags = "".join(f'<li class="tag">{html.escape(tag)}</li>' for tag in project["tags"])
    return f"""<li class="row" id="{project["repo"]}" data-group="{project["group"]}">
<div class="who"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
<path pathLength="1" d="{project["icon"]}"/></svg>
<div><h3>{name}</h3><code class="meta">{project["repo"]}</code></div></div>
<div class="what"><p>{html.escape(project["text"])}</p><ul class="tags">{tags}</ul></div>
<div class="acts">{link if live else ""}
<a class="btn outline" href="{source}" aria-label="Source: {name}">Source</a></div></li>"""


def graph(projects: list[Project]) -> str:
    """Four columns, one per group; a line runs from a project to each one that uses it."""
    spot: dict[str, tuple[int, int]] = {}
    height = 0
    for column, group in enumerate(GROUPS):
        members = [p for p in projects if p["group"] == group]
        for line, project in enumerate(members):
            spot[project["repo"]] = (30 + column * 290, 70 + line * 74)
            height = max(height, 144 + line * 74)
    lines: list[str] = []
    for project in projects:
        x1, y1 = spot[project["repo"]]
        for target in project["feeds"]:
            x2, y2 = spot[target]
            start, end = (x1, x2 + 170) if x1 > x2 else (x1 + 170, x2)
            middle = (start + end) // 2
            if x1 == x2:  # same column: bow out to the right
                end, middle = start, start + 36
            path = f"M{start} {y1 + 22}C{middle} {y1 + 22} {middle} {y2 + 22} {end} {y2 + 22}"
            lines.append(f'<path d="{path}" data-ends="{project["repo"]} {target}"/>')
    nodes = "".join(
        f'<a href="#{p["repo"]}" data-node="{p["repo"]}">'
        f'<rect x="{x}" y="{y}" width="170" height="44" rx="22"/>'
        f'<text x="{x + 85}" y="{y + 27}">{html.escape(p["name"])}</text></a>'
        for p in projects
        for x, y in [spot[p["repo"]]]
    )
    titles = "".join(
        f'<text class="col" x="{115 + i * 290}" y="40">{g}</text>' for i, g in enumerate(GROUPS)
    )
    return (
        f'<svg class="map" viewBox="0 0 1100 {height}" role="group"'
        ' aria-label="Project connections">'
        f"{titles}<g>{''.join(lines)}</g>{nodes}</svg>"
    )


def body(projects: list[Project]) -> str:
    chips = "".join(
        f'<button class="chip" type="button" aria-pressed="{str(g == "All").lower()}">{g}</button>'
        for g in ("All", *GROUPS)
    )
    return f"""<main id="main"><section class="wrap hero">
<h1>Open-source tools for <span class="fade">AI agents</span></h1>
<p class="lead">Define tools, test what an agent did, measure a voice call, and see what happens
in production. Playgrounds run in your browser: no install, no sign-up, no key.</p>
<div class="chips"><a class="btn" href="#projects">Browse the tools</a>
<a class="btn outline" href="{OWNER}">GitHub</a></div>
<div class="ink"><canvas aria-hidden="true"></canvas>
<button class="still" type="button" aria-label="Pause motion" hidden></button></div></section>
<section class="wrap part" id="map"><h2>How they connect</h2>
<p class="lead">A line joins a project to one that uses its output.
Pick one to find it in the list.</p>
<div class="wash"><div class="scroll" tabindex="0" role="region" aria-label="Project map">
{graph(projects)}</div></div>
</section>
<section class="wrap part" id="projects"><div class="bar"><h2>Projects</h2>
<div class="chips" role="group" aria-label="Filter by purpose">{chips}</div></div>
<p class="sr" role="status" id="count"></p>
<ul class="rows">{"".join(_row(p) for p in projects)}</ul></section></main>"""


def page() -> str:
    projects = load()
    description = "Open-source tools for building, testing and running AI agents, with playgrounds."
    return head("Issam Yahiaoui: open-source agent tools", description) + body(projects) + foot()
