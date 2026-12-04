"""Every image the stack runs is pinned, so one checkout always runs one exact stack."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
COMPOSE_FILES = ("docker-compose.yml", "compose.stubs.yml")
SIBLING = re.compile(r"ghcr\.io/issamyahiaoui/(?P<repo>[a-z0-9-]+):(?P<tag>[^\s`}]+)")
RELEASE_TAG = re.compile(r"0\.\d+\.\d+")
IMAGE_LINE = re.compile(r"^\s*image:\s*(?P<ref>\S+)\s*$", re.MULTILINE)
DEFAULT = re.compile(r"\$\{[A-Z_]+:-(?P<ref>[^}]+)\}")
LOCAL_BUILDS = {"agent-stack:local", "agent-stack-stubs:local"}


def image_refs(text: str) -> list[str]:
    """The image each `image:` line resolves to when no override variable is set."""
    refs: list[str] = []
    for match in IMAGE_LINE.finditer(text):
        ref = match["ref"]
        default = DEFAULT.fullmatch(ref)
        refs.append(default["ref"] if default else ref)
    return refs


def sibling_pins(text: str) -> dict[str, str]:
    return {m["repo"]: m["tag"] for m in SIBLING.finditer(text)}


def tag_of(ref: str) -> str | None:
    name = ref.rsplit("/", 1)[-1]
    return name.split(":", 1)[1] if ":" in name else None


def _read(name: str) -> str:
    return (ROOT / name).read_text()


@pytest.mark.parametrize("compose_file", COMPOSE_FILES)
def test_no_image_uses_latest_or_an_implicit_tag(compose_file: str) -> None:
    refs = image_refs(_read(compose_file))
    assert refs, f"no image lines found in {compose_file}"
    unpinned = [ref for ref in refs if tag_of(ref) in (None, "latest")]
    assert unpinned == [], f"{compose_file}: pin these images to a version: {unpinned}"


def test_every_sibling_is_pinned_to_a_release() -> None:
    pins = sibling_pins(_read("docker-compose.yml"))
    assert len(pins) == 6
    off_release = {repo: tag for repo, tag in pins.items() if not RELEASE_TAG.fullmatch(tag)}
    assert off_release == {}, f"sibling images must use a 0.x.y release tag: {off_release}"


def test_only_this_repo_builds_unpinned_local_images() -> None:
    refs = {ref for name in COMPOSE_FILES for ref in image_refs(_read(name))}
    assert {ref for ref in refs if tag_of(ref) == "local"} <= LOCAL_BUILDS


@pytest.mark.parametrize("other", [".env.example", "docs/contracts.md"])
def test_env_example_and_contracts_match_the_compose_pins(other: str) -> None:
    assert sibling_pins(_read(other)) == sibling_pins(_read("docker-compose.yml"))


def test_the_check_rejects_latest_and_untagged_images() -> None:
    text = (
        "services:\n"
        "  a:\n    image: ${A_IMAGE:-ghcr.io/issamyahiaoui/llm-replay-proxy:latest}\n"
        "  b:\n    image: postgres\n"
        "  c:\n    image: qdrant/qdrant:v1.20.3\n"
    )
    refs = image_refs(text)
    assert [tag_of(ref) for ref in refs] == ["latest", None, "v1.20.3"]
    assert not RELEASE_TAG.fullmatch(sibling_pins(text)["llm-replay-proxy"])
