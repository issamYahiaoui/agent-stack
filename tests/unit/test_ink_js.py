import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

INK = Path(__file__).parents[2] / "site" / "ink.js"


def run(expression: str) -> Any:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = (
        f"const ink = require({json.dumps(str(INK))}); console.log(JSON.stringify({expression}))"
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


@pytest.mark.parametrize(
    ("lang", "source", "expected"),
    [
        (
            "json",
            '{"a": "b", "c": null}',
            [["key", '"a"'], ["text", '"b"'], ["key", '"c"'], ["word", "null"]],
        ),
        ("python", "x = 'if'  # if", [["text", "'if'"], ["note", "# if"]]),
        ("ts", 'const u = "https://x.y"', [["word", "const"], ["text", '"https://x.y"']]),
        ("sh", "curl https://x.y/#a", []),
        ("diff", " a\n-b\n+c", [["del", "-b"], ["add", "+c"]]),
        ("constructor", "if", []),
    ],
)
def test_highlighting_marks_tokens_and_loses_no_text(lang: str, source: str, expected: object):
    pairs = run(f"ink.tokens({json.dumps(source)}, {json.dumps(lang)})")
    assert "".join(text for _, text in pairs) == source
    assert [pair for pair in pairs if pair[0]] == expected


def test_cells_sort_by_value_then_name_with_empty_cells_last():
    cells = ["1,240 ms", "", "95 ms", "320 ms"]
    assert run(f"{json.dumps(cells)}.sort((a, b) => ink.compare(a, b))") == [
        "95 ms",
        "320 ms",
        "1,240 ms",
        "",
    ]
    assert run(f"{json.dumps(cells)}.sort((a, b) => ink.compare(a, b, true))") == [
        "1,240 ms",
        "320 ms",
        "95 ms",
        "",
    ]
    assert run("['Tape', 'Once'].sort((a, b) => ink.compare(a, b))") == ["Once", "Tape"]
