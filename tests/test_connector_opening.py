"""The standard connector opening (PIPE-PAGES-R095)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.connector_opening import apply, repair  # noqa: E402

ROOT = Path(__file__).parents[1]
INDEX = """# Mealie - A2A | AG-UI | MCP

![PyPI - Version](https://img.shields.io/pypi/v/mealie-mcp)
![MCP Server](https://badge.mcpx.dev?type=server 'MCP Server')

*Version: 0.9.0*

## Overview

It includes a Model Context Protocol (MCP) server and an by default Agent2Agent (A2A) agent

Manage the operator's self-hosted Mealie instance through an MCP server!

This repository is actively maintained - Contributions are welcome!

## Usage
Run it.
"""
COPY = [
    {
        "repo": "mealie-mcp",
        "name": "Mealie",
        "sentence": "Browse recipes and plan meals in your Mealie kitchen.",
        "questions": ["What is on the meal plan?", "Find a vegetarian recipe.", "Add milk to the shopping list."],
        "changes_data": ["add_shopping_item"],
    }
]


def _repo(tmp_path: Path, copy: list | None = None) -> tuple[Path, Path | None]:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/index.md").write_text(INDEX, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "mealie-mcp"\nversion = "2.4.0"\ndescription = "Mealie MCP Server"\n', encoding="utf-8"
    )
    if copy is None:
        return tmp_path, None
    path = tmp_path / "copy.json"
    path.write_text(json.dumps(copy), encoding="utf-8")
    return tmp_path, path


@pytest.mark.spec("PIPE-PAGES-R095")
def test_the_opening_replaces_badges_and_version_and_keeps_the_sections(tmp_path: Path) -> None:
    root, copy = _repo(tmp_path, COPY)
    assert apply(root / "docs", copy_path=copy, pyproject=root / "pyproject.toml", repo="mealie-mcp")
    text = (root / "docs/index.md").read_text(encoding="utf-8")
    assert text.startswith(
        "# mealie-mcp\n\n*Connects Mealie.*\n\nBrowse recipes and plan meals in your Mealie kitchen."
    )
    assert "shields.io" not in text and "Version:" not in text and "actively maintained" not in text
    assert (
        text.index("**Ask your agent**")
        < text.index("**Use it through Arbora.**")
        < text.index("**Install it on its own**")
        < text.index("**What needs your approval.**")
    )
    assert "pip install mealie-mcp" in text and "`add_shopping_item`" in text
    assert "## Overview" in text and "## Usage" in text and "Run it." in text


@pytest.mark.spec("PIPE-PAGES-R095")
def test_known_damage_is_repaired(tmp_path: Path) -> None:
    root, copy = _repo(tmp_path, COPY)
    apply(root / "docs", copy_path=copy, pyproject=root / "pyproject.toml", repo="mealie-mcp")
    text = (root / "docs/index.md").read_text(encoding="utf-8")
    assert "and an Agent2Agent" in text and "Manage your self-hosted Mealie" in text
    assert repair("Query the operator's records") == "Query your records"
    assert repair("the operator's laptop") == "the operator's laptop"  # a real operator stays
    assert repair("Add to the operator's `Caddyfile`:") == "Add to your `Caddyfile`:"
    assert repair("Add to the operator's client's config") == "Add to your client's config"


@pytest.mark.spec("PIPE-PAGES-R095")
def test_every_page_of_the_docs_is_repaired(tmp_path: Path) -> None:
    from scripts.connector_opening import repair_tree

    docs = tmp_path / "docs"
    (docs / "deep").mkdir(parents=True)
    (docs / "deep/a.md").write_text("Use the operator's own key.\n", encoding="utf-8")
    (docs / "b.md").write_text("Nothing to fix.\n", encoding="utf-8")
    assert repair_tree(docs) == 1
    assert (docs / "deep/a.md").read_text(encoding="utf-8") == "Use your own key.\n"


@pytest.mark.spec("PIPE-PAGES-R095")
def test_a_connector_without_texts_takes_the_given_name_and_loses_the_badges(tmp_path: Path) -> None:
    root, _ = _repo(tmp_path)
    apply(root / "docs", copy_path=None, pyproject=root / "pyproject.toml", repo="mealie-mcp")
    text = (root / "docs/index.md").read_text(encoding="utf-8")
    assert text.startswith("# mealie-mcp\n\nMealie MCP Server") and "shields.io" not in text
    assert "**Ask your agent**" not in text and "pip install mealie-mcp" in text


@pytest.mark.spec("PIPE-PAGES-R095")
def test_the_connector_pipeline_turns_the_opening_on() -> None:
    text = (ROOT / ".github/workflows/connector_pipeline.yml").read_text(encoding="utf-8")
    assert "connector_opening_enabled: true" in text
    pages = (ROOT / ".github/workflows/pages_pipeline.yml").read_text(encoding="utf-8")
    assert "scripts/connector_opening.py" in pages and "Knuckles-Team/knuckles-team.github.io" in pages


DESIGNED = "\n".join(
    ["# Mealie", "", "Pages | Canopy | Organization", "", "Browse recipes.", ""]
    + [
        f"{h}\n\nText.\n"
        for h in (
            "## What you can ask",
            "## Use it through Arbora",
            "## Example",
            "## Tools by purpose",
            "## Settings",
            "## Development",
            "## License",
        )
    ]
)


@pytest.mark.spec("PIPE-PAGES-R095")
def test_a_designed_readme_is_the_page_home_verbatim() -> None:
    from scripts.connector_opening import rewrite

    assert rewrite(DESIGNED, "Mealie", "mealie-mcp", None, "") == DESIGNED.rstrip() + "\n"


@pytest.mark.spec("PIPE-PAGES-R095")
def test_a_designed_readme_with_a_missing_heading_or_many_badges_is_refused() -> None:
    from scripts.connector_opening import rewrite

    with pytest.raises(SystemExit, match="CONNECTOR_HOME_INVALID.*Settings"):
        rewrite(DESIGNED.replace("## Settings", "## Config"), "Mealie", "mealie-mcp", None, "")
    badges = "\n".join(f"[![b{i}](https://img.shields.io/x{i})](u)" for i in range(4))
    with pytest.raises(SystemExit, match="4 badges"):
        rewrite(DESIGNED.replace("Browse recipes.", badges), "Mealie", "mealie-mcp", None, "")


@pytest.mark.spec("PIPE-PAGES-R100")
def test_the_opening_heading_is_the_given_name_and_the_system_is_a_subtitle(tmp_path: Path) -> None:
    copy = [{**COPY[0], "name": "Mealie", "system": "the Mealie recipe server"}]
    root, path = _repo(tmp_path, copy)
    apply(root / "docs", copy_path=path, pyproject=root / "pyproject.toml", repo="mealie-mcp")
    text = (root / "docs/index.md").read_text(encoding="utf-8")
    assert text.startswith("# mealie-mcp\n\n*Connects the Mealie recipe server.*\n")
    assert 'find(intent="mealie-mcp tools")' in text


@pytest.mark.spec("PIPE-PAGES-R100")
def test_a_designed_home_whose_heading_is_not_the_given_name_is_refused() -> None:
    from scripts.connector_opening import rewrite

    with pytest.raises(SystemExit, match="CONNECTOR_NAME_MISMATCH"):
        rewrite(DESIGNED, "mealie-mcp", "mealie-mcp", None, "")
