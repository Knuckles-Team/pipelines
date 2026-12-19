"""The one site shell: header, footer, icons, connector reach and the registry-tolerant header."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from scripts.site_shell import (  # noqa: E402
    SHELL_DIR,
    copy_assets,
    drawer_links,
    footer_html,
    header_html,
    load_shell,
    project_html,
)

THEME = ROOT / "templates/mkdocs-theme"
SHELL = load_shell()


@pytest.mark.spec("PIPE-PAGES-R090")
def test_the_header_is_one_row_with_the_named_links_and_no_dropdown() -> None:
    header = header_html(SHELL, current="medulla", section="connectors")
    assert header.count("<details") == 0 and header.count("<header") == 1
    for label in ("Use", "Build", "Connectors", "Use cases", "Canopy", "Videos"):
        assert f">{label}" in header
    assert 'href="/"' in header and "Arbora ecosystem" in header
    assert 'data-sx-slug="medulla"' in header and 'aria-current="page"' in header
    assert "Ecosystem documentation" not in header
    css = (SHELL_DIR / "shell.css").read_text(encoding="utf-8")
    assert "--sx-height: 56px" in css and "--sx-height: 52px" in css


@pytest.mark.spec("PIPE-PAGES-R090")
def test_videos_link_is_hidden_until_a_published_video_exists() -> None:
    header = header_html(SHELL, current=None)
    video = header[header.index('href="/videos/"') :].split(">", 1)[0]
    assert "hidden" in video and 'data-sx-needs="video"' in video
    assert "data-sx-needs=video" in drawer_links(SHELL, "/assets/shell/")


@pytest.mark.spec("PIPE-PAGES-R090")
def test_the_header_tolerates_an_unavailable_registry() -> None:
    # The links are plain markup; the script only refreshes them and swallows a failed fetch.
    header = header_html(SHELL, current=None)
    assert header.count('target="_self"') >= 8 and "/connectors/" in header and "/architecture/" in header
    script = (SHELL_DIR / "shell.js").read_text(encoding="utf-8")
    assert ".catch(function () {" in script and "ctl.abort()" in script and "reg.projects.length" in script
    assert "innerHTML" in script and "function esc(" in script  # registry text is escaped before use


@pytest.mark.spec("PIPE-PAGES-R090")
def test_footer_and_drawer_carry_the_site_links() -> None:
    footer = footer_html(
        SHELL,
        repo="https://github.com/Knuckles-Team/x",
        extra_links=[("This project in Canopy", "/architecture/#node=sdk")],
    )
    assert footer.count("<footer") == 1 and "/contribute/" in footer and "/architecture/#node=sdk" in footer
    assert "Source of this site" in footer
    assert "Ecosystem home" in drawer_links(SHELL, "/assets/shell/") and "Understory" in drawer_links(
        SHELL, "/assets/shell/"
    )


@pytest.mark.spec("PIPE-PAGES-R092")
def test_every_project_has_an_icon_and_the_family_is_complete() -> None:
    for project in SHELL["projects"]:
        assert (SHELL_DIR / "icons" / f"{project['slug']}.png").read_bytes().startswith(b"\x89PNG")
    brands = THEME / "assets/brands"
    for slug in (
        "understory",
        "arbora-city",
        "autoversioner",
        "pipelines",
        "universal-skills",
        "skill-graphs",
        "repository-manager",
        "connector",
    ):
        svg = (brands / f"{slug}-logo-v1.svg").read_text(encoding="utf-8")
        assert 'viewBox="-10 -10 276 276"' in svg and "<title" in svg and 'fill="#' not in svg.split("<defs>")[0]
        assert (brands / f"{slug}-logo-v1.png").read_bytes().startswith(b"\x89PNG")
    glyphs = sorted(p.name for p in (SHELL_DIR / "icons").glob("connector-*.svg"))
    assert len(glyphs) == 9 and (SHELL_DIR / "icons/connector.svg").is_file()


@pytest.mark.spec("PIPE-PAGES-R090")
def test_copy_assets_writes_the_whole_shell(tmp_path: Path) -> None:
    written = {p.relative_to(tmp_path).as_posix() for p in copy_assets(tmp_path, tokens_css=":root{}")}
    assert {"shell.css", "shell.js", "tokens.css", "graph-mark.svg", "icons/arbora.png"} <= written


def test_project_html_falls_back_to_the_site_name_for_a_connector() -> None:
    assert "demo-mcp" in project_html(SHELL, None, "/a/", name="demo-mcp", href="/demo-mcp/")
    assert project_html(SHELL, None, "/a/") == ""
    assert json.loads((SHELL_DIR / "shell.json").read_text())["registry"] == "/ecosystem.json"
