import json
from pathlib import Path

import pytest

from agent_stack.cli.main import main


def test_components_markdown(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["components", "--markdown"]) == 0
    assert "| 🔦 Beacon |" in capsys.readouterr().out


def test_fake_tour_passes_and_writes_c1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("STACK_TRAJECTORIES_DIR", str(tmp_path))
    assert main(["--no-color", "tour", "--fake"]) == 0
    assert "13/13 checks passed" in capsys.readouterr().out
    written = json.loads((tmp_path / "stack-tour.json").read_text())
    assert written["schema_version"] == "1"


def test_fake_smoke(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--no-color", "smoke", "--fake"]) == 0
    assert "5/5 checks passed" in capsys.readouterr().out


def test_smoke_against_nothing_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STACK_WAIT_SECONDS", "0")
    for key in ("TAPE", "LEDGER", "GATEKEEPER", "SHOOTOUT", "BEACON"):
        monkeypatch.setenv(f"STACK_{key}_URL", "http://127.0.0.1:9")
    assert main(["--no-color", "smoke"]) == 1


def test_tour_report_feeds_contracts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report = tmp_path / "tour.json"
    assert main(["--no-color", "tour", "--fake", "--report", str(report)]) == 0
    assert json.loads(report.read_text())["passed"] is True
    capsys.readouterr()
    assert main(["contracts", str(report), "--trail-passed", "--evals-passed"]) == 0
    out = capsys.readouterr().out
    assert "13/13 tour checks passed; 16/16 PLACEHOLDER assumptions confirmed." in out


def test_contracts_without_evals_leaves_trail_events_unconfirmed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = tmp_path / "tour.json"
    main(["--no-color", "tour", "--fake", "--report", str(report)])
    capsys.readouterr()
    assert main(["contracts", str(report), "--trail-passed"]) == 0
    assert "15/16 PLACEHOLDER assumptions confirmed." in capsys.readouterr().out


def test_contracts_fails_without_trail(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report = tmp_path / "tour.json"
    main(["--no-color", "tour", "--fake", "--report", str(report)])
    capsys.readouterr()
    assert main(["contracts", str(report)]) == 1
    assert "| `trail-run` |" in capsys.readouterr().out


def test_report_file_from_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STACK_REPORT_FILE", str(tmp_path / "smoke.json"))
    assert main(["--no-color", "smoke", "--fake"]) == 0
    assert len(json.loads((tmp_path / "smoke.json").read_text())["checks"]) == 5


def test_fake_tour_through_two_harnesses_side_by_side(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("STACK_TRAJECTORIES_DIR", str(tmp_path))
    report = tmp_path / "tour.json"
    argv = ["--no-color", "tour", "--fake", "--harness", "baseline", "--harness", "pydantic-ai"]
    assert main([*argv, "--report", str(report)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("tour (fakes): baseline vs pydantic-ai\n")
    assert "checks passed: smoke 5/5, baseline 8/8, pydantic-ai 8/8" in out
    for harness in ("baseline", "pydantic-ai"):
        written = json.loads((tmp_path / f"stack-tour.{harness}.json").read_text())
        assert written["harness"] == harness
    assert not (tmp_path / "stack-tour.json").exists()
    assert len(json.loads(report.read_text())["checks"]) == 5 + 2 * 8


def test_tour_refuses_an_empty_harness_name(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--no-color", "tour", "--fake", "--harness", ""]) == 2
    assert "harness name cannot be empty" in capsys.readouterr().err
