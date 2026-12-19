#!/usr/bin/env python3
"""Check the links of a built site tree: every internal link, image and anchor must resolve.

The tree is the one-origin layout the front site and every documentation site publish into
(hub at the root, each project in its own folder). Root-relative and relative links are
resolved against the tree, ``#anchors`` against the ids of the target page, and every page
must carry exactly one shared header. External addresses are listed, and checked only with
``--external``. Standard library only. See PIPE-PAGES-R094.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:")


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.headers = 0
        self.redirect = False
        self.bars = 0
        self.hub_css: list[str] = []
        self.h1 = ""
        self._in_h1 = False
        self.blank_without_noopener: list[str] = []

    def handle_data(self, data):
        if self._in_h1:
            self.h1 += data

    def handle_endtag(self, tag):
        if tag == "h1":
            self._in_h1 = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a and a["id"]:
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag in {"img", "script", "source"} and a.get("src"):
            self.links.append(a["src"])
        if tag == "link" and a.get("href") and a.get("rel") in {"stylesheet", "icon"}:
            self.links.append(a["href"])
        if "data-sx-header" in a:
            self.headers += 1
        if "data-cx-bar" in a:
            self.bars += 1
        if tag == "link" and a.get("data-cx-assets"):
            self.hub_css.append(a["data-cx-assets"])
        if tag == "h1" and not self.h1:
            self._in_h1 = True
        if tag == "a" and a.get("target") == "_blank":
            rel = set((a.get("rel") or "").split())
            if not {"noopener", "noreferrer"} <= rel:
                self.blank_without_noopener.append(a.get("href") or "")
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "refresh":
            self.redirect = True


def parse(path: Path) -> _Page:
    page = _Page()
    page.feed(path.read_text(encoding="utf-8", errors="replace"))
    return page


def resolve(root: Path, page_url: str, href: str) -> Path | None:
    """The file an internal link points at, or None when it is not on this tree."""
    target = urljoin(page_url, urldefrag(href)[0] or page_url)
    parts = urlsplit(target)
    path = unquote(parts.path)
    candidate = root / path.lstrip("/")
    if candidate.is_dir():
        candidate = candidate / "index.html"
    if candidate.is_file():
        return candidate
    if not path.endswith("/") and (root / (path.lstrip("/") + ".html")).is_file():
        return root / (path.lstrip("/") + ".html")
    return candidate if False else None


def connector_sites(root: Path) -> dict[str, dict]:
    """The connector sites of a tree: folder -> record, for each folder that holds ``assets/connector-page.json``."""
    found = {}
    for record in sorted(root.glob("*/assets/connector-page.json")):
        found[record.parents[1].name] = json.loads(record.read_text(encoding="utf-8"))
    return found


def check_connector_page(rel: str, page: _Page, record: dict, *, home: bool) -> list[str]:
    """What a connector page must carry (PIPE-PAGES-R103)."""
    problems = []
    if page.bars != 1:
        problems.append(f"{rel}: CONNECTOR_BAR_MISSING: has {page.bars} connector bars, expected 1")
    if page.hub_css != ["baked", "live"]:
        problems.append(f"{rel}: hub stylesheet links are {page.hub_css}, expected baked then live")
    heading = " ".join(page.h1.replace("\u00b6", "").split())  # the permalink mark is not part of the name
    if home and heading != record["name"]:
        problems.append(f"{rel}: heading {heading!r} is not the given name {record['name']!r}")
    for href in page.blank_without_noopener:
        problems.append(f"{rel}: new-tab link {href} lacks rel noopener noreferrer")
    return problems


def check_tree(
    root: Path,
    *,
    origin: str,
    external: bool = False,
    shell_exempt: tuple[str, ...] = ("404.html",),
    unbuilt: frozenset[str] = frozenset(),
) -> tuple[list[str], set[str]]:
    """Return (problems, external addresses). ``origin`` is the address the tree is served at."""
    problems: list[str] = []
    outside: set[str] = set()
    pages: dict[Path, _Page] = {}
    for path in sorted(root.rglob("*.html")):
        pages[path] = parse(path)
    origin = origin.rstrip("/")
    sites = connector_sites(root)
    for path, page in pages.items():
        rel = path.relative_to(root).as_posix()
        folder = rel.split("/", 1)[0]
        if folder in sites and not page.redirect:
            problems += check_connector_page(rel, page, sites[folder], home=rel == f"{folder}/index.html")
        url = f"{origin}/{rel.removesuffix('index.html')}"
        if page.redirect:
            continue
        if page.headers != 1 and rel not in shell_exempt:
            problems.append(f"{rel}: has {page.headers} shared headers, expected 1")
        for link in page.links:
            if link.startswith(SKIP_SCHEMES) or link.startswith("#") and link == "#":
                continue
            absolute = urljoin(url, link)
            parts = urlsplit(absolute)
            if parts.scheme not in {"http", "https"}:
                continue
            if f"{parts.scheme}://{parts.netloc}" != origin:
                outside.add(absolute)
                continue
            target = resolve(root, url, link)
            if target is None:
                first = urlsplit(absolute).path.strip("/").split("/", 1)[0]
                if first in unbuilt:  # a site the preview did not build; the full site holds it
                    continue
                problems.append(f"{rel}: broken link {link}")
                continue
            fragment = urlsplit(absolute).fragment
            if fragment and "=" not in fragment and target.suffix == ".html":  # key=value is an app route
                known = pages.get(target) or parse(target)
                if fragment not in known.ids and fragment not in {"top"}:
                    problems.append(f"{rel}: missing anchor {link}")
    if external:
        for address in sorted(outside):
            try:
                request = urllib.request.Request(address, method="HEAD", headers={"User-Agent": "site-links/1.0"})
                with urllib.request.urlopen(request, timeout=15):
                    pass
            except (urllib.error.URLError, OSError, ValueError) as exc:
                problems.append(f"external {address}: {exc}")
    return problems, outside


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="the built one-origin site tree")
    parser.add_argument("--origin", default="http://localhost:8080")
    parser.add_argument("--external", action="store_true", help="also request every external address")
    parser.add_argument(
        "--unbuilt", default="", help="comma list of site slugs that are not in this tree and are not an error"
    )
    args = parser.parse_args(argv)
    problems, outside = check_tree(
        args.root, origin=args.origin, external=args.external, unbuilt=frozenset(filter(None, args.unbuilt.split(",")))
    )
    for line in problems:
        print(line, file=sys.stderr)
    print(f"site links: {len(problems)} problems; {len(outside)} external addresses")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
