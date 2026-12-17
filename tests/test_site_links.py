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
