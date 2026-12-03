"""The interface blocks page: every shared block, live, with the markup to copy."""

import html

import index_page

RAW = "https://raw.githubusercontent.com/issamYahiaoui/agent-stack/main/site"

SETUP = f"""curl -fsSLO {RAW}/ink.css
curl -fsSLO {RAW}/ink.js
# and the five files in site/fonts/, next to ink.css"""

PYTHON = """@tool
async def refund(order_id: str, cents: int) -> Receipt:
    # The human approved exactly these arguments.
    if cents > 5000:
        raise ApprovalNeeded("over the limit")
    return await payments.refund(order_id, cents=cents)"""

RECORD = """{"model": "example-model", "stream": false, "usage": {"input": 812, "output": 64},
 "messages": [{"role": "user", "content": "Which orders are late?"},
              {"role": "tool", "content": ["A100", "A102"]}], "error": null}"""

DIFF = """ {
-  "now": "10:04:11",
+  "now": "{{time}}",
   "tools": 3
 }"""

ROWS = (
    ("Baseline", "320 ms", "10"),
    ("Short prompt", "95 ms", "9"),
    ("Long prompt", "1,240 ms", "7"),
)


def code(title: str, lang: str, source: str) -> str:
    return (
        f'<figure class="block"><figcaption>{title}</figcaption>\n'
        f'<pre tabindex="0"><code data-lang="{lang}">{html.escape(source)}</code></pre></figure>'
    )


TABLE = (
    '<figure class="block"><figcaption>Sample runs</figcaption>\n'
    '<div class="scroll" tabindex="0" role="region" aria-label="Sample runs">\n'
    '<table class="data" data-filter="Filter rows">\n'
    '<thead><tr><th>Run</th><th class="num">Latency</th><th class="num">Passed</th></tr></thead>\n'
    "<tbody>"
    + "\n".join(
        f'<tr><td>{run}</td><td class="num">{latency}</td><td class="num">{passed}</td></tr>'
        for run, latency, passed in ROWS
    )
    + "</tbody></table></div></figure>"
)

# title, what it is for, markup
BLOCKS = (
    (
        "Theme switch",
        "An icon and no text: a sun in the dark theme, a moon in the light one. "
        "Every header has it, last on the right.",
        '<button class="theme" type="button" aria-label="Light theme"></button>',
    ),
    (
        "Code",
        "A title, a copy button and highlighting by shade. Languages: python, ts, go, rust, sh, "
        "yaml, json. Anything else stays plain.",
        code("refund.py", "python", PYTHON),
    ),
    (
        "JSON",
        "A tree that folds. Copy gives the formatted source. Text that is not valid JSON is shown "
        "as it came.",
        '<figure class="block"><figcaption>request.json</figcaption>\n'
        f'<pre class="json" tabindex="0">{html.escape(RECORD)}</pre></figure>',
    ),
    (
        "Diff",
        "Added and removed lines keep their signs, so the change reads without any colour.",
        code("request.json, changed", "diff", DIFF),
    ),
    (
        "Data table",
        "Press a header to sort. Numbers sort by value and line up on the right. Sample data.",
        TABLE,
    ),
    (
        "Docs",
        "Running text at a readable width.",
        '<div class="prose"><h3>Replay a request</h3>\n'
        "<p>Start the proxy with <code>make dev</code>, then press "
        "<kbd>Ctrl</kbd> <kbd>Enter</kbd>. A request with <strong>no recording</strong> fails "
        "and shows the nearest one.</p>\n"
        "<ul><li>Recordings are plain files.</li><li>Nothing is sent to a provider.</li></ul>\n"
        "<blockquote>A test that needs the network is not a test.</blockquote></div>",
    ),
    (
        "State",
        "A shape and a word, never a colour.",
        '<div class="states"><span class="state ok">Passed</span>\n'
        '<span class="state warn">Changed</span>\n'
        '<span class="state fail">Failed</span> <span class="state">Not run</span></div>',
    ),
    (
        "Form and result",
        "Input beside output. The example is already filled in and its result already visible.",
        '<div class="play"><div class="field"><label for="budget">Token budget</label>\n'
        '<input class="input" id="budget" value="800"></div>\n'
        '<div class="field"><span class="label">Result</span>'
        '<span class="state ok">Fits</span></div></div>',
    ),
)


def _block(title: str, text: str, markup: str) -> str:
    return (
        f'<section class="part"><h2>{title}</h2><p class="lead">{text}</p>{markup}'
        f"<details><summary>Markup</summary>{code('HTML', 'html', markup)}</details></section>"
    )


def page() -> str:
    intro = "The blocks every project page is built from. Black, white and grey, dark by default."
    return (
        index_page.head("Interface blocks", intro)
        + f'<main id="main" class="wrap doc"><h1>Interface blocks</h1><p class="lead">{intro}</p>'
        + code("Use them", "sh", SETUP)
        + "".join(_block(*block) for block in BLOCKS)
        + "</main>"
        + index_page.foot()
    )
