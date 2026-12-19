"""Shared MkDocs theme assets stay byte-identical and accessible."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.sync_mkdocs_theme import (
    ARCHITECTURE_EXPLORER_URL,
    RUNTIME_DIAGRAM_URL,
    THEME_FILES,
    ThemeSyncError,
    sync_theme,
)


ROOT = Path(__file__).parents[1]


def test_sync_then_check_is_byte_identical_and_detects_drift(tmp_path: Path) -> None:
    assert (
        sync_theme(
            source_root=ROOT,
            repository_root=tmp_path,
            content_source="docs",
            mode="sync",
        )
        == []
    )
    assert (
        sync_theme(
            source_root=ROOT,
            repository_root=tmp_path,
            content_source="docs",
            mode="check",
        )
        == []
    )

    generated = tmp_path / "docs/stylesheets/extra.css"
    generated.write_text("/* local drift */\n", encoding="utf-8")
    assert sync_theme(
        source_root=ROOT,
        repository_root=tmp_path,
        content_source="docs",
        mode="check",
    ) == ["generated file differs: docs/stylesheets/extra.css"]


def test_sync_rejects_path_escape_and_check_does_not_create_files(tmp_path: Path) -> None:
    with pytest.raises(ThemeSyncError, match="contained relative path"):
        sync_theme(
            source_root=ROOT,
            repository_root=tmp_path,
            content_source="../outside",
            mode="sync",
        )

    assert sync_theme(
        source_root=ROOT,
        repository_root=tmp_path,
        content_source="pages",
        mode="check",
    )
    assert not (tmp_path / "pages").exists()


@pytest.mark.spec("PIPE-PAGES-R003")
def test_theme_components_use_accessible_native_controls() -> None:
    from scripts.site_shell import header_html, load_shell

    css = (ROOT / "templates/mkdocs-theme/extra.css").read_text(encoding="utf-8")
    shell_css = (ROOT / "templates/mkdocs-theme/shell/shell.css").read_text(encoding="utf-8")
    header = header_html(load_shell(), current="scion-sdk", section="canopy")

    assert "<details" not in header and 'class="sx-projects"' not in header
    assert 'aria-current="page"' in header
    assert "<script" not in header.lower()
    assert ":focus-visible" in css and ":focus-visible" in shell_css
    assert "prefers-reduced-motion: reduce" in css
    assert css.count("{") == css.count("}") and shell_css.count("{") == shell_css.count("}")


def test_all_seven_product_logo_assets_remain_canonical() -> None:
    # spec: PIPE-PAGES-R007
    logos = ROOT / "templates/mkdocs-theme/assets/brands"
    expected = {
        "tuig-logo-v1.png",
        "scion-sdk-logo-v1.png",
        "medulla-logo-v1.png",
        "overstory-logo-v1.png",
        "axil-logo-v1.png",
        "arbora-logo-v1.png",
        "meristem-logo-v1.png",
    }

    expected_sources = {f"assets/brands/{name}" for name in expected}
    configured_sources = {item.source for item in THEME_FILES if item.source.startswith("assets/brands/")}

    family = expected | {
        f"{slug}-logo-v1.png"
        for slug in (
            "understory",
            "arbora-city",
            "autoversioner",
            "pipelines",
            "universal-skills",
            "skill-graphs",
            "repository-manager",
            "connector",
        )
    }
    assert {path.name for path in logos.glob("*.png")} == family
    assert {path.name for path in logos.glob("*.svg")} == {name.replace(".png", ".svg") for name in family - expected}
    assert configured_sources == expected_sources
    for name in expected:
        assert (logos / name).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_theme_override_is_served_from_the_theme_checkout() -> None:
    base = (ROOT / "templates/mkdocs-theme/base.mkdocs.yml").read_text(encoding="utf-8")
    custom_dirs = [
        line.split(":", 1)[1].strip() for line in base.splitlines() if line.strip().startswith("custom_dir:")
    ]
    assert custom_dirs == [".pipeline-theme/templates/mkdocs-theme/overrides"]
    assert not [item for item in THEME_FILES if item.source.startswith("overrides/")]


def test_runtime_diagram_is_not_a_theme_asset() -> None:
    assert not [item for item in THEME_FILES if "runtime-architecture" in item.source]
    assert not list((ROOT / "templates/mkdocs-theme/assets").glob("runtime-architecture.*"))


def _page(tmp_path: Path, text: str) -> Path:
    sync_theme(source_root=ROOT, repository_root=tmp_path, content_source="docs", mode="sync")
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs/index.md").write_text(text, encoding="utf-8")
    return tmp_path


def test_check_requires_no_local_runtime_diagram_copy(tmp_path: Path) -> None:
    root = _page(tmp_path, f"[![Runtime]({RUNTIME_DIAGRAM_URL})]({ARCHITECTURE_EXPLORER_URL})\n")
    assert not (root / "docs/assets/runtime-architecture.svg").exists()
    assert sync_theme(source_root=ROOT, repository_root=root, content_source="docs", mode="check") == []


@pytest.mark.parametrize("target", ["assets/runtime-architecture.svg", "../docs/assets/runtime-architecture.svg"])
def test_check_rejects_local_runtime_diagram_references(tmp_path: Path, target: str) -> None:
    root = _page(tmp_path, f"![Runtime]({target})\n")
    assert sync_theme(source_root=ROOT, repository_root=root, content_source="docs", mode="check") == [
        f"runtime diagram must be referenced as {RUNTIME_DIAGRAM_URL}: docs/index.md"
    ]


@pytest.mark.spec("PIPE-PAGES-R042")
def test_check_requires_the_diagram_to_link_the_explorer(tmp_path: Path) -> None:
    root = _page(tmp_path, f"![Runtime]({RUNTIME_DIAGRAM_URL})\n")
    assert sync_theme(source_root=ROOT, repository_root=root, content_source="docs", mode="check") == [
        f"runtime diagram must link the explorer at {ARCHITECTURE_EXPLORER_URL}: docs/index.md"
    ]


@pytest.mark.spec("PIPE-PAGES-R001")
def test_shared_ecosystem_links_use_canonical_repository_urls() -> None:
    # spec: PIPE-PAGES-R011
    from scripts.site_shell import find_project, load_shell, project_href

    shell = load_shell()
    base = (ROOT / "templates/mkdocs-theme/base.mkdocs.yml").read_text()
    assert "sites:" not in base  # the one project list is the shell data
    for old, new, name in (
        ("epistemic-graph", "medulla", "Medulla"),
        ("agent-utilities", "meristem", "Meristem"),
        ("agent-webui", "overstory", "Overstory"),
        ("agent-connector-sdk", "scion-sdk", "Scion SDK"),
    ):
        project = find_project(shell, new)
        assert project is not None and project["name"] == name
        assert project_href(shell, project) == f"/projects/{new}/"
        assert find_project(shell, old) is None


@pytest.mark.spec("PIPE-PAGES-R042")
def test_check_refuses_the_old_explorer_address(tmp_path: Path) -> None:
    from scripts.sync_mkdocs_theme import ARCHITECTURE_EXPLORER_LEGACY_URL

    root = _page(tmp_path, f"See the [explorer]({ARCHITECTURE_EXPLORER_LEGACY_URL}#sdk).\n")
    assert sync_theme(source_root=ROOT, repository_root=root, content_source="docs", mode="check") == [
        f"the explorer moved; replace {ARCHITECTURE_EXPLORER_LEGACY_URL} with {ARCHITECTURE_EXPLORER_URL}: docs/index.md"
    ]
