"""The site link checker: broken links, anchors and the one-header rule (PIPE-PAGES-R094)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.site_links import check_tree, main  # noqa: E402

HEADER = "<header data-sx-header></header>"


def _page(root: Path, rel: str, body: str, header: str = HEADER) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"<html><body>{header}{body}</body></html>", encoding="utf-8")


@pytest.mark.spec("PIPE-PAGES-R094")
def test_a_clean_tree_with_one_header_per_page_passes(tmp_path: Path) -> None:
    _page(
        tmp_path,
        "index.html",
        '<a href="/connectors/">c</a><a href="/proj/#top-id">p</a><a href="https://example.org/x">x</a>',
    )
    _page(tmp_path, "connectors/index.html", '<a href="../">home</a><img src="/a.png">')
    _page(tmp_path, "proj/index.html", '<h2 id="top-id">t</h2>')
    (tmp_path / "a.png").write_bytes(b"x")
    problems, outside = check_tree(tmp_path, origin="http://localhost:1")
    assert problems == [] and outside == {"https://example.org/x"}
    assert main([str(tmp_path), "--origin", "http://localhost:1"]) == 0


@pytest.mark.spec("PIPE-PAGES-R094")
def test_a_broken_link_and_a_missing_anchor_are_reported(tmp_path: Path) -> None:
    _page(tmp_path, "index.html", '<a href="/nowhere/">n</a><a href="/proj/#gone">g</a>')
    _page(tmp_path, "proj/index.html", "<p>x</p>", header="")
    problems, _ = check_tree(tmp_path, origin="http://localhost:1")
    assert "index.html: broken link /nowhere/" in problems
    assert "index.html: missing anchor /proj/#gone" in problems
    assert "proj/index.html: has 0 shared headers, expected 1" in problems
    assert main([str(tmp_path), "--origin", "http://localhost:1"]) == 1


@pytest.mark.spec("PIPE-PAGES-R094")
def test_an_app_route_fragment_is_not_an_anchor(tmp_path: Path) -> None:
    _page(tmp_path, "index.html", '<a href="/proj/#node=sdk">route</a>')
    _page(tmp_path, "proj/index.html", "<p>x</p>")
    problems, _ = check_tree(tmp_path, origin="http://localhost:1")
    assert problems == []


CONNECTOR_HEAD = '<link rel="stylesheet" href="a.css" data-cx-assets="baked"><link rel="stylesheet" href="/a.css" data-cx-assets="live">'


def _connector_site(
    root: Path, body: str = "", *, bars: int = 1, head: str = CONNECTOR_HEAD, h1: str = "demo-mcp"
) -> None:
    (root / "demo-mcp/assets").mkdir(parents=True)
    (root / "demo-mcp/assets/connector-page.json").write_text('{"name": "demo-mcp"}', encoding="utf-8")
    (root / "a.css").write_text("x", encoding="utf-8")
    (root / "demo-mcp/a.css").write_text("x", encoding="utf-8")
    _page(root, "demo-mcp/index.html", f"{'<div data-cx-bar></div>' * bars}<h1>{h1}</h1>{body}", header=HEADER + head)


@pytest.mark.spec("PIPE-PAGES-R103")
def test_a_conforming_connector_page_passes(tmp_path: Path) -> None:
    _connector_site(tmp_path, '<a href="https://example.org" target="_blank" rel="noopener noreferrer">s</a>')
    problems, _ = check_tree(tmp_path, origin="http://localhost:1")
    assert problems == []


@pytest.mark.spec("PIPE-PAGES-R103")
def test_a_connector_page_without_the_bar_or_with_two_headers_is_reported(tmp_path: Path) -> None:
    _connector_site(tmp_path, bars=0, head="")
    _page(tmp_path, "demo-mcp/other/index.html", "<div data-cx-bar></div>", header=HEADER + HEADER + CONNECTOR_HEAD)
    problems, _ = check_tree(tmp_path, origin="http://localhost:1")
    assert "demo-mcp/index.html: CONNECTOR_BAR_MISSING: has 0 connector bars, expected 1" in problems
    assert any("expected baked then live" in p for p in problems)
    assert "demo-mcp/other/index.html: has 2 shared headers, expected 1" in problems


@pytest.mark.spec("PIPE-PAGES-R103")
def test_the_home_heading_must_be_the_given_name_and_a_new_tab_link_must_be_noopener(tmp_path: Path) -> None:
    _connector_site(tmp_path, '<a href="https://example.org" target="_blank">s</a>', h1="Some Vendor")
    problems, _ = check_tree(tmp_path, origin="http://localhost:1")
    assert any("is not the given name 'demo-mcp'" in p for p in problems)
    assert any("lacks rel noopener noreferrer" in p for p in problems)
