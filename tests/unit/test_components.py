import re
from pathlib import Path

from agent_stack.cli.render import components_markdown
from agent_stack.domain.components import SERIES, Role, by_key, probed

README = Path(__file__).parents[2] / "README.md"


def test_every_sibling_in_the_series_footer_is_mapped() -> None:
    footer = README.read_text().split("<!-- SERIES:START -->")[1]
    repos = set(re.findall(r"\[`([\w-]+)`\]", footer)) - {"agent-stack"}
    assert repos == {c.repo for c in SERIES}


def test_services_have_a_health_path_and_others_do_not_get_probed() -> None:
    for component in SERIES:
        if component.role is Role.SERVICE:
            assert component.health_path and component.service
    assert {c.key for c in probed()} == {"tape", "shootout", "ledger", "gatekeeper", "beacon"}


def test_images_are_lowercase_ghcr_names() -> None:
    assert by_key("ledger").image == "ghcr.io/issamyahiaoui/agent-memory-ledger"


def test_markdown_table_has_one_row_per_component() -> None:
    rows = components_markdown().splitlines()[2:]
    assert len(rows) == len(SERIES)
    assert "[`rag-pr-gate`](https://github.com/issamYahiaoui/rag-pr-gate)" in rows[6]


def test_unknown_key_raises() -> None:
    try:
        by_key("nope")
    except KeyError:
        return
    raise AssertionError("expected KeyError")


def test_readme_components_table_is_generated_from_the_code() -> None:
    block = (
        README.read_text().split("<!-- COMPONENTS:START -->")[1].split("<!-- COMPONENTS:END -->")[0]
    )
    assert block.strip() == components_markdown()
