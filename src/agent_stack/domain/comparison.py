"""The tour run through several harnesses: one smoke test, then the same checks per harness."""

from dataclasses import dataclass, replace

from agent_stack.domain.checks import Check, Report


class HarnessError(ValueError):
    """The harness list given to the tour cannot be run."""


def harness_list(names: list[str] | None, default: str) -> tuple[str, ...]:
    """The harnesses to run, in the order given, each once; the default when none is given."""
    chosen = tuple(dict.fromkeys(n.strip() for n in names or ()))
    if any(not name for name in chosen):
        raise HarnessError("a harness name cannot be empty")
    return chosen or (default,)


@dataclass(frozen=True, slots=True)
class HarnessRun:
    harness: str
    report: Report


@dataclass(frozen=True, slots=True)
class Comparison:
    smoke: Report
    runs: tuple[HarnessRun, ...]

    @property
    def harnesses(self) -> tuple[str, ...]:
        return tuple(run.harness for run in self.runs)

    @property
    def passed(self) -> bool:
        return self.smoke.passed and bool(self.runs) and all(r.report.passed for r in self.runs)

    def rows(self) -> tuple[tuple[str, str], ...]:
        """Every (component, check) any harness ran, in the order they first appear."""
        keys = ((c.component, c.name) for run in self.runs for c in run.report.checks)
        return tuple(dict.fromkeys(keys))

    def cell(self, harness: str, row: tuple[str, str]) -> Check | None:
        for run in self.runs:
            if run.harness == harness:
                return next((c for c in run.report.checks if (c.component, c.name) == row), None)
        return None

    def flattened(self, title: str = "tour") -> Report:
        """One report: the smoke checks, then each harness's checks.

        With one harness this is the plain tour report. With more, each detail names its
        harness, so the JSON report still says which run a check came from.
        """
        several = len(self.runs) > 1
        checks = tuple(
            replace(check, detail=f"[{run.harness}] {check.detail}") if several else check
            for run in self.runs
            for check in run.report.checks
        )
        if several:
            title = f"{title}: {' vs '.join(self.harnesses)}"
        return Report(title, self.smoke.checks + checks)
