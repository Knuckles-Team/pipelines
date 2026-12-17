"""Spec delivery is a native, flag-gated menu entry in the shared theme."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from scripts.sync_mkdocs_theme import sync_theme
from pipelines_hooks.core.repositories import repository_slug

THEME = ROOT / "templates/mkdocs-theme"
MAIN = (THEME / "overrides/main.html").read_text(encoding="utf-8")


@pytest.mark.spec("PIPE-PAGES-R018.1")
def test_flag_is_env_driven() -> None:
    base = (THEME / "base.mkdocs.yml").read_text(encoding="utf-8")
    assert "spec_delivery: !ENV [SPEC_DELIVERY_ENABLED, false]" in base
    workflow = (ROOT / ".github/workflows/pages_pipeline.yml").read_text(encoding="utf-8")
    assert "SPEC_DELIVERY_ENABLED: ${{ inputs.spec_dashboard_enabled }}" in workflow


def _sx(**extra):
    """The shell the MkDocs hook computes for a site with the given extra settings."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("shell_hook", THEME / "hooks/shell_hook.py")
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    config = {
        "site_name": "Scion SDK",
        "site_url": "https://example.test/scion-sdk/",
        "repo_url": "https://example.test/r",
        "extra": extra,
    }
    return hook.on_config(config)["extra"]["sx"]


@pytest.mark.spec("PIPE-PAGES-R018.2")
def test_entry_is_root_relative_and_flag_gated() -> None:
    off = _sx(ecosystem={"current": "scion-sdk"}, spec_delivery=False)
    on = _sx(ecosystem={"current": "scion-sdk"}, spec_delivery=True)
    assert "spec-delivery" not in off["footer"]
    assert 'href="https://example.test/scion-sdk/spec-delivery/"' in on["footer"]
    assert "github.io" not in MAIN and "{% if config.extra.spec_delivery %}" not in MAIN


@pytest.mark.spec("PIPE-PAGES-R018.3")
def test_there_is_no_second_dropdown_and_no_stacked_band() -> None:
    sx = _sx(ecosystem={"current": "scion-sdk"})
    assert (sx["brand"] + sx["project"] + sx["nav"]).count("<details") == 0
    assert "block announce" not in MAIN and "site-switcher" not in MAIN and "Ecosystem documentation" not in MAIN
    header = (THEME / "overrides/partials/header.html").read_text(encoding="utf-8")
    assert "<details" not in header and "md-header__source" not in header


@pytest.mark.spec("PIPE-PAGES-R018.4")
def test_site_urls_match_repos() -> None:
    from scripts.site_shell import load_shell, project_href

    shell = load_shell()
    for project in shell["projects"]:
        # Selector keys stay stable; destination URLs use the canonical repository.
        slug = repository_slug(project["slug"])
        assert project["slug"] == slug
        href = project_href(shell, project)
        assert href == (f"/{slug}/" if project.get("pages", True) else f"https://github.com/Knuckles-Team/{slug}")


@pytest.mark.spec("PIPE-PAGES-R018.5")
def test_theme_sync_check_passes_with_entry(tmp_path: Path) -> None:
    for mode in ("sync", "check"):
        assert sync_theme(source_root=ROOT, repository_root=tmp_path, content_source="docs", mode=mode) == []
    assert "focus-visible" in (THEME / "shell/shell.css").read_text(encoding="utf-8")
    assert "site-spec-delivery" not in (THEME / "extra.css").read_text(encoding="utf-8")


@pytest.mark.spec("PIPE-PAGES-R042")
def test_architecture_explorer_link_opens_the_current_repository_node() -> None:
    base = (THEME / "base.mkdocs.yml").read_text(encoding="utf-8")
    assert "architecture_explorer: !ENV [ARCHITECTURE_EXPLORER_ENABLED, false]" in base
    sx = _sx(ecosystem={"current": "scion-sdk"}, architecture_explorer=True, architecture_nodes={"scion-sdk": "sdk"})
    assert 'href="/architecture/#node=sdk"' in sx["footer"]
    assert 'href="/architecture/"' in sx["nav"] and 'target="_self"' in sx["nav"]
