"""Writes trajectories where the Trail job reads them, and the tour report as JSON."""

from dataclasses import asdict
from pathlib import Path

from pydantic import BaseModel

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.domain.checks import Check, Report
from agent_stack.domain.trajectory import Trajectory


class FileTrajectorySink:
    """One file per task, `<task_id>.json`; with `per_harness`, `<task_id>.<harness>.json`."""

    def __init__(self, directory: Path, *, per_harness: bool = False) -> None:
        self._directory = directory
        self._per_harness = per_harness

    def write(self, trajectory: Trajectory) -> str:
        self._directory.mkdir(parents=True, exist_ok=True)
        stem = trajectory.task_id
        if self._per_harness:
            stem = f"{stem}.{trajectory.harness}"
        path = self._directory / f"{stem}.json"
        path.write_text(TrajectoryModel.from_domain(trajectory).model_dump_json(indent=2) + "\n")
        return str(path)


class CheckModel(BaseModel):
    component: str
    name: str
    passed: bool
    detail: str


class ReportModel(BaseModel):
    """The tour report as JSON, read back by `stack contracts`."""

    title: str
    passed: bool
    checks: list[CheckModel]

    @classmethod
    def from_domain(cls, report: Report) -> "ReportModel":
        checks = [CheckModel(**asdict(c)) for c in report.checks]
        return cls(title=report.title, passed=report.passed, checks=checks)

    def to_domain(self) -> Report:
        return Report(self.title, tuple(Check(**c.model_dump()) for c in self.checks))


def write_report(report: Report, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ReportModel.from_domain(report).model_dump_json(indent=2) + "\n")


def read_report(path: Path) -> Report:
    return ReportModel.model_validate_json(path.read_text()).to_domain()
