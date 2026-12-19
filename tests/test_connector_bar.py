"""The connector bar (PIPE-PAGES-R101)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.site_shell import connector_bar_html  # noqa: E402

RECORD = {
    "id": "demo-mcp",
    "name": "demo-mcp",
    "version": "1.2.3",
    "category": {"key": "media", "title": "Media and entertainment", "order": 1},
    "hub_url": "/connectors/demo-mcp/",
    "category_url": "/connectors/media/",
    "home_url": "/",
    "repo_url": "https://github.com/Knuckles-Team/demo-mcp",
}


@pytest.mark.spec("PIPE-PAGES-R101")
def test_the_bar_lists_the_breadcrumb_and_the_actions_in_order() -> None:
    html = connector_bar_html(RECORD)
    assert html.count("data-cx-bar") == 1 and 'data-category="media"' in html and "<h1" not in html
    crumbs = re.findall(
        r'<li>(?:<a href="([^"]+)"[^>]*>([^<]+)</a>|<span aria-current="page">([^<]+)</span>)</li>', html
    )
    assert [c[1] or c[2] for c in crumbs] == ["Ecosystem", "Connectors", "Media and entertainment", "demo-mcp"]
    assert [c[0] for c in crumbs[:3]] == ["/", "/connectors/", "/connectors/media/"]
    actions = re.findall(r'class="cx-action[^"]*" href="([^"]+)"', html)
    assert actions == [
        "/",
        "/connectors/demo-mcp/",
        "/connectors/demo-mcp/#use-cases",
        "/architecture/#repo=demo-mcp",
        "https://github.com/Knuckles-Team/demo-mcp",
    ]
    assert html.index("Back to the ecosystem") < html.index("Source (opens in a new tab)")


@pytest.mark.spec("PIPE-PAGES-R101")
def test_only_the_source_link_opens_a_new_tab_and_it_is_noopener() -> None:
    html = connector_bar_html(RECORD)
    assert html.count('target="_blank"') == 1
    assert 'target="_blank" rel="noopener noreferrer">Source' in html
