from print3d.projectdir import SECTIONS, init_project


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
    for s in ("People", "Brief", "Decisions", "Source model (licence, author, URL)", "Parameters", "Status", "Next step"):
        assert f"## {s}" in text
    assert text.index("## People") < text.index("## Brief")
    assert len(SECTIONS) == 7
