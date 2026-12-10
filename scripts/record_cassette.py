"""`make record`: re-record cassettes/tour.json from a real OpenAI-compatible provider.

    make record PROVIDER_BASE_URL=https://api.example.com/v1 LLM_API_KEY=... PROVIDER_MODEL=...

1. Starts the stubs as local processes, Tape in record mode with an empty cassette that
   forwards to the provider, and runs the tour through every harness in HARNESSES.
2. Starts them again with Tape in strict replay on the new cassette and runs the tour again,
   then lets Trail score the trajectories. Nothing is installed unless both pass.
3. Writes cassettes/tour.json, its provenance in cassettes/tour.meta.json (provider host, model,
   date; never the key), and the README note between the CASSETTE markers.

`python scripts/record_cassette.py check` fails if the README note does not match the metadata.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).parents[1]
CASSETTE = ROOT / "cassettes" / "tour.json"
META = ROOT / "cassettes" / "tour.meta.json"
README = ROOT / "README.md"
START, END = "<!-- CASSETTE:START -->", "<!-- CASSETTE:END -->"
DEFAULT_HARNESSES = "baseline pydantic-ai"


class RecordSettings(BaseSettings):
    """What `make record` needs. The key stays in memory and in the Tape process's env."""

    model_config = SettingsConfigDict(extra="ignore")

    provider_base_url: str = Field(min_length=1, pattern=r"^https?://")
    llm_api_key: SecretStr = Field(min_length=1)
    provider_model: str = Field(min_length=1)
    harnesses: str = DEFAULT_HARNESSES


class Provenance(BaseModel):
    """Where the answers in the cassette came from."""

    provider: str
    model: str
    recorded: str
    synthetic: bool = False


def provenance(base_url: str, model: str, now: datetime) -> Provenance:
    host = urlsplit(base_url).hostname or base_url
    return Provenance(provider=host, model=model, recorded=now.date().isoformat())


def note(meta: Provenance) -> str:
    if meta.synthetic:
        return (
            f"The answer in [`cassettes/tour.json`](cassettes/tour.json) is synthetic: it was "
            f"recorded on {meta.recorded} from the stub's deterministic responder, not a model. "
            f"Re-record it from a real provider with `make record` (see Development)."
        )
    return (
        f"The answer in [`cassettes/tour.json`](cassettes/tour.json) was recorded on "
        f"{meta.recorded} from `{meta.model}` at `{meta.provider}`, with `make record`. "
        f"Replays need no key."
    )


def render(readme: str, meta: Provenance) -> str:
    head, rest = readme.split(START, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{note(meta)}\n{END}{tail}"


def load_meta(path: Path = META) -> Provenance:
    return Provenance.model_validate_json(path.read_text())


def _tour(urls: Mapping[str, str], harnesses: list[str], out: Path) -> None:
    env = {
        **os.environ,
        **{f"STACK_{role.upper()}_URL": url for role, url in urls.items()},
        "STACK_TRAJECTORIES_DIR": str(out),
        "STACK_WAIT_SECONDS": "30",
    }
    env.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)
    flags = [arg for h in harnesses for arg in ("--harness", h)]
    cmd = [sys.executable, "-m", "agent_stack.cli.main", "--no-color", "tour", "--no-traces"]
    result = subprocess.run([*cmd, *flags], env=env, check=False)
    if result.returncode != 0:
        raise SystemExit(f"record: the tour failed (exit {result.returncode}); nothing installed")


def _record(settings: RecordSettings, work: Path) -> Path:
    from stack_stubs import trail  # noqa: PLC0415 - needs the stubs on the path
    from stack_stubs.local import stub_stack  # noqa: PLC0415

    cassette = work / "tour.json"
    harnesses = settings.harnesses.split()
    recording = {
        "TAPE_MODE": "record",
        "TAPE_CASSETTE": str(cassette),
        "TAPE_UPSTREAM_URL": settings.provider_base_url,
        "TAPE_UPSTREAM_KEY": settings.llm_api_key.get_secret_value(),
        "TAPE_UPSTREAM_MODEL": settings.provider_model,
    }
    with stub_stack(recording) as urls:
        _tour(urls, harnesses, work / "recorded")
    with stub_stack({"TAPE_MODE": "replay", "TAPE_CASSETTE": str(cassette)}) as urls:
        _tour(urls, harnesses, work / "replayed")
    if trail.main(work / "replayed") != 0:
        raise SystemExit("record: Trail failed the replayed trajectories; nothing installed")
    if settings.llm_api_key.get_secret_value() in cassette.read_text():
        raise SystemExit("record: the key ended up in the cassette; nothing installed")
    return cassette


def record(settings: RecordSettings, now: datetime) -> Provenance:
    with tempfile.TemporaryDirectory(prefix="stack-record-") as tmp:
        shutil.copyfile(_record(settings, Path(tmp)), CASSETTE)
    meta = provenance(settings.provider_base_url, settings.provider_model, now)
    META.write_text(meta.model_dump_json(indent=2) + "\n")
    README.write_text(render(README.read_text(), meta))
    return meta


def check() -> int:
    if render(README.read_text(), load_meta()) != README.read_text():
        print("record: the README cassette note is out of date; run `make record`")
        return 1
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["check"]:
        return check()
    required = ("PROVIDER_BASE_URL", "LLM_API_KEY", "PROVIDER_MODEL")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        print(f"record: set {', '.join(missing)} (for example `make record PROVIDER_MODEL=...`)")
        return 2
    settings = RecordSettings()  # pyright: ignore[reportCallIssue] - read from the environment
    meta = record(settings, datetime.now(UTC))
    print(f"record: cassettes/tour.json recorded from {meta.model} at {meta.provider}")
    print("record: review the diff, then commit cassettes/ and README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
