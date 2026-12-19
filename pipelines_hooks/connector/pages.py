"""connector pages standard: the checks CP001 to CP009 and the category lookup (PIPE-PAGES-R102).

``scripts/connector_pages_check.py`` is the command; this module is the logic, so the connector-standard member
(``pages``) and the Pages build run the same code. Standard library only. The standard is
``reference/project-pages.md``.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

SITE = "https://knuckles-team.github.io"
MANIFEST_KEYS = (
    "site_name",
    "site_url",
    "repo_name",
    "repo_url",
    "edit_uri",
    "copyright",
    "docs_dir",
    "nav",
    "markdown_extensions",
)
KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):(.*)$")


KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):(.*)$")


def split_blocks(text: str) -> list[tuple[str, str]]:
    """The top-level blocks in order: (key, text of the block including its comments above are dropped)."""
    blocks: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        match = KEY.match(line)
        if match:
            blocks.append((match.group(1), [line]))
        elif blocks and (not line.strip() or line[:1] in {" ", "\t", "-"}):
            blocks[-1][1].append(line)
    return [(key, "\n".join(lines).rstrip() + "\n") for key, lines in blocks]


class RecordError(ValueError):
    """A refusal named by its stable code (the text before the first colon)."""


def _walk(node: dict):
    yield node
    for child in node.get("children", []):
        yield from _walk(child)


def categories(model: dict) -> list[dict]:
    """The categories of the connector fleet in model order: key, title and the connector ids each places."""
    fleet = next((n for n in _walk(model) if n.get("id") == "connectors"), None)
    if fleet is None:
        raise RecordError("CONNECTOR_UNPLACED: the explorer model has no connector fleet")
    out = []
    for order, domain in enumerate(fleet.get("children", []), start=1):
        key = str(domain["id"]).removeprefix("conn.")
        repos = [c["repo"] for c in domain.get("children", []) if c.get("repo")]
        out.append({"key": key, "title": domain["label"], "order": order, "repos": repos})
    return out


def category_of(model: dict, repo: str) -> dict:
    for category in categories(model):
        if repo in category["repos"]:
            return {"key": category["key"], "title": category["title"], "order": category["order"]}
    raise RecordError(f"CONNECTOR_UNPLACED: {repo} is in no category of the explorer model")


FENCE = re.compile(r"^(```|~~~).*?^\1\s*$", re.MULTILINE | re.DOTALL)
FORBIDDEN_ELEMENT = re.compile(r"<\s*(header|style|link|script)\b", re.IGNORECASE)
INLINE_STYLE = re.compile(r"style\s*=\s*[\"'][^\"']*(color|background)", re.IGNORECASE)
HEX_COLOUR = re.compile(r"(color|background|fill|stroke|border)[^;\"'\n]*#[0-9a-fA-F]{3,8}\b", re.IGNORECASE)
ASSET_ADDRESS = re.compile(
    r"(?:!\[[^\]]*\]\(\s*|\b(?:src|srcset|data-src)\s*=\s*[\"'])(https?://[^\s)\"']+)", re.IGNORECASE
)
OWN_ORIGINS = (
    f"{SITE}/",
    "https://img.shields.io/",
    "https://raw.githubusercontent.com/Knuckles-Team/",
    "https://github.com/Knuckles-Team/",
)
PLAIN_VALUE = re.compile(r"""^[A-Za-z_]+:\s*["']?([^"'\n]*)["']?\s*$""")


def _value(block: str) -> str:
    match = PLAIN_VALUE.match(block.splitlines()[0])
    return match.group(1).strip() if match else ""


def _config(repo: Path) -> tuple[list[tuple[str, str]], str]:
    path = repo / "mkdocs.yml"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    return split_blocks(text), text


def _docs_dir(blocks: list[tuple[str, str]]) -> str:
    for key, block in blocks:
        if key == "docs_dir":
            return _value(block) or "docs"
    return "docs"


def cp001(blocks: list[tuple[str, str]]) -> list[str]:
    out = []
    for key, block in blocks:
        if key in MANIFEST_KEYS or key == "INHERIT":
            continue
        if key == "plugins" and [ln.strip() for ln in block.splitlines()[1:] if ln.strip()] == ["- search"]:
            continue
        if key == "extra":
            children = {
                ln.strip().split(":")[0]
                for ln in block.splitlines()[1:]
                if ln.startswith("  ") and not ln.startswith("   ")
            }
            if children <= {"ecosystem"}:
                continue
        out.append(f"CP001 mkdocs.yml: presentation key {key}")
    return out


def cp002_003(blocks: list[tuple[str, str]], slug: str, package: str) -> list[str]:
    values = {key: _value(block) for key, block in blocks}
    out = []
    if values.get("site_name") != package:
        out.append(f"CP002 mkdocs.yml: site_name {values.get('site_name')!r} differs from the package name {package!r}")
    if values.get("site_url") != f"{SITE}/{slug}/":
        out.append(f"CP003 mkdocs.yml: site_url {values.get('site_url')!r} is not {SITE}/{slug}/")
    return out


def _pages(docs: Path) -> list[Path]:
    return sorted(docs.rglob("*.md")) if docs.is_dir() else []


def cp004(repo: Path, docs_dir: str) -> list[str]:
    return [] if (repo / docs_dir / "index.md").is_file() else [f"CP004 {docs_dir}/index.md: missing"]


def cp005(repo: Path, docs_dir: str) -> list[str]:
    out = []
    for page in _pages(repo / docs_dir):
        rel = page.relative_to(repo).as_posix()
        text = FENCE.sub("", page.read_text(encoding="utf-8", errors="replace"))
        for pattern, what in (
            (FORBIDDEN_ELEMENT, "a header, style, link or script element"),
            (INLINE_STYLE, "an inline colour"),
            (HEX_COLOUR, "a hex colour"),
        ):
            if pattern.search(text):
                out.append(f"CP005 {rel}: {what}")
        for address in ASSET_ADDRESS.findall(text):
            if not address.startswith(OWN_ORIGINS):
                out.append(f"CP005 {rel}: an asset from another origin: {address}")
    return out


def cp006(repo: Path, docs_dir: str, shared_css: Path | None, hub: bool = False) -> list[str]:
    out = []
    if hub:
        docs = repo / docs_dir
        return [
            f"CP006 {sheet.relative_to(repo).as_posix()}: the hub renders the pages and loads no connector stylesheet"
            for sheet in (sorted(docs.rglob("*.css")) if docs.is_dir() else [])
        ]
    shared = shared_css.read_bytes() if shared_css and shared_css.is_file() else None
    docs = repo / docs_dir
    for sheet in sorted(docs.rglob("*.css")) if docs.is_dir() else []:
        rel = sheet.relative_to(repo).as_posix()
        synced = sheet.relative_to(docs).as_posix() == "stylesheets/extra.css"
        if not synced:
            out.append(f"CP006 {rel}: a stylesheet other than the synced shared copy")
        elif shared is not None and sheet.read_bytes() != shared:
            out.append(f"CP006 {rel}: differs from the shared copy; run the theme sync")
    return out


def cp007(repo: Path, hub: bool = False) -> list[str]:
    path = repo / ".github" / "workflows" / "connector.yml"
    if not path.is_file():
        return ["CP007 .github/workflows/connector.yml: missing"]
    text = path.read_text(encoding="utf-8")
    out = []
    if re.search(r"pages-enabled:\s*false", text):
        out.append("CP007 .github/workflows/connector.yml: pages-enabled is false")
    match = re.search(r"pages-content-source:\s*[\"']?([\w./-]+)", text)
    if match and match.group(1) != "docs":
        out.append(f"CP007 .github/workflows/connector.yml: pages-content-source is {match.group(1)}, not docs")
    if hub and not re.search(r"pages-hub:\s*true", text):
        out.append("CP007 .github/workflows/connector.yml: pages-hub is not true for a connector that declares pages = hub")
    return out


def cp008(repo: Path, slug: str) -> list[str]:
    path = repo / "README.md"
    if not path.is_file():
        return ["CP008 README.md: missing"]
    head = "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[:15])
    wanted = (f"{SITE}/{slug}/", f"{SITE}/architecture/#repo={slug}", f"{SITE}/)")
    positions = [head.find(w) for w in wanted]
    if min(positions) < 0 or positions != sorted(positions):
        return ["CP008 README.md: the front-door header line (Pages, Canopy, Org, in that order) is missing"]
    return []


def cp009(slug: str, model: Path | None) -> list[str]:
    if model is None:
        return []
    try:
        category_of(json.loads(model.read_text(encoding="utf-8")), slug)
    except RecordError as exc:
        return [f"CP009 explorer model: {exc}"]
    return []


def check_project(repo: Path) -> list[str]:
    """Every problem of a project (any repository that is not a connector) under the project pages standard.

    The project's Pages site is redirects only (PIPE-PAGES-R123), so its Pages workflow must call the shared
    workflow at ``main`` and it must carry no stylesheet in its documentation folder (CP010, CP011).
    """
    problems: list[str] = []
    path = repo / ".github" / "workflows" / "pages.yml"
    if not path.is_file():
        problems.append("CP010 .github/workflows/pages.yml: missing")
    else:
        refs = re.findall(r"pages_pipeline\.yml@(\S+)", path.read_text(encoding="utf-8"))
        if not refs:
            problems.append("CP010 .github/workflows/pages.yml: does not call the shared pages_pipeline.yml")
        problems.extend(
            f"CP010 .github/workflows/pages.yml: calls pages_pipeline.yml@{ref}, not @main" for ref in refs if ref != "main"
        )
    for name in ("docs", "pages"):
        folder = repo / name
        problems.extend(
            f"CP011 {sheet.relative_to(repo).as_posix()}: the hub renders the pages and loads no project stylesheet"
            for sheet in (sorted(folder.rglob("*.css")) if folder.is_dir() else [])
        )
    return problems


def check(
    repo: Path,
    *,
    slug: str | None = None,
    model: Path | None = None,
    shared_css: Path | None = None,
    hub: bool = False,
) -> list[str]:
    """Every problem of the connector at ``repo``. CP006 compares the shared stylesheet and CP009 reads the
    explorer model only when they are given (the hook has neither; the script and the Pages build do)."""
    slug = slug or repo.resolve().name
    blocks, _ = _config(repo)
    pyproject = repo / "pyproject.toml"
    package = (
        tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {}).get("name")
        if pyproject.is_file()
        else None
    )
    docs_dir = _docs_dir(blocks)
    problems: list[str] = []
    if not blocks and not hub:
        problems.append("CP001 mkdocs.yml: missing or empty")
    problems += cp001(blocks)
    if not hub:
        problems += cp002_003(blocks, slug, package or slug)
    problems += cp004(repo, docs_dir)
    problems += cp005(repo, docs_dir)
    problems += cp006(repo, docs_dir, shared_css, hub)
    problems += cp007(repo, hub)
    problems += cp008(repo, slug)
    problems += cp009(slug, model)
    return problems


def main(argv: list[str], hub: bool = False) -> int:
    """connector-standard member ``pages``: the checks that need no data beyond the repository itself."""
    del argv
    problems = check(Path.cwd(), hub=hub)
    for line in problems:
        print(line)
    return 1 if problems else 0
