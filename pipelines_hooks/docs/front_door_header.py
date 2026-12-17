"""front-door-header: every repository README opens with one front-door header line.

The standard (``reference/readme-front-door.md``) is one line of pointers in the
first content block after the title: the repository's Pages site, its Canopy view
at ``#repo=<slug>`` and the organization page, each as a badge or a link. The
repository identity comes only from the local git configuration -- origin, else
the sole remote -- read exactly like the other documentation gates. An unknown
or ambiguous identity is exit 2; a caller flag never selects the exception.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.docs.gate_io import Result, finish, require
from pipelines_hooks.docs.readme_header import resolve_identity

GATE = "front-door-header"
README = "README.md"
ORG_PAGES = "https://knuckles-team.github.io/"
CANOPY = "https://knuckles-team.github.io/architecture/"
POINTER_ORDER = ("pages", "canopy", "org")


def expected_pointers(identity: str) -> dict[str, str]:
    """The three destinations a header line must carry, from the resolved identity."""
    slug = identity.rsplit("/", 1)[-1]
    return {
        "pages": f"https://knuckles-team.github.io/{slug}/",
        "canopy": f"{CANOPY}#repo={slug}",
        "org": ORG_PAGES,
    }


def resolve(root: Path) -> tuple[str, str]:
    """The identity read of the documentation gates, under this gate's name."""
    try:
        return resolve_identity(root)
    except CannotRun as exc:
        raise CannotRun(str(exc).replace("readme-header:", f"{GATE}:", 1)) from exc


def header_block(text: str) -> tuple[str, int]:
    """The first content block after the title: the block and its 1-based line."""
    lines = text.splitlines()
    title = next((index for index, line in enumerate(lines) if line.startswith("# ")), None)
    if title is None:
        raise CannotRun(f"{GATE}: {README} carries no title")
    start = title + 1
    while start < len(lines) and not lines[start].strip():
        start += 1
    end = start
    while end < len(lines) and lines[end].strip():
        end += 1
    if end == start:
        raise CannotRun(f"{GATE}: {README} has no content block after its title")
    return "\n".join(lines[start:end]), start + 1


LINK_TARGET = re.compile(r"\]\(([^)\s]+)\)|href=\"([^\"]+)\"")


def link_targets(block: str) -> set[str]:
    """Every destination the block points at: markdown link/badge targets and HTML hrefs.

    A pointer counts only as the target of a badge or a link -- never as a substring of another
    destination, so the organization URL inside the Canopy URL never stands in for the org pointer.
    """
    return {markdown or html for markdown, html in LINK_TARGET.findall(block)}


def check(root: Path) -> Result:
    identity, source = resolve(root)
    result = Result()
    try:
        raw = require(GATE, root, README)
    except CannotRun as exc:
        raise CannotRun(f"{GATE}: no-readme -- {exc}") from exc
    text = raw.decode("utf-8", errors="replace")
    block, line_no = header_block(text)
    pointers = expected_pointers(identity)
    result.lines.append(f"identity={identity} source={source} header doc={README} line={line_no}")
    targets = link_targets(block)
    missing: list[str] = []
    for name in POINTER_ORDER:
        destination = pointers[name]
        present = destination in targets
        result.lines.append(
            f"pointer doc={README} name={name} destination={destination} present={'yes' if present else 'no'}"
        )
        if not present:
            missing.append(name)
    retired = "https://knuckles-team.github.io/.github/"
    for target in sorted(t for t in targets if t.startswith(retired)):
        result.lines.append(f"retired doc={README} destination={target}")
        result.findings.append(
            f"{README}:{line_no}: retired-address -- {target} is the old organization site; use {pointers['canopy'] if 'architecture' in target else pointers['org']}"
        )
    for name in missing:
        result.findings.append(
            f"{README}:{line_no}: missing-{name} -- the header line must carry {pointers[name]} as a badge or a link"
        )
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog=GATE, description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    return finish(GATE, "front door header", check(repo_root(args.root)))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
