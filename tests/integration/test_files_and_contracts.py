from pathlib import Path

from agent_stack.adapters.contracts import TrajectoryModel
from agent_stack.adapters.fakes import tour_trajectory
from agent_stack.adapters.files import FileTrajectorySink, read_report, write_report
from agent_stack.domain.checks import Check, Report
from agent_stack.domain.tour import TourTask


def test_c1_round_trips_through_json(tmp_path: Path) -> None:
    original = tour_trajectory(TourTask(), "r1")
    path = Path(FileTrajectorySink(tmp_path / "out").write(original))
    restored = TrajectoryModel.model_validate_json(path.read_text()).to_domain()
    assert restored == original


def test_committed_trajectory_example_is_valid_c1() -> None:
    example = Path(__file__).parents[2] / "docs" / "examples" / "stack-tour.json"
    trajectory = TrajectoryModel.model_validate_json(example.read_text()).to_domain()
    assert trajectory.calls("forget")


def test_report_round_trips_through_json(tmp_path: Path) -> None:
    report = Report("tour", (Check("tape", "healthy", True, "up"), Check("x", "y", False, "z")))
    path = tmp_path / "nested" / "tour.json"
    write_report(report, path)
    assert read_report(path) == report
