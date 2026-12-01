"""Writes trajectories where the Trail job reads them."""

from pathlib import Path

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.domain.trajectory import Trajectory


class FileTrajectorySink:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def write(self, trajectory: Trajectory) -> str:
        self._directory.mkdir(parents=True, exist_ok=True)
        path = self._directory / f"{trajectory.task_id}.json"
        path.write_text(TrajectoryModel.from_domain(trajectory).model_dump_json(indent=2) + "\n")
        return str(path)
