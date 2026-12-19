"""Every repository's own Pages site publishes redirects only (PIPE-PAGES-R120, PIPE-PAGES-R123).

The page of a connector or a project in the front site renders its documentation, so the repository's own Pages site
holds one small page for each address the old site served. Each page forwards to the matching section of the hub
page. The delivery pages and the explorer address forward to the repository's view in Canopy.
``scripts/connector_pages_redirects.py`` is the command. Standard library only. The standard is
``reference/project-pages.md``.
"""

from __future__ import annotations

import html
from pathlib import Path

SITE = "https://knuckles-team.github.io"


def doc_slug(relative: str) -> str:
    """The section id of a documentation page: its path without ``.md`` and without a trailing ``index``.

    ``index.md`` is ``home``, ``usage/install.md`` is ``usage-install`` and ``usage/index.md`` is ``usage``. The
    front site builds the same ids, so a link into a section survives a change of renderer.
    """
    parts = Path(relative).with_suffix("").parts
    if parts and parts[-1] == "index":
        parts = parts[:-1]
    return "-".join(parts).lower().replace("_", "-").replace(" ", "-") or "home"


def old_address(relative: str) -> str:
    """The directory address the documentation generator served for a page, relative to the site root."""
    path = Path(relative).with_suffix("")
    parts = path.parts[:-1] if path.name == "index" else path.parts
    return "/".join(parts) + "/" if parts else ""


def target(connector: str, relative: str | None, kind: str = "connectors") -> str:
    """The hub address a page forwards to."""
    base = f"/{kind}/{connector}/"
    return base if relative is None else f"{base}#doc-{doc_slug(relative)}"


def content_dir(repo: Path, docs_dir: str = "docs") -> str:
    """The folder the front site renders: ``docs``, else ``pages``, else the one named."""
    for name in dict.fromkeys(["docs", "pages", docs_dir]):
        if (repo / name).is_dir():
            return name
    return docs_dir


def pages(repo: Path, docs_dir: str = "docs", folder: str | None = None) -> list[str]:
    """The documentation pages of a folder as paths relative to it, in a stable order."""
    root = repo / (folder or content_dir(repo, docs_dir))
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*.md")) if root.is_dir() else []


def render(destination: str) -> str:
    """One redirect page: a refresh, a canonical address and a visible link for a visitor without scripts."""
    url = html.escape(SITE + destination, quote=True)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url={url}"><link rel="canonical" href="{url}">'
        '<meta name="robots" content="noindex"><title>Moved to the ecosystem site</title></head>'
        f'<body><p>This page moved to <a href="{url}">the ecosystem site</a>.</p>'
        f'<script>location.replace({url!r}+location.hash)</script></body></html>\n'
    )


def canopy(repo: str) -> str:
    """The repository's view in Canopy, where its delivery and open work are read now."""
    return f"/architecture/#repo={repo}"


def write(
    repo: Path, out: Path, connector: str, docs_dir: str = "docs", kind: str = "connectors"
) -> list[str]:
    """Write one redirect for every old address and a 404 page that forwards to the hub page; return the addresses.

    The delivery pages (``/spec-delivery/``) and the explorer copy (``/architecture/``) forward to Canopy.
    """
    written: list[str] = []
    shown = content_dir(repo, docs_dir)
    # a second documentation folder served addresses the hub does not render: those forward to the hub page itself
    for name in dict.fromkeys([shown, "docs", "pages", docs_dir]):
        for relative in pages(repo, docs_dir, name):
            address = old_address(relative)
            if (address or "/") in written:
                continue
            folder = out / address if address else out
            folder.mkdir(parents=True, exist_ok=True)
            destination = target(connector, relative if name == shown else None, kind)
            (folder / "index.html").write_text(render(destination), encoding="utf-8")
            written.append(address or "/")
    if "/" not in written:
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(render(target(connector, None, kind)), encoding="utf-8")
        written.append("/")
    for address in ("spec-delivery/", "architecture/"):
        (out / address).mkdir(parents=True, exist_ok=True)
        (out / address / "index.html").write_text(render(canopy(connector)), encoding="utf-8")
        written.append(address)
    (out / "404.html").write_text(render(target(connector, None, kind)), encoding="utf-8")
    return written
