import json

from print3d.projectdir import (PRIVATE_DIR, SECTIONS, SPEC_SECTIONS, enable_plugin, ensure_private_ignored,
                                find_projects, init_project)


def test_init_creates_layout_and_keeps_existing(tmp_path):
    d = tmp_path / "my model"
    d.mkdir()
    (d / "PROJECT.md").write_text("mine")
    init_project(d, "Vase")
    for sub in ("source", "preview", "print"):
        assert (d / sub).is_dir()
    assert (d / "PROJECT.md").read_text() == "mine"
    assert (d / "log.md").is_file()
    (d / "log.md").write_text("entry")
    init_project(d, "Other")
    assert (d / "log.md").read_text() == "entry"


def test_project_md_sections(tmp_path):
    d = init_project(tmp_path / "p", "Vase")
    text = (d / "PROJECT.md").read_text(encoding="utf-8")
    assert text.startswith("# Vase")
    for s in ("People", "Brief", "Source model (licence, author, URL)", "Parameters", "Status", "Next step"):
        assert f"## {s}" in text
    assert "## Decisions" not in text and "SPEC.md" in text  # decisions live in the spec
    assert text.index("## People") < text.index("## Brief")
    assert len(SECTIONS) == 6


def test_init_creates_private_area(tmp_path):
    d = init_project(tmp_path / "p", "Vase")
    assert (d / PRIVATE_DIR).is_dir()
    assert PRIVATE_DIR in (d / "PROJECT.md").read_text(encoding="utf-8")  # People points there


def test_projects_root_gitignore_created_and_kept(tmp_path):
    root = tmp_path / "projects"
    root.mkdir()
    ensure_private_ignored(root)
    text = (root / ".gitignore").read_text()
    assert f"{PRIVATE_DIR}/" in text.splitlines()
    (root / ".gitignore").write_text("*.tmp\n")  # the user's own file: append, don't replace
    ensure_private_ignored(root)
    ensure_private_ignored(root)
    lines = (root / ".gitignore").read_text().splitlines()
    assert "*.tmp" in lines and lines.count(f"{PRIVATE_DIR}/") == 1


def test_init_writes_spec_and_project_claude_md(tmp_path):
    d = init_project(tmp_path / "p", "Vase")
    spec = (d / "SPEC.md").read_text(encoding="utf-8")
    assert spec.startswith("# Vase")
    for name in ("Goal", "People", "Requirements", "Constraints", "Model", "Acceptance", "Decisions", "Open questions"):
        assert f"## {name}" in spec
    assert [n for n, _ in SPEC_SECTIONS][0] == "Goal"
    claude = (d / "CLAUDE.md").read_text(encoding="utf-8")
    assert "<!-- 3d-print:begin" in claude and "SPEC.md" in claude and "PROJECT.md" in claude


def test_init_keeps_user_spec_and_refreshes_only_the_managed_block(tmp_path):
    d = init_project(tmp_path / "p", "Vase")
    (d / "SPEC.md").write_text("my spec")
    claude = d / "CLAUDE.md"
    claude.write_text("my notes\n" + claude.read_text(encoding="utf-8").replace("SPEC.md", "OLD"))
    init_project(d, "Vase")
    assert (d / "SPEC.md").read_text() == "my spec"
    text = claude.read_text(encoding="utf-8")
    assert text.startswith("my notes\n") and "OLD" not in text and "SPEC.md" in text


def test_enable_plugin_creates_settings(tmp_path):
    assert enable_plugin(tmp_path) is True
    data = json.loads((tmp_path / ".claude/settings.json").read_text())
    assert data == {"enabledPlugins": {"3d-print@3d-print": True}}
    assert enable_plugin(tmp_path) is False  # already there: no write


def test_enable_plugin_keeps_other_keys(tmp_path):
    p = tmp_path / ".claude/settings.json"
    p.parent.mkdir()
    p.write_text(json.dumps({"model": "x", "enabledPlugins": {"other@m": False}}))
    enable_plugin(tmp_path)
    assert json.loads(p.read_text()) == {"model": "x", "enabledPlugins": {"other@m": False, "3d-print@3d-print": True}}


def test_init_enables_plugin(tmp_path):
    init_project(tmp_path / "hat", "Hat")
    data = json.loads((tmp_path / "hat/.claude/settings.json").read_text())
    assert data["enabledPlugins"]["3d-print@3d-print"] is True


def test_find_projects_includes_grouped_and_skips_private(tmp_path):
    for d in ("a", "group/b", "_private/c", ".hidden/d"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "PROJECT.md").write_text("# x")
    assert find_projects(tmp_path) == [tmp_path / "a", tmp_path / "group/b"]


def test_enable_plugin_respects_an_explicit_off(tmp_path):
    p = tmp_path / ".claude/settings.json"
    p.parent.mkdir()
    p.write_text(json.dumps({"enabledPlugins": {"3d-print@3d-print": False}}))
    assert enable_plugin(tmp_path) is False
    assert json.loads(p.read_text())["enabledPlugins"]["3d-print@3d-print"] is False
