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
