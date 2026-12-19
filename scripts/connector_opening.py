"""One short standard opening for every connector's home page (PIPE-PAGES-R095).

The opening names what the connector connects, three things to ask, the one install command and what needs
approval. It is generated from data the connector already has (its project metadata) and the one texts file
of the front site; the badge rows and the stale version line that the readme carried are dropped, and the
known machine damage in the old prose is repaired.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

BADGE = re.compile(
    r"^\s*!\[[^\]]*\]\(\s*https?://(?:img\.shields\.io|badge\.mcpx\.dev|github\.com/[^)]*/badge\.svg)[^)]*\)\s*$"
)
VERSION_LINE = re.compile(r"^\s*\*?Version:\s*[\w.\-+]+\*?\s*$", re.IGNORECASE)
# prose damaged by an earlier machine rewrite: the word and the phrase it should have been
REPAIRS = (
    (re.compile(r"\ban by default\b"), "an"),
    (re.compile(r"\bthe operator's self-hosted\b"), "your self-hosted"),
    (re.compile(r"\b(Manage|Query|Search|Browse|Control|Monitor) the operator's\b"), r"\1 your"),
    # a possessive that only the reader can own: their file, client, URL, own things
    (re.compile(r"\bthe operator's (?=`|own\b|self-hosted\b|client's\b|transport\b|instance\b)"), "your "),
)
FILLER = re.compile(r"^\s*This repository is actively maintained.*$", re.IGNORECASE)


def repair(text: str) -> str:
    for pattern, replacement in REPAIRS:
        text = pattern.sub(replacement, text)
    return text


def opening(name: str, package: str, entry: dict | None, summary: str) -> str:
    """The generated opening as Markdown."""
    sentence = (entry or {}).get("sentence") or summary
    system = (entry or {}).get("system") or (entry or {}).get("name")
    lines = [f"# {name}", ""]
    if system:
        lines += [f"*Connects {system}.*", ""]
    lines += [sentence, ""]
    questions = (entry or {}).get("questions") or []
    if questions:
        lines += ["**Ask your agent**", ""] + [f"- {q}" for q in questions] + [""]
    lines += [
        "**Use it through Arbora.** Connect your assistant once with `arbora plugin install --harness <your harness>`,",
        f'then ask in plain words, or look for its tools with `find(intent="{name} tools")`. [How to use Arbora](/use/).',
        "",
        "**Install it on its own**",
        "",
        "```",
        f"pip install {package}",
        "```",
        "",
    ]
    changes = (entry or {}).get("changes_data")
    if changes is None:
        lines += ["**What needs approval.** The tools list below shows which actions change data.", ""]
    elif changes:
        names = ", ".join(f"`{t}`" for t in changes[:4])
        lines += [f"**What needs your approval.** Anything that changes data asks first, for example {names}.", ""]
    else:
        lines += [
            "**What needs your approval.** This connector reads data. Anything that would change data asks first.",
            "",
        ]
    return "\n".join(lines)


DESIGNED_HEADINGS = (
    "## What you can ask",
    "## Use it through Arbora",
    "## Example",
    "## Tools by purpose",
    "## Settings",
    "## Development",
    "## License",
)
MAX_BADGES = 3


def is_designed(index_text: str) -> bool:
    """True when the readme already is the designed page home (it opens with the heading below the sentence)."""
    return any(line.strip() == DESIGNED_HEADINGS[0] for line in index_text.splitlines())


def designed_problems(index_text: str) -> list[str]:
    """What a designed home lacks: each heading in order, and no more than three badges."""
    lines = [line.strip() for line in index_text.splitlines()]
    problems = []
    cursor = -1
    for heading in DESIGNED_HEADINGS:
        found = next((i for i in range(cursor + 1, len(lines)) if lines[i] == heading), None)
        if found is None:
            problems.append(f"missing or out of order: {heading}")
        else:
            cursor = found
    badges = sum(1 for line in lines for _ in re.finditer(r"!\[[^\]]*\]\([^)]*\)\]?", line) if "img.shields.io" in line)
    if badges > MAX_BADGES:
        problems.append(f"{badges} badges; at most {MAX_BADGES} (version, licence, CI)")
    return problems


def rewrite(index_text: str, name: str, package: str, entry: dict | None, summary: str) -> str:
    """Replace the heading, badges and version line with the opening; keep every section after it.

    A readme that already is the designed home (one source for the readme and the page) is kept verbatim,
    after the known damage is repaired, and refused when its headings or badge row are wrong.
    """
    if is_designed(index_text):
        heading = next((ln[2:].strip() for ln in index_text.splitlines() if ln.startswith("# ")), "")
        if heading != name:
            raise SystemExit(f"CONNECTOR_NAME_MISMATCH: the home heading {heading!r} is not the given name {name!r}")
        problems = designed_problems(index_text)
        if problems:
            raise SystemExit("CONNECTOR_HOME_INVALID: " + "; ".join(problems))
        return repair(index_text).rstrip() + "\n"
    lines = index_text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
    body_from = next((i for i, line in enumerate(lines) if i > (start or -1) and line.startswith("## ")), len(lines))
    kept = [
        line for line in lines[body_from:] if not (FILLER.match(line) or BADGE.match(line) or VERSION_LINE.match(line))
    ]
    head = [line for line in lines[: start if start is not None else 0]]
    return repair("\n".join(head + opening(name, package, entry, summary).splitlines() + [""] + kept)).rstrip() + "\n"


def repair_tree(docs: Path) -> int:
    """Repair the known damage in every page of the documentation; returns the number of pages changed."""
    changed = 0
    for page in sorted(docs.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        fixed = repair(text)
        if fixed != text:
            page.write_text(fixed, encoding="utf-8")
            changed += 1
    return changed


def apply(docs: Path, *, copy_path: Path | None, pyproject: Path, repo: str) -> bool:
    """Rewrite ``docs/index.md`` in place. Returns False when there is nothing to rewrite."""
    repair_tree(docs)
    index = docs / "index.md"
    if not index.is_file():
        return False
    project = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {}) if pyproject.is_file() else {}
    package = project.get("name") or repo
    entries = {}
    if copy_path and copy_path.is_file():
        entries = {e["repo"]: e for e in json.loads(copy_path.read_text(encoding="utf-8"))}
    entry = entries.get(repo)
    name = package  # the given name, never the name of the system (PIPE-PAGES-R100)
    index.write_text(
        rewrite(index.read_text(encoding="utf-8"), name, package, entry, project.get("description", "")),
        encoding="utf-8",
    )
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", type=Path, required=True)
    parser.add_argument("--copy", type=Path, help="the front site's connector texts file")
    parser.add_argument("--pyproject", type=Path, default=Path("pyproject.toml"))
    parser.add_argument("--repo", required=True)
    args = parser.parse_args(argv)
    done = apply(args.docs, copy_path=args.copy, pyproject=args.pyproject, repo=args.repo)
    print("connector opening: " + ("written" if done else "no docs/index.md"), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
