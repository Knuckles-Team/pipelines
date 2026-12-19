"""A hub connector publishes redirects only, and its repository is checked for that (PIPE-PAGES-R120, R121)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pipelines_hooks.connector import pages, redirects

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import connector_pages_redirects  # noqa: E402


def _repo(base: Path) -> Path:
    repo = base / "demo-mcp"
    (repo / "docs" / "usage").mkdir(parents=True)
    for name in ("index.md", "usage/index.md", "usage/install.md", "Release_Notes.md"):
        (repo / "docs" / name).write_text("# T\n", encoding="utf-8")
    return repo


@pytest.mark.spec("PIPE-PAGES-R120")
def test_each_old_address_forwards_to_its_section_of_the_hub_page(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    out = tmp_path / "site"
    written = redirects.write(repo, out, "demo-mcp")
    assert sorted(written) == ["/", "Release_Notes/", "architecture/", "spec-delivery/", "usage/", "usage/install/"]
    home = (out / "index.html").read_text(encoding="utf-8")
    assert 'url=https://knuckles-team.github.io/connectors/demo-mcp/#doc-home"' in home
    install = (out / "usage/install/index.html").read_text(encoding="utf-8")
    assert "/connectors/demo-mcp/#doc-usage-install" in install and 'rel="canonical"' in install
    assert "#doc-release-notes" in (out / "Release_Notes/index.html").read_text(encoding="utf-8")
    assert "/connectors/demo-mcp/" in (out / "404.html").read_text(encoding="utf-8")
    assert "/architecture/#repo=demo-mcp" in (out / "spec-delivery/index.html").read_text(encoding="utf-8")
    assert sorted(p.name for p in out.rglob("*") if p.is_file()) == ["404.html"] + ["index.html"] * 6
    assert [p for p in out.rglob("*") if p.suffix in {".css", ".js", ".md"}] == []


@pytest.mark.spec("PIPE-PAGES-R120")
def test_the_command_writes_the_redirects_and_names_the_connector(tmp_path: Path, capsys) -> None:
    repo = _repo(tmp_path)
    assert connector_pages_redirects.main([str(repo), "--out", str(tmp_path / "o")]) == 0
    assert "6 redirect pages for demo-mcp" in capsys.readouterr().out
    assert (tmp_path / "o" / "index.html").is_file()


@pytest.mark.spec("PIPE-PAGES-R121")
def test_a_hub_connector_needs_no_site_configuration_and_may_carry_no_stylesheet(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "README.md").write_text(
        "[Pages](https://knuckles-team.github.io/demo-mcp/) "
        "[Canopy](https://knuckles-team.github.io/architecture/#repo=demo-mcp) "
        "[Org](https://knuckles-team.github.io/)\n",
        encoding="utf-8",
    )
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "connector.yml").write_text("with:\n  pages-hub: true\n", encoding="utf-8")
    assert pages.check(repo, hub=True) == []
    assert any(line.startswith("CP001") for line in pages.check(repo))
    workflow = repo / ".github" / "workflows" / "connector.yml"
    workflow.write_text("name: x\n", encoding="utf-8")
    assert [line.split(":")[0] for line in pages.check(repo, hub=True)] == ["CP007 .github/workflows/connector.yml"]
    workflow.write_text("with:\n  pages-hub: true\n", encoding="utf-8")
    (repo / "docs" / "extra.css").write_text("a{}", encoding="utf-8")
    assert [line.split(":")[0] for line in pages.check(repo, hub=True)] == ["CP006 docs/extra.css"]
    (repo / "docs" / "extra.css").unlink()
    (repo / "docs" / "index.md").unlink()
    assert [line.split(" ")[0] for line in pages.check(repo, hub=True)] == ["CP004"]


@pytest.mark.spec("PIPE-PAGES-R123")
def test_a_project_forwards_to_its_hub_page_from_a_pages_folder_and_from_the_delivery_address(tmp_path: Path) -> None:
    repo = tmp_path / "core-one"
    (repo / "pages").mkdir(parents=True)
    (repo / "pages" / "index.md").write_text("# T\n", encoding="utf-8")
    (repo / "pages" / "guide.md").write_text("# G\n", encoding="utf-8")
    out = tmp_path / "site"
    written = redirects.write(repo, out, "core-one", "docs", "projects")
    assert sorted(written) == ["/", "architecture/", "guide/", "spec-delivery/"]
    assert "/projects/core-one/#doc-guide" in (out / "guide/index.html").read_text(encoding="utf-8")
    assert "/projects/core-one/" in (out / "404.html").read_text(encoding="utf-8")
    delivery = (out / "spec-delivery/index.html").read_text(encoding="utf-8")
    assert "/architecture/#repo=core-one" in delivery and "spec-delivery" not in delivery.replace("spec-delivery/index", "")


@pytest.mark.spec("PIPE-PAGES-R123")
def test_the_kind_of_a_repository_comes_from_the_front_site_registry_and_an_unlisted_one_stops() -> None:
    import front_site_kind

    document = {"connectors": [{"id": "a-mcp"}], "projects": [{"id": "core-one"}]}
    assert front_site_kind.kind("a-mcp", document) == "connectors"
    assert front_site_kind.kind("core-one", document) == "projects"
    with pytest.raises(ValueError, match="REPOSITORY_NOT_LISTED"):
        front_site_kind.kind("stray", document)


@pytest.mark.spec("PIPE-PAGES-R124")
def test_a_project_must_call_the_shared_pages_workflow_at_main_and_carry_no_stylesheet(tmp_path: Path) -> None:
    repo = tmp_path / "core-one"
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / "docs").mkdir()
    workflow = repo / ".github" / "workflows" / "pages.yml"
    workflow.write_text("uses: Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@main\n", encoding="utf-8")
    assert pages.check_project(repo) == []
    workflow.write_text("uses: Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@490076d\n", encoding="utf-8")
    assert [line.split(":")[0] for line in pages.check_project(repo)] == ["CP010 .github/workflows/pages.yml"]
    workflow.write_text("name: x\n", encoding="utf-8")
    (repo / "docs" / "extra.css").write_text("a{}", encoding="utf-8")
    assert [line.split(" ")[0] for line in pages.check_project(repo)] == ["CP010", "CP011"]
    workflow.unlink()
    assert pages.check_project(repo)[0].startswith("CP010 .github/workflows/pages.yml: missing")


@pytest.mark.spec("PIPE-PAGES-R123")
def test_both_documentation_folders_forward_and_only_the_rendered_one_names_a_section(tmp_path: Path) -> None:
    repo = tmp_path / "core-two"
    for name, page in (("docs", "guide.md"), ("pages", "story.md")):
        (repo / name).mkdir(parents=True)
        (repo / name / page).write_text("# T\n", encoding="utf-8")
    out = tmp_path / "site"
    written = redirects.write(repo, out, "core-two", "pages", "projects")
    assert {"guide/", "story/"} <= set(written)
    assert "#doc-guide" in (out / "guide/index.html").read_text(encoding="utf-8")
    assert "#doc-" not in (out / "story/index.html").read_text(encoding="utf-8")
