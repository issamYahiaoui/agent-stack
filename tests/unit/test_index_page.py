import index_page


def test_every_project_is_listed_once_and_links_to_its_source():
    projects = index_page.load()
    page = index_page.page()
    assert len({p["repo"] for p in projects}) == len(projects) > 0
    for project in projects:
        assert project["group"] in index_page.GROUPS
        assert page.count(f'id="{project["repo"]}"') == 1
        assert f"{index_page.OWNER}/{project['repo']}" in page


def test_every_project_has_an_icon_of_its_own_and_its_tags():
    projects = index_page.load()
    page = index_page.page()
    assert len({p["icon"] for p in projects}) == len(projects)
    for project in projects:
        row = page.split(f'id="{project["repo"]}"')[1].split('class="acts"')[0]
        assert project["icon"] in row
        assert project["tags"]
        assert all(f'<li class="tag">{tag}</li>' in row for tag in project["tags"])


def test_the_map_draws_one_line_per_connection_between_known_projects():
    projects = index_page.load()
    known = {p["repo"] for p in projects}
    assert all(target in known for p in projects for target in p["feeds"])
    assert index_page.graph(projects).count("<path") == sum(len(p["feeds"]) for p in projects)


def test_a_project_without_a_playground_has_no_try_link():
    without = next(p for p in index_page.load() if p["try"] is None)
    row = index_page.page().split(f'id="{without["repo"]}"')[1].split("</li>")[0]
    assert "Try it" not in row


def test_text_from_the_project_list_is_escaped():
    project = index_page.load()[0] | {"text": "<script>x</script>"}
    assert "<script>x" not in index_page.body([project | {"feeds": []}])  # type: ignore[list-item]
