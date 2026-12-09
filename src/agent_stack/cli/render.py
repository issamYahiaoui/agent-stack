"""Plain terminal and Markdown renderings of reports and the component table."""

from agent_stack.domain.approvals import PendingApproval
from agent_stack.domain.assumptions import Verdict
from agent_stack.domain.checks import Report
from agent_stack.domain.comparison import Comparison
from agent_stack.domain.components import SERIES, Component, Role

_ROLE_TEXT = {
    Role.SERVICE: "service in compose",
    Role.JOB: "one-shot job in compose",
    Role.LIBRARY: "library inside a service",
    Role.OUTSIDE: "not on the request path",
}


def report_text(report: Report, color: bool) -> str:
    width = max((len(c.component) for c in report.checks), default=0)
    lines = [f"{report.title}"]
    for check in report.checks:
        mark = _paint("PASS", "32", color) if check.passed else _paint("FAIL", "31", color)
        lines.append(f"  {mark}  {check.component.ljust(width)}  {check.name}")
        lines.append(f"        {' ' * width}  {_paint(check.detail, '2', color)}")
    total, failed = len(report.checks), len(report.failures)
    summary = f"{total - failed}/{total} checks passed"
    lines.append(_paint(summary, "32" if report.passed else "31", color))
    return "\n".join(lines)


def comparison_text(comparison: Comparison, color: bool, title: str = "tour") -> str:
    """The smoke test once, then one column per harness; details only for failed checks.

    With one harness (or none, when the smoke test failed) it is the plain report.
    """
    if len(comparison.runs) <= 1:
        return report_text(comparison.flattened(title), color)
    harnesses = comparison.harnesses
    rows = comparison.rows()
    component_width = max(len(component) for component, _ in rows)
    name_width = max(len(name) for _, name in rows)
    widths = [max(len(h), 4) for h in harnesses]
    smoke = report_text(comparison.smoke, color).splitlines()[:-1]
    lead = " " * (component_width + name_width + 4)
    header = "  ".join(h.ljust(w) for h, w in zip(harnesses, widths, strict=True))
    lines = [f"{title}: {' vs '.join(harnesses)}", *smoke[1:], f"  {lead}{header}".rstrip()]
    failed: list[str] = []
    for row in rows:
        cells: list[str] = []
        for harness, width in zip(harnesses, widths, strict=True):
            check = comparison.cell(harness, row)
            if check is None:
                cells.append(_paint("-".ljust(width), "2", color))
                continue
            mark = "PASS" if check.passed else "FAIL"
            cells.append(_paint(mark.ljust(width), "32" if check.passed else "31", color))
            if not check.passed:
                failed.append(f"  {harness}, {row[0]}, {row[1]}: {check.detail}")
        label = f"{row[0].ljust(component_width)}  {row[1].ljust(name_width)}"
        lines.append(f"  {label}  {'  '.join(cells)}".rstrip())
    lines += failed
    lines.append(_comparison_summary(comparison, color))
    return "\n".join(lines)


def _comparison_summary(comparison: Comparison, color: bool) -> str:
    smoke = comparison.smoke
    parts = [f"smoke {len(smoke.checks) - len(smoke.failures)}/{len(smoke.checks)}"]
    for run in comparison.runs:
        total, failed = len(run.report.checks), len(run.report.failures)
        parts.append(f"{run.harness} {total - failed}/{total}")
    return _paint(f"checks passed: {', '.join(parts)}", "32" if comparison.passed else "31", color)


def verdicts_markdown(report: Report, verdicts: tuple[Verdict, ...]) -> str:
    confirmed = sum(v.confirmed for v in verdicts)
    total, failed = len(report.checks), len(report.failures)
    lines = [
        f"{total - failed}/{total} tour checks passed; "
        f"{confirmed}/{len(verdicts)} PLACEHOLDER assumptions confirmed.",
        "",
        "| ID | Assumption | Confirmed by | Result |",
        "|---|---|---|---|",
    ]
    for v in verdicts:
        checks = ", ".join(f"{c}: {n}" for c, n in v.assumption.confirmed_by)
        result = "confirmed" if v.confirmed else "**not confirmed**"
        lines.append(f"| `{v.assumption.id}` | {v.assumption.statement} | {checks} | {result} |")
    return "\n".join(lines)


def components_text() -> str:
    rows = [(f"{c.emoji} {c.name}", c.repo, _ROLE_TEXT[c.role], c.part) for c in SERIES]
    widths = [max(len(r[i]) for r in rows) for i in range(3)]
    return "\n".join(
        f"{a.ljust(widths[0])}  {b.ljust(widths[1])}  {c.ljust(widths[2])}  {d}"
        for a, b, c, d in rows
    )


def components_markdown() -> str:
    lines = [
        "| Component | Repo | In the stack as | What it does here |",
        "|---|---|---|---|",
    ]
    lines += [_markdown_row(c) for c in SERIES]
    return "\n".join(lines)


def _markdown_row(c: Component) -> str:
    service = f" (`{c.service}`)" if c.service else ""
    return (
        f"| {c.emoji} {c.name} | [`{c.repo}`]({c.url}) | {_ROLE_TEXT[c.role]}{service} | {c.part} |"
    )


def _paint(text: str, code: str, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def pending_text(pending: PendingApproval) -> str:
    """What a person needs to decide on a held call, and the two commands to do it."""
    return "\n".join(
        (
            f"countersign: waiting for approval of {pending.describe()}",
            f"  approve:  stack approve {pending.short_token}",
            f"  refuse:   stack refuse {pending.short_token}",
        )
    )
