"""`make site`: the static site for Cloudflare (site/dist), built from the repo's own files."""

import html
import json
import re
import shutil
from pathlib import Path

import index_page
import ui_page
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
    "site/index.js": "index.js",
    "site/ink.js": "ink.js",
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
    return f'<table class="data"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def numbers() -> str:
    readme = (ROOT / "README.md").read_text()
    block = readme.split("<!-- NUMBERS:START -->")[1].split("<!-- NUMBERS:END -->")[0]
    table, _, note = block.strip().partition("\n\n")
    return (
        '<figure class="block"><figcaption>Numbers</figcaption>'
        f'<div class="scroll">{markdown_table(table)}</div></figure>'
        f'<p class="note">{_inline(note)}</p>'
    )


def page() -> str:
    tour = (ROOT / "docs" / "examples" / "tour-output.txt").read_text()
    trail = json.loads((ROOT / "docs" / "examples" / "stack-tour.json").read_text())
    intro = "The whole agent series running together from one compose file."
    return f"""{index_page.head("Stack: the agent series in one compose file", intro)}
<main id="main" class="wrap doc">
<h1>Stack</h1>
<p class="lead">{intro}
Source: <a href="{REPO}">{REPO.removeprefix("https://")}</a></p>
<img src="/demo.gif"
     alt="The stack CLI following one request through every component: 11 checks pass">
<h2>Walkthrough</h2>
<video controls preload="metadata" poster="/demo.png" src="/walkthrough.mp4">
  <a href="/walkthrough.mp4">Download the walkthrough (MP4)</a></video>
<h2>Components</h2>
<figure class="block"><figcaption>Components</figcaption>
<div class="scroll">{markdown_table(components_markdown())}</div></figure>
<h2>One request, every component</h2>
<p>The tour sends one request to Shootout (task <code>{html.escape(trail["task_id"])}</code>)
and checks what each component did:</p>
<figure class="block"><figcaption>make tour</figcaption>
<pre tabindex="0"><code data-lang="text">{html.escape(tour)}</code></pre></figure>
<img src="/trace.png" alt="The tour request as one trace in Beacon's Tempo">
<h2>The same tour, live</h2>
<p>The stub stack also runs in a Cloudflare Container behind this site, under
<code>/live/</code>. Send the tour through it from a clone, with no Docker on your side. Every
check runs except Beacon's traces; the stubs replay a recording, so no model is called.</p>
<figure class="block"><figcaption>shell</figcaption>
<pre tabindex="0"><code data-lang="bash">make live-tour</code></pre></figure>
<h2>By the numbers</h2>
{numbers()}
</main>{index_page.foot()}"""


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir(parents=True)
    for source, target in COPY.items():
        shutil.copy(ROOT / source, DIST / target)
    shutil.copytree(ROOT / "site" / "fonts", DIST / "fonts")
    css = [(ROOT / "site" / name).read_text() for name in ("ink.css", "site.css")]
    (DIST / "ink.css").write_text("\n".join(css))
    (DIST / "index.html").write_text(index_page.page())
    (DIST / "stack.html").write_text(page())
    (DIST / "ui.html").write_text(ui_page.page())
    (DIST / "404.html").write_text(
        index_page.head("Not found", "This page does not exist.")
        + '<main id="main" class="wrap doc"><h1>Not found</h1>'
        '<p><a class="btn" href="/">All projects</a></p></main>' + index_page.foot()
    )
    print(f"site: {len(list(DIST.iterdir()))} files in {DIST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
