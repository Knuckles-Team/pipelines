"""The spec-delivery dashboard renders from the shared theme (PIPE-PAGES-R071.2).

The page carries the published token block, its own stylesheet holds no raw
colour literal, and the phone contract — card tables, fluid sheet,
comfortable touch targets — is part of the emitted stylesheet.
"""

import re

from scripts import pages_tokens
from scripts.spec_dashboard import record, render
from tests import theme_fixture
from pathlib import Path


def snapshot():
    spec = record(
        {"spec_id": "S-1", "delivery_state": "SPECIFIED", "title": "Spec one"}, Path("specs/one/status.json"), "spec"
    )
    landed = record(
        {"id": "R1", "delivery_state": "VERIFIED"}, Path("specs/one/status.json"), "requirement", parent="S-1"
    )
    return {
        "repository": "owner/repo",
        "revision": "a" * 40,
        "captured_at": "2026-01-02T03:04:05+00:00",
        "records": [spec, landed],
        "github": {"issues": {"available": True, "items": []}},
    }


# spec: PIPE-PAGES-R071.2
def test_the_dashboard_page_carries_the_token_block_and_no_raw_colour():
    page = render(snapshot())
    css = page[page.index("<style>") : page.index("</head>")]

    # The published block is on the page, verified against the lock: the
    # package's own light values, the explicit dark selector and the
    # system-preference media query, exactly as the resolver re-expresses
    # them. The suite serves the fabricated package offline.
    assert f"/* {theme_fixture.PACKAGE} {theme_fixture.VERSION}: verified against the lock" in css
    assert ":root{--background:#e9ede5;--foreground:#111111;" in css
    assert ':root[data-theme="dark"]{--background:#121c17;--foreground:#f1f5eb;' in css
    assert "--muted-foreground:#c2d2bd;" in css
    assert "@media (prefers-color-scheme:dark){:root:not([data-theme=light]){" in css

    # The sheet's own vocabulary resolves through the package tokens.
    assert "--paper:var(--background)" in css
    assert "--blue:var(--status-info)" in css
    assert "--red:var(--destructive)" in css
    assert "font-size:var(--text-ui)" in css and "font:var(--text-meta) var(--mono)" in css
    assert "padding:var(--space-6)" in css and "border-radius:var(--radius-control)" in css
    assert "min-height:var(--target-comfortable)" in css

    # The sheet's own stylesheet holds no raw colour literal: no hex, no
    # rgb()/rgba(), no percent-encoded hex inside a data URI. The verified
    # token block is the source of the colours, so it is the one block the
    # scan exempts, by its lock-verified header.
    styles = [
        style
        for style in re.findall(r"<style>(.*?)</style>", page, re.DOTALL)
        if "verified against the lock" not in style
    ]
    assert styles, "the page must carry its own stylesheet"
    for style in styles:
        assert not re.search(r"(?<!&)#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", style), style[:200]
        assert not re.search(r"rgba?\(\s*\d", style), style[:200]
        assert not re.search(r"%23[0-9a-fA-F]{3,8}", style), style[:200]

    # The sheet grows with the viewport: no fixed width cap survives.
    assert "max-width:1760px" not in css
    # Tables carry their column labels so the phone cards caption every value.
    assert 'data-col="Spec / title"' in page and 'data-col="Req."' in page
    assert 'data-col="ID / source"' in page
    # The phone contract: one column, card tables, lifted fixed widths.
    assert "@media (max-width:620px)" in css
    assert ".scroll tbody tr{display:block" in css
    assert ".scroll tbody td::before{content:attr(data-col)" in css
    assert ".inventory,.specs,.legend{min-width:0}" in css


# spec: PIPE-PAGES-R071.2
def test_the_dashboard_stylesheet_refuses_a_planted_colour_literal():
    """The gate over the sheet itself: a planted literal is a finding.

    The same scan the render test runs, over a sheet with one planted hex —
    the shape a regression would take. This keeps the no-literal rule
    honest even when the emitted block alone would pass.
    """
    page = render(snapshot())
    styles = re.findall(r"<style>(.*?)</style>", page, re.DOTALL)
    planted = styles[-1].replace("a{color:var(--blue)}", "a{color:var(--blue)}x{color:#123456}", 1)
    assert planted != styles[-1]
    with_planted = re.search(r"(?<!&)#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", planted)
    assert with_planted and with_planted.group(0) == "#123456"
    # And the resolver really reads the lock the page was built from.
    lock = pages_tokens.load_lock()
    assert lock["package"] == theme_fixture.PACKAGE
    assert lock["version"] == theme_fixture.VERSION
