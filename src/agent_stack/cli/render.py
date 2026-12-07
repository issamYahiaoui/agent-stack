"""Plain terminal and Markdown renderings of reports and the component table."""

from agent_stack.domain.approvals import PendingApproval
from agent_stack.domain.assumptions import Verdict
from agent_stack.domain.checks import Report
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
