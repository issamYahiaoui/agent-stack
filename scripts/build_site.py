"""`make site`: the static site for Cloudflare (site/dist), built from the repo's own files."""

import html
import json
import re
import shutil
from pathlib import Path

from agent_stack.cli.render import components_markdown

ROOT = Path(__file__).parents[1]
DIST = ROOT / "site" / "dist"
REPO = "https://github.com/issamYahiaoui/agent-stack"
COPY = {
    "assets/demo.gif": "demo.gif",
    "assets/demo.png": "demo.png",
    "assets/logo-light.svg": "logo.svg",
    "docs/walkthrough.mp4": "walkthrough.mp4",
    "docs/screenshots/trace.png": "trace.png",
    "docs/screenshots/dashboard.png": "dashboard.png",
    "site/style.css": "style.css",
}


def _inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)


def markdown_table(markdown: str) -> str:
    rows = [r for r in markdown.strip().splitlines() if r.startswith("|")]
    cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
    head = "".join(f"<th>{_inline(c)}</th>" for c in cells[0])
    body = "".join(
        "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>" for row in cells[2:]
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def numbers() -> str:
    readme = (ROOT / "README.md").read_text()
    block = readme.split("<!-- NUMBERS:START -->")[1].split("<!-- NUMBERS:END -->")[0]
    table, _, note = block.strip().partition("\n\n")
    return markdown_table(table) + f"<p class=note>{_inline(note)}</p>"


def page() -> str:
    tour = (ROOT / "docs" / "examples" / "tour-output.txt").read_text()
    trail = json.loads((ROOT / "docs" / "examples" / "stack-tour.json").read_text())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stack: the agent series in one compose file</title>
<link rel="icon" href="logo.svg">
<link rel="stylesheet" href="style.css"></head>
<body><main>
<h1><img class="logo" src="logo.svg" alt="" width="32" height="32"> Stack</h1>
<p class="lead">The whole agent series running together from one compose file.
Source: <a href="{REPO}">{REPO.removeprefix("https://")}</a></p>
<img src="demo.gif"
     alt="The stack CLI following one request through every component: 11 checks pass">
<h2>Walkthrough</h2>
<video controls preload="metadata" poster="demo.png" src="walkthrough.mp4">
  <a href="walkthrough.mp4">Download the walkthrough (MP4)</a></video>
<h2>Components</h2>
{markdown_table(components_markdown())}
<h2>One request, every component</h2>
<p>The tour sends one request to Shootout (task <code>{html.escape(trail["task_id"])}</code>)
and checks what each component did:</p>
<pre>{html.escape(tour)}</pre>
<img src="trace.png" alt="The tour request as one trace in Beacon's Tempo">
<h2>By the numbers</h2>
{numbers()}
</main></body></html>
"""


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir(parents=True)
    for source, target in COPY.items():
        shutil.copy(ROOT / source, DIST / target)
    (DIST / "index.html").write_text(page())
    (DIST / "404.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Not found</title>'
        '<p>Not found. <a href="/">Back to Stack</a></p>\n'
    )
    print(f"site: {len(list(DIST.iterdir()))} files in {DIST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
