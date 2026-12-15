"""`make stats`: measure size, tests, dependencies and image size, and render the README table.

measure  writes bench/results/stats.json (needs scc; docker for the image size)
render   rewrites the README block between the NUMBERS markers from the committed JSON
check    fails if the README block differs from what render would write
"""

import json
import re
import shutil
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
RESULTS = ROOT / "bench" / "results"
README = ROOT / "README.md"
START, END = "<!-- NUMBERS:START -->", "<!-- NUMBERS:END -->"
SOURCE_DIRS, TEST_DIRS = ("src", "stubs", "scripts"), ("tests",)
IMAGES = ("agent-stack:local", "agent-stack-stubs:local")


def _run(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=ROOT).stdout


def _loc(dirs: tuple[str, ...]) -> dict[str, int]:
    if shutil.which("scc") is None:
        raise SystemExit("scc is required: https://github.com/boyter/scc")
    data: list[dict[str, Any]] = json.loads(_run("scc", "--format", "json", *dirs))
    return {d["Name"]: int(d["Code"]) for d in data if int(d["Code"]) > 0}


def _tests() -> dict[str, Any]:
    junit, cov = RESULTS / "junit.xml", RESULTS / "coverage.json"
    start = time.perf_counter()
    subprocess.run(
        ["uv", "run", "pytest", "-q", f"--junitxml={junit}", "--cov", f"--cov-report=json:{cov}"],
        check=True,
        cwd=ROOT,
    )
    wall = time.perf_counter() - start
    suite = ET.parse(junit).getroot().find("testsuite")
    count = int(suite.get("tests", "0")) if suite is not None else 0
    percent = json.loads(cov.read_text())["totals"]["percent_covered"]
    junit.unlink()
    cov.unlink()
    return {
        "count": count,
        "line_coverage_percent": round(percent, 1),
        "wall_seconds": round(wall, 1),
    }


def _deps() -> int:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    return len(project["dependencies"])


def _image_mb(image: str) -> float | None:
    if shutil.which("docker") is None:
        return None
    done = subprocess.run(
        ["docker", "image", "inspect", image, "--format", "{{.Size}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return round(int(done.stdout.strip()) / 1e6, 1) if done.returncode == 0 else None


def measure() -> None:
    commit = _run("git", "rev-parse", "--short", "HEAD").strip()
    stats = {
        "commit": commit,
        "loc_source": _loc(SOURCE_DIRS),
        "loc_tests": _loc(TEST_DIRS),
        "tests": _tests(),
        "runtime_dependencies": _deps(),
        "images_mb": {image: _image_mb(image) for image in IMAGES},
    }
    (RESULTS / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")


def table() -> str:
    stats = json.loads((RESULTS / "stats.json").read_text())
    bench = json.loads((RESULTS / "bench.json").read_text())
    compose = json.loads((RESULTS / "compose.json").read_text())
    src = stats["loc_source"]
    loc = ", ".join(f"{n} {lang}" for lang, n in sorted(src.items(), key=lambda kv: -kv[1]))
    tests, images = stats["tests"], stats["images_mb"]
    sizes = ", ".join(f"`{name}` {mb} MB" for name, mb in images.items() if mb is not None)
    over, req = bench["tour_overhead"], bench["request_through_stubs"]
    runs = f"{bench['runs']} runs after {bench['warmup']} warm-up"
    rows = [
        ("Source lines (CLI, stubs, scripts)", loc, "`scc src stubs scripts`, code lines only"),
        ("Test lines", f"{sum(stats['loc_tests'].values())} Python", "`scc tests`"),
        (
            "Tests",
            f"{tests['count']} tests, {tests['line_coverage_percent']}% line coverage "
            f"of `agent_stack`, {tests['wall_seconds']} s",
            "`pytest --cov`, wall time includes the subprocess end-to-end test",
        ),
        (
            "Runtime dependencies",
            str(stats["runtime_dependencies"]),
            "`[project].dependencies` in pyproject.toml",
        ),
        ("Docker images", sizes or "not measured", "`docker image inspect`, uncompressed"),
        (
            "Tour check overhead",
            f"p50 {over['p50_ms']} ms, p95 {over['p95_ms']} ms",
            f"fake Shootout with a fixed {bench['fake_delay_ms']:.0f} ms delay subtracted, {runs}",
        ),
        (
            "One request through the stub stack",
            f"p50 {req['p50_ms']} ms, p95 {req['p95_ms']} ms",
            f"`POST /runs`: MCP recall, retrieve, countersigned forget, replayed chat; {runs}",
        ),
        _cold_start_row(compose),
    ]
    lines = ["| Metric | Value | How it was measured |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    lines.append("")
    lines.append(
        f"Stats at commit `{stats['commit']}`; benchmark at commit `{bench['commit']}` "
        f"on {bench['machine']}, {bench['date']}; cold start at commit `{compose['commit']}` "
        f"on {compose['machine']}, Docker {compose['docker']}, {compose['date']}. Raw results: "
        "[`bench/results/`](bench/results/). Regenerate with `make bench bench-compose stats`."
    )
    return "\n".join(lines)


def _cold_start_row(compose: dict[str, Any]) -> tuple[str, str, str]:
    cold = compose["cold_start"]
    return (
        "Cold start, `up` to a passing smoke test",
        f"p50 {cold['p50_s']} s, p95 {cold['p95_s']} s",
        "`make bench-compose`: stub stack from stopped, images already local, "
        f"{compose['runs']} runs after {compose['warmup']} warm-up",
    )


def _rendered(readme: str) -> str:
    block = f"{START}\n{table()}\n{END}"
    return re.sub(f"{re.escape(START)}.*?{re.escape(END)}", lambda _m: block, readme, flags=re.S)


def main(command: str) -> int:
    if command == "measure":
        measure()
    elif command == "render":
        README.write_text(_rendered(README.read_text()))
    elif command == "check":
        current = README.read_text()
        if START not in current or _rendered(current) != current:
            print("README numbers are out of date: run `make stats`", file=sys.stderr)
            return 1
        print("README numbers match bench/results/")
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
