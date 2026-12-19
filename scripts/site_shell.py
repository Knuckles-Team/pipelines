#!/usr/bin/env python3
"""Render the one site shell (header, footer, drawer links) every public surface shares.

The data lives in ``templates/mkdocs-theme/shell/shell.json``; the look lives in
``shell.css`` beside it. MkDocs sites call these functions through the theme hook,
the hub and the explorer call them from their own builders, so the markup exists
once. Standard library only. See PIPE-PAGES-R090.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

SHELL_DIR = Path(__file__).resolve().parents[1] / "templates" / "mkdocs-theme" / "shell"
ASSET_FILES = ("shell.css", "shell.js")
BREAKPOINT_EM = "76.1875em"

_GITHUB_SVG = (
    '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M12 .5a11.5 '
    "11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08"
    "-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.69"
    " 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17"
    "-1.18.63 1.58.23 2.75.11 3.04.74.81 1.19 1.83 1.19 3.09 0 4.42-2.69 5.39-5.25 5.68.41.36.78 1.06.78 2.14v3.17c0 "
    '.31.21.67.8.56A11.5 11.5 0 0 0 12 .5Z"/></svg>'
)
_CHEVRON_SVG = (
    '<svg class="sx-chev" viewBox="0 0 12 12" width="12" height="12" aria-hidden="true"><path d="M2.5 4.5 6 8l3.5-3.5" '
    'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
_MENU_SVG = (
    '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
)
_SEARCH_SVG = (
    '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6" fill="none" '
    'stroke="currentColor" stroke-width="2"/><path d="m15 15 5 5" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round"/></svg>'
)
_THEME_SVG = (
    '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M12 3a9 9 0 1 0 '
    '9 9 7 7 0 0 1-9-9Z"/></svg>'
)


def load_shell(path: Path | None = None) -> dict:
    """Read the shell data."""
    return json.loads((path or SHELL_DIR / "shell.json").read_text(encoding="utf-8"))


def find_project(shell: dict, slug: str) -> dict | None:
    return next((item for item in shell["projects"] if item["slug"] == slug), None)


def project_href(shell: dict, project: dict) -> str:
    """The page of a project on the hub; the repository when it has none."""
    if project.get("pages", True):
        return f"/projects/{project['slug']}/"
    return f"{shell['org_url']}/{project['slug']}"


def icon_src(assets: str, slug: str) -> str:
    return f"{assets}icons/{slug}.png"


def _e(value: str) -> str:
    return escape(value, quote=True)


def projects_menu(shell: dict, current: str | None, assets: str) -> str:
    """The one Projects menu: three short groups, icon, name, one line each."""
    out = []
    for group in shell["groups"]:
        items = [p for p in shell["projects"] if p["group"] == group["id"]]
        out.append(f'<div class="sx-group"><p class="sx-group__title">{_e(group["title"])}</p><ul>')
        for project in items:
            cur = ' aria-current="page"' if project["slug"] == current else ""
            out.append(
                f'<li><a href="{_e(project_href(shell, project))}"{cur} target="_self">'
                f'<img src="{_e(icon_src(assets, project["slug"]))}" alt="" width="28" height="28" loading="lazy">'
                f"<span><b>{_e(project['name'])}</b><small>{_e(project['purpose'])}</small></span></a></li>"
            )
        out.append("</ul></div>")
    return "".join(out)


def nav_html(shell: dict, current: str | None, assets: str, section: str | None = None) -> str:
    """The inline navigation: Projects (one menu) and the four surface links."""
    parts = []
    for item in shell["nav"]:
        if item.get("menu"):
            parts.append(
                '<details class="sx-projects"><summary>'
                f"{_e(item['label'])}{_CHEVRON_SVG}</summary>"
                f'<div class="sx-panel" data-sx-projects>{projects_menu(shell, current, assets)}</div></details>'
            )
            continue
        hidden = ' hidden data-sx-needs="video"' if item.get("needs") == "video" else ""
        cur = ' aria-current="page"' if item["id"] == section else ""
        parts.append(
            f'<a class="sx-link" href="{_e(item["href"])}" target="_self"{cur}{hidden}>{_e(item["label"])}</a>'
        )
    return "".join(parts)


def drawer_links(shell: dict, assets: str) -> str:
    """The site links shown at the top of the phone drawer (the one menu)."""
    links = [
        f'<li><a href="{_e(item["href"])}" target="_self"{" hidden data-sx-needs=video" if item.get("needs") == "video" else ""}>'
        f"{_e(item['label'])}</a></li>"
        for item in shell["nav"]
        if not item.get("menu")
    ]
    return (
        '<div class="sx-drawer"><p class="sx-group__title">Arbora ecosystem</p><ul>'
        f'<li><a href="/" target="_self">Ecosystem home</a></li>{"".join(links)}</ul>'
        f'<div class="sx-drawer__projects" data-sx-projects>{projects_menu(shell, None, assets)}</div></div>'
    )


def brand_html(shell: dict, assets: str) -> str:
    return (
        f'<a class="sx-brand" href="/" target="_self" aria-label="{_e(shell["origin_name"])}, home">'
        f'<img src="{_e(assets)}{_e(shell["mark"])}" alt="" width="28" height="28">'
        f"<span>{_e(shell['origin_name'])}</span></a>"
    )


def project_html(
    shell: dict, current: str | None, assets: str, *, name: str | None = None, href: str | None = None
) -> str:
    """The current project: its icon and name, linked to its own home page."""
    project = find_project(shell, current) if current else None
    if project is None and not name:
        return ""
    label = project["name"] if project else name
    target = project_href(shell, project) if project else (href or "#")
    slug = project["slug"] if project else "connector"
    return (
        f'<span class="sx-sep" aria-hidden="true">/</span>'
        f'<a class="sx-project" href="{_e(target)}" target="_self" data-sx-slug="{_e(slug)}">'
        f'<img src="{_e(icon_src(assets, slug))}" alt="" width="28" height="28"><span>{_e(label)}</span></a>'
    )


def connector_bar_html(record: dict) -> str:
    """The connector bar (PIPE-PAGES-R101): breadcrumb, category and version chips, and the actions in their fixed order.

    The bar holds no heading; the page's one ``h1`` is the opening and equals the given name. The repository link is
    the one link that leaves the site, so it alone opens a new tab.
    """
    category = record["category"]
    crumbs = [
        ("Ecosystem", record["home_url"]),
        ("Connectors", "/connectors/"),
        (category["title"], record["category_url"]),
    ]
    items = "".join(f'<li><a href="{_e(href)}" target="_self">{_e(label)}</a></li>' for label, href in crumbs)
    items += f'<li><span aria-current="page">{_e(record["name"])}</span></li>'
    version = f'<span class="cx-chip cx-chip--version">{_e(record["version"])}</span>' if record.get("version") else ""
    hub = _e(record["hub_url"])
    return (
        f'<div class="cx-bar" data-cx-bar data-category="{_e(category["key"])}">'
        '<div class="cx-inner">'
        f'<nav class="cx-crumbs" aria-label="Breadcrumb"><ol>{items}</ol></nav>'
        f'<span class="cx-chip cx-chip--category">{_e(category["title"])}</span>{version}'
        '<div class="cx-actions">'
        f'<a class="cx-action cx-action--primary" href="{_e(record["home_url"])}" target="_self">Back to the ecosystem</a>'
        f'<a class="cx-action" href="{hub}" target="_self">Connector page in the directory</a>'
        f'<a class="cx-action" href="{hub}#use-cases" target="_self">Use cases</a>'
        f'<a class="cx-action" href="/architecture/#repo={_e(record["id"])}" target="_self">Canopy</a>'
        f'<a class="cx-action cx-action--source" href="{_e(record["repo_url"])}" target="_blank" '
        'rel="noopener noreferrer">Source (opens in a new tab)</a>'
        "</div>"
        f'<a class="cx-search" href="/connectors/#search">Search all connectors</a>'
        "</div></div>"
    )


def theme_button() -> str:
    return f'<button class="sx-btn" type="button" data-sx-theme aria-label="Switch colour theme" title="Switch colour theme">{_THEME_SVG}</button>'


def repo_link(url: str | None) -> str:
    if not url:
        return ""
    return (
        f'<a class="sx-btn" href="{_e(url)}" aria-label="Source repository" title="Source repository">{_GITHUB_SVG}</a>'
    )


def static_search() -> str:
    return (
        '<form class="sx-search" action="/connectors/" method="get" role="search">'
        '<label class="sx-visually-hidden" for="sx-q">Search connectors</label>'
        f'<span class="sx-search__icon">{_SEARCH_SVG}</span>'
        '<input id="sx-q" name="q" type="search" placeholder="Search connectors" autocomplete="off"></form>'
    )


def header_html(
    shell: dict,
    *,
    current: str | None = None,
    section: str | None = None,
    assets: str = "/assets/shell/",
    repo: str | None = None,
    name: str | None = None,
    href: str | None = None,
    wide: bool = False,
) -> str:
    """The whole header for a static page (hub, explorer, use cases); ``wide`` fills the page width."""
    return (
        f'<header class="sx-header{" sx-has-project" if (current or name) else ""}{" sx-wide" if wide else ""}" data-sx-header>'
        '<div class="sx-inner">'
        f'<button class="sx-menu-btn" type="button" aria-label="Menu" aria-expanded="false" data-sx-menu>{_MENU_SVG}</button>'
        f"{brand_html(shell, assets)}{project_html(shell, current, assets, name=name, href=href)}"
        f'<nav class="sx-nav" aria-label="Ecosystem" data-sx-nav>{nav_html(shell, current, assets, section)}</nav>'
        f'<div class="sx-tools">{static_search()}{repo_link(repo)}{theme_button()}</div>'
        "</div>"
        f'<div class="sx-mobile" data-sx-mobile hidden>{drawer_links(shell, assets)}</div>'
        "</header>"
    )


def footer_html(shell: dict, *, repo: str | None = None, extra_links: list[tuple[str, str]] | None = None) -> str:
    """The one footer: what this is, where to go, where to help."""
    cols = []
    for column in shell["footer"]:
        links = "".join(
            f'<li><a href="{_e(link["href"])}" target="_self">{_e(link["label"])}</a></li>' for link in column["links"]
        )
        cols.append(f'<div><p class="sx-group__title">{_e(column["title"])}</p><ul>{links}</ul></div>')
    projects = "".join(
        f'<li><a href="{_e(project_href(shell, p))}" target="_self">{_e(p["name"])}</a></li>' for p in shell["projects"]
    )
    cols.insert(1, f'<div><p class="sx-group__title">Projects</p><ul class="sx-footer__projects">{projects}</ul></div>')
    source = f'<li><a href="{_e(repo)}">Source of this site</a></li>' if repo else ""
    source += "".join(f'<li><a href="{_e(href)}">{_e(label)}</a></li>' for label, href in extra_links or [])
    return (
        '<footer class="sx-footer"><div class="sx-footer__inner">'
        f'<div class="sx-footer__about"><b>{_e(shell["origin_name"])}</b><p>{_e(shell["tagline"])}</p></div>'
        f"{''.join(cols)}"
        + (f'<div><p class="sx-group__title">This site</p><ul>{source}</ul></div>' if source else "")
        + "</div></footer>"
    )


def head_assets(assets: str = "/assets/shell/") -> str:
    """The links a static page puts in its head, in the order that matters."""
    return (
        f'<link rel="stylesheet" href="{assets}tokens.css">'
        f'<link rel="stylesheet" href="{assets}shell.css">'
        f'<script src="{assets}shell.js" defer></script>'
    )


def copy_assets(dest: Path, *, tokens_css: str | None = None) -> list[Path]:
    """Copy the shell assets (css, js, icons) into ``dest`` and return the files written."""
    dest.mkdir(parents=True, exist_ok=True)
    written = []
    for name in ASSET_FILES:
        target = dest / name
        target.write_bytes((SHELL_DIR / name).read_bytes())
        written.append(target)
    (dest / "icons").mkdir(exist_ok=True)
    for icon in sorted((SHELL_DIR / "icons").glob("*")):
        target = dest / "icons" / icon.name
        target.write_bytes(icon.read_bytes())
        written.append(target)
    mark = SHELL_DIR.parent / "assets" / "graph-mark.svg"
    (dest / "graph-mark.svg").write_bytes(mark.read_bytes())
    written.append(dest / "graph-mark.svg")
    if tokens_css is not None:
        (dest / "tokens.css").write_text(tokens_css, encoding="utf-8")
        written.append(dest / "tokens.css")
    return written


def shell_tokens_css() -> str:
    """The verified design tokens, with the dark block also bound to the MkDocs slate scheme."""
    from scripts.pages_tokens import token_css  # imported late: network and lock only when asked

    css = token_css()
    return css.replace(':root[data-theme="dark"]{', ':root[data-theme="dark"],[data-md-color-scheme="slate"]{', 1)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path, help="directory that receives the shell assets")
    parser.add_argument("--no-tokens", action="store_true", help="skip the verified token download")
    parser.add_argument(
        "--tokens-only", action="store_true", help="write only tokens.css (the sync step owns the rest)"
    )
    args = parser.parse_args(argv)
    css = None if args.no_tokens else shell_tokens_css()
    if args.tokens_only:
        args.dest.mkdir(parents=True, exist_ok=True)
        (args.dest / "tokens.css").write_text(css or "", encoding="utf-8")
        print(f"site shell: tokens written to {args.dest}")
        return 0
    written = copy_assets(args.dest, tokens_css=css)
    print(f"site shell: {len(written)} files written to {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
