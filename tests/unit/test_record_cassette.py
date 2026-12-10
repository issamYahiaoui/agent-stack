"""`make record`: provenance of the cassette and the README note that states it."""

from datetime import UTC, datetime

import pytest

import record_cassette as rc


def test_provenance_names_the_provider_host_model_and_day() -> None:
    late = datetime(2026, 12, 10, 23, tzinfo=UTC)
    meta = rc.provenance("https://api.example.com/v1", "m-1", late)
    assert meta == rc.Provenance(provider="api.example.com", model="m-1", recorded="2026-12-10")


def test_the_note_says_whether_the_answer_is_synthetic() -> None:
    real = rc.Provenance(provider="api.example.com", model="m-1", recorded="2026-12-10")
    assert "from `m-1` at `api.example.com`" in rc.note(real)
    fake = real.model_copy(update={"synthetic": True})
    assert "synthetic" in rc.note(fake) and "api.example.com" not in rc.note(fake)


def test_render_rewrites_only_the_marked_block() -> None:
    readme = f"top\n{rc.START}\nold\n{rc.END}\nbottom\n"
    meta = rc.Provenance(provider="p", model="m", recorded="2026-01-01")
    assert rc.render(readme, meta) == f"top\n{rc.START}\n{rc.note(meta)}\n{rc.END}\nbottom\n"


def test_the_readme_states_where_the_committed_cassette_came_from() -> None:
    assert rc.check() == 0


def test_record_refuses_to_start_without_provider_key_and_model(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("PROVIDER_BASE_URL", "LLM_API_KEY", "PROVIDER_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PROVIDER_BASE_URL", "https://api.example.com/v1")
    assert rc.main([]) == 2
    assert "LLM_API_KEY, PROVIDER_MODEL" in capsys.readouterr().out
