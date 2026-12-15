"""`make bench-compose`: the timed window, warm-up, failures, and the README row."""

import json

import pytest

import bench_compose as bc
import stats


class Recorder:
    """A fake stack: `start` takes 2 ticks, health passes after `slow` ticks more."""

    def __init__(self, slow: int = 3, healthy: bool = True) -> None:
        self.now = 0.0
        self.slow, self.ok = slow, healthy
        self.calls: list[str] = []

    def clock(self) -> float:
        return self.now

    def start(self) -> None:
        self.calls.append("start")
        self.now += 2

    def healthy(self) -> bool:
        self.calls.append("healthy")
        self.now += self.slow
        return self.ok

    def stop(self) -> None:
        self.calls.append("stop")
        self.now += 100  # never part of the timed window


def test_each_run_times_start_to_healthy_and_leaves_stop_out() -> None:
    fake = Recorder()
    samples = bc.measure(fake.start, fake.healthy, fake.stop, clock=fake.clock, warmup=0, runs=3)
    assert samples == [5.0, 5.0, 5.0]
    assert fake.calls == ["start", "healthy", "stop"] * 3


def test_warm_up_runs_are_not_counted() -> None:
    fake = Recorder()
    samples = bc.measure(fake.start, fake.healthy, fake.stop, clock=fake.clock, warmup=2, runs=30)
    assert len(samples) == 30
    assert fake.calls.count("start") == 32


def test_a_stack_that_never_gets_healthy_fails_and_is_still_stopped() -> None:
    fake = Recorder(healthy=False)
    with pytest.raises(bc.ColdStartError, match="run 1"):
        bc.measure(fake.start, fake.healthy, fake.stop, clock=fake.clock, warmup=0, runs=3)
    assert fake.calls == ["start", "healthy", "stop"]


def test_the_defaults_meet_the_benchmark_rules() -> None:
    assert bc.RUNS >= 30 and bc.WARMUP >= 1


def test_summary_reports_percentiles_in_seconds() -> None:
    result = bc.summary([float(s) for s in range(1, 101)])
    assert result == {"p50_s": 50.5, "p95_s": 95.05, "min_s": 1.0, "max_s": 100.0}


def test_the_readme_has_the_cold_start_row_from_the_committed_result() -> None:
    compose = json.loads((stats.RESULTS / "compose.json").read_text())
    assert compose["runs"] >= 30 and len(compose["cold_start"]["raw_s"]) == compose["runs"]
    metric, value, how = stats._cold_start_row(compose)  # pyright: ignore[reportPrivateUsage]
    row = f"| {metric} | {value} | {how} |"
    assert row in stats.README.read_text()
    assert "make bench-compose" in how
