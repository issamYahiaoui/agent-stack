"""Results of the checks the stack runs, and how they add up."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Check:
    component: str
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class Report:
    title: str
    checks: tuple[Check, ...]

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def failures(self) -> tuple[Check, ...]:
        return tuple(c for c in self.checks if not c.passed)
