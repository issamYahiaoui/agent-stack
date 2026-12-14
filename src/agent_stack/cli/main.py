"""`stack`: smoke-test the composed stack and follow one request through it."""

import argparse
import logging
import sys
import threading
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path

import httpx

from agent_stack.adapters.clock import SystemClock
from agent_stack.adapters.fakes import (
    FakeAgentRunner,
    FakeClock,
    FakeEvaluationStore,
    FakeMetricStore,
    FakeProbe,
    FakeTraceStore,
    FakeTracing,
)
from agent_stack.adapters.files import FileTrajectorySink, read_report, write_report
from agent_stack.adapters.http import (
    HttpAgentRunner,
    HttpApprovals,
    HttpHealthProbe,
    LokiEvaluationStore,
    PrometheusMetricStore,
    TempoTraceStore,
)
from agent_stack.adapters.logs import configure_logging
from agent_stack.adapters.tracing import OtelTracing
from agent_stack.application.approvals import announce_pending, decide
from agent_stack.application.evaluations import check_evaluations
from agent_stack.application.smoke import run_smoke
from agent_stack.application.tour import compare_harnesses
from agent_stack.cli.render import (
    comparison_text,
    components_markdown,
    components_text,
    pending_text,
    report_text,
    verdicts_markdown,
)
from agent_stack.config import StackSettings
from agent_stack.domain.approvals import ApprovalError, PendingApproval
from agent_stack.domain.assumptions import verdicts
from agent_stack.domain.checks import Report
from agent_stack.domain.comparison import Comparison, HarnessError, harness_list
from agent_stack.domain.components import probed
from agent_stack.domain.tour import TourTask

log = logging.getLogger("agent_stack.cli")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    color = sys.stdout.isatty() and not args.no_color
    if args.command == "components":
        print(components_markdown() if args.markdown else components_text())
        return 0
    if args.command == "contracts":
        return _contracts(Path(args.report), args.trail_passed, args.evals_passed)
    settings = StackSettings()
    configure_logging("stack", level=settings.log_level)
    if args.command == "evals":
        report = _evals(settings, args.commit or settings.git_commit, args.fake)
        print(report_text(report, color))
        return 0 if report.passed else 1
    if args.command in ("approve", "refuse"):
        return _decide(settings, args.token, approve=args.command == "approve", color=color)
    if args.command == "approvals":
        return _list_pending(settings)
    return _run_checks(args, settings, color)


def _run_checks(args: argparse.Namespace, settings: StackSettings, color: bool) -> int:
    """`stack smoke` and `stack tour`: print the result, write the JSON report, exit code."""
    if args.command == "smoke":
        report = _smoke(settings, args.fake)
        print(report_text(report, color))
    else:
        try:
            harnesses = harness_list(args.harness, TourTask().harness)
        except HarnessError as error:
            print(f"stack tour: {error}", file=sys.stderr)
            return 2
        title = "tour (fakes)" if args.fake else "tour"
        comparison = _tour(settings, harnesses, args.fake, args.no_traces)
        print(comparison_text(comparison, color, title))
        report = comparison.flattened(title)
    return _finish(report, args.report or settings.report_file)


def _finish(report: Report, report_file: str | None) -> int:
    fields = {
        "report": report.title,
        "passed": report.passed,
        "checks": len(report.checks),
        "failed": [f"{c.component}: {c.name}" for c in report.failures],
    }
    log.log(
        logging.INFO if report.passed else logging.ERROR, "checks done", extra={"fields": fields}
    )
    if report_file:
        write_report(report, Path(report_file))
    return 0 if report.passed else 1


def _decide(settings: StackSettings, token: str, *, approve: bool, color: bool) -> int:
    with httpx.Client() as client:
        check = decide(HttpApprovals(settings.shootout_url, client), token, approve)
    print(report_text(Report(f"stack {'approve' if approve else 'refuse'}", (check,)), color))
    return 0 if check.passed else 1


def _list_pending(settings: StackSettings) -> int:
    with httpx.Client() as client:
        try:
            waiting = HttpApprovals(settings.shootout_url, client).pending()
        except ApprovalError as error:
            print(f"stack approvals: {error}", file=sys.stderr)
            return 1
    print("\n\n".join(pending_text(p) for p in waiting) or "No call is waiting for approval.")
    return 0


@contextmanager
def _announcing(settings: StackSettings) -> Generator[None]:
    """In manual mode, print each destructive call that starts waiting, with the command."""
    if settings.countersign_approver != "manual":
        yield
        return
    done = threading.Event()

    def notify(pending: PendingApproval) -> None:
        print(pending_text(pending), flush=True)

    def watch() -> None:
        with httpx.Client() as client:
            announce_pending(
                HttpApprovals(settings.shootout_url, client),
                notify,
                clock=SystemClock(),
                stop=done.is_set,
            )

    watcher = threading.Thread(target=watch, name="approvals", daemon=True)
    watcher.start()
    try:
        yield
    finally:
        done.set()
        watcher.join(timeout=5)


def _contracts(report_file: Path, trail_passed: bool, evals_passed: bool) -> int:
    report = read_report(report_file)
    print(verdicts_markdown(report, verdicts(report, trail_passed, evals_passed)))
    return 0 if report.passed and trail_passed else 1


def _evals(settings: StackSettings, commit: str, fake: bool) -> Report:
    if fake:
        return check_evaluations(FakeEvaluationStore(commit), commit, FakeClock())
    with httpx.Client() as client:
        store = LokiEvaluationStore(settings.beacon_url, client)
        return check_evaluations(store, commit, SystemClock(), settings.wait_seconds)


def _smoke(settings: StackSettings, fake: bool) -> Report:
    if fake:
        return run_smoke(FakeProbe(), probed(), FakeClock())
    with httpx.Client() as client:
        probe = HttpHealthProbe(settings.base_urls(), client)
        return run_smoke(probe, probed(), SystemClock(), settings.wait_seconds)


def _tour(
    settings: StackSettings, harnesses: tuple[str, ...], fake: bool, no_traces: bool
) -> Comparison:
    task = TourTask(context_budget=settings.context_budget)
    sink = FileTrajectorySink(Path(settings.trajectories_dir), per_harness=len(harnesses) > 1)
    if fake:
        smoke = run_smoke(FakeProbe(), probed(), FakeClock())
        runs = compare_harnesses(
            FakeAgentRunner(),
            task,
            harnesses,
            tracing=FakeTracing(),
            clock=FakeClock(),
            traces=None if no_traces else FakeTraceStore(task, harnesses),
            sink=sink,
            metrics=None if no_traces else FakeMetricStore(),
        )
        return Comparison(smoke, runs)
    services = [c for c in probed() if not (no_traces and c.key == "beacon")]
    with httpx.Client() as client:
        smoke = run_smoke(
            HttpHealthProbe(settings.base_urls(), client),
            services,
            SystemClock(),
            settings.wait_seconds,
        )
        if not smoke.passed:
            return Comparison(smoke, ())
        traces = None
        if settings.tempo_url and not no_traces:
            traces = TempoTraceStore(settings.tempo_url, client)
        metrics = None if no_traces else PrometheusMetricStore(settings.beacon_url, client)
        runner = HttpAgentRunner(settings.shootout_url, client, settings.run_timeout_seconds())
        tracing = OtelTracing()
        try:
            with _announcing(settings):
                runs = compare_harnesses(
                    runner,
                    task,
                    harnesses,
                    tracing=tracing,
                    clock=SystemClock(),
                    traces=traces,
                    sink=sink,
                    metrics=metrics,
                )
        finally:
            tracing.shutdown()
        return Comparison(smoke, runs)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stack", description=__doc__)
    parser.add_argument("--no-color", action="store_true", help="plain output")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("components", help="map each component to its repo")
    listing.add_argument("--markdown", action="store_true", help="print a Markdown table")
    smoke = commands.add_parser("smoke", help="check every service is healthy")
    smoke.add_argument("--fake", action="store_true", help="use in-process fakes")
    smoke.add_argument("--report", help="also write the report as JSON to this file")
    tour = commands.add_parser("tour", help="follow one request through every component")
    tour.add_argument("--fake", action="store_true", help="use in-process fakes")
    tour.add_argument("--no-traces", action="store_true", help="run without Beacon")
    tour.add_argument("--report", help="also write the report as JSON to this file")
    tour.add_argument(
        "--harness",
        action="append",
        metavar="NAME",
        help="run the tour through this Shootout harness; repeat to compare (default: baseline)",
    )
    for verb, what in (("approve", "approve"), ("refuse", "refuse")):
        decision = commands.add_parser(
            verb, help=f"{what} a destructive call Countersign is holding (manual mode)"
        )
        decision.add_argument("token", help="the token the tour printed (8 characters or more)")
    commands.add_parser("approvals", help="list destructive calls waiting for approval")
    contracts = commands.add_parser(
        "contracts", help="which PLACEHOLDER assumptions a tour report confirms (Markdown)"
    )
    contracts.add_argument("report", help="JSON report written by `stack tour --report`")
    contracts.add_argument(
        "--trail-passed", action="store_true", help="Trail exited 0 on the tour's trajectory"
    )
    contracts.add_argument(
        "--evals-passed", action="store_true", help="`stack evals` passed after the run"
    )
    evals = commands.add_parser(
        "evals", help="check Trail's gen_ai.evaluation.result events reached Beacon"
    )
    evals.add_argument("--commit", help="the commit to look for (default: GIT_COMMIT)")
    evals.add_argument("--fake", action="store_true", help="use an in-process fake")
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
