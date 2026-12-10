"""One-time migration: write the ``Part:`` line of every claimed family into its spec.

PIPE-PAGES-R063.5 moves the Canopy family claims out of pipelines: this script reads the ``fam``
claims of ``scripts/architecture_explorer/model.json``, writes ``Part: <node id> — <node label>``
beside ``Component:`` in each ``specs/<family>/spec.md`` of each scanned repository that claims
the family (a ``*`` claim owns every family of its repository), and with ``--pr`` opens one pull
request per repository. It reuses :mod:`pipelines_hooks.specs.family_scope` claims through the
model walk and never touches a repository that already declares its parts.

When every scanned repository carries ``Part:`` lines on its main branch, one pipelines commit
removes ``fam`` and the child nodes from ``model.json`` (hard cutover, no dual read).

Usage:
  python -m scripts.architecture_explorer.emit_part_lines --workspace /path/to/workspace
  python -m scripts.architecture_explorer.emit_part_lines --workspace ... --pr
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "scripts.architecture_explorer"

from pipelines_hooks.specs.part_line import part_declarations

HERE = Path(__file__).resolve().parent
MODEL = HERE / "model.json"
REGISTRY = HERE / "registry.json"
BRANCH = "part-lines"


def _walk(node: dict, repo: str | None = None):
    """Yield ``(node, repository)`` for every non-external node; a node's repository is its own or its ancestor's."""
    repository = node.get("repo") or repo
    if not node.get("external"):
        yield node, repository
    for child in node.get("children", []):
        yield from _walk(child, repository)


def claimed_parts(model: dict) -> dict[tuple[str, str], tuple[str, str]]:
    """``(repository, family) -> (part id, label)`` for every ``fam`` claim of the model.

    The wildcard ``*`` is kept under its own key: :func:`part_for` resolves a family through it.
    """
    out: dict[tuple[str, str], tuple[str, str]] = {}
    for node, repository in _walk(model):
        if not repository:
            continue
        for fam in node.get("fam", []):
            out[(repository, fam)] = (node["id"], node.get("label", ""))
    return out


def part_for(claims: dict[tuple[str, str], tuple[str, str]], repo: str, family: str) -> tuple[str, str] | None:
    """The part of one family: its own claim, else the wildcard claim of its repository."""
    return claims.get((repo, family)) or claims.get((repo, "*"))


def part_line(part: str, label: str) -> str:
    """The declaration line of one part: ``Part: <id>``, optionally `` — <label>``."""
    return f"Part: {part}" + (f" — {label}" if label else "")


def insert_part_line(text: str, part: str, label: str) -> str | None:
    """The spec.md text with the ``Part:`` line inserted beside ``Component:``.

    None when the spec already declares a part (the migration never rewrites one) or has no title.
    The line goes beside ``Component:``, else under the title.
    """
    if part_declarations(text):
        return None
    lines = text.splitlines()
    fenced, at = False, None
    for index, line in enumerate(lines):
        if line.strip().startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("Component:"):
            at = index
            break
    if at is None:
        for index, line in enumerate(lines):
            if not fenced and line.strip().lower() == "## delivery mapping":
                at = index
                break
    if at is None:
        # No declaration block: the line goes under the title, as its own paragraph.
        title = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
        if title is None:
            return None
        lines[title + 1 : title + 1] = ["", part_line(part, label)]
        return "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    lines.insert(at + 1, part_line(part, label))
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def under_top(part: str, top: str | None) -> str:
    """``part`` with its first segment replaced by the repository's registry top-level part ``top``."""
    if not top:
        return part
    return ".".join([top, *part.split(".")[1:]])


def emit_repository(
    repo_dir: Path, claims: dict[tuple[str, str], tuple[str, str]], repo: str, top: str | None = None
) -> list[str]:
    """Write the ``Part:`` line into every claimed family's spec.md of one repository; return the families written."""
    specs = repo_dir / "specs"
    if not specs.is_dir():
        return []
    written = []
    for family_dir in sorted(p for p in specs.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
        claim = part_for(claims, repo, family_dir.name)
        spec = family_dir / "spec.md"
        if claim is None or not spec.is_file():
            continue
        text = spec.read_text(encoding="utf-8")
        updated = insert_part_line(text, under_top(claim[0], top), claim[1])
        if updated is not None and updated != text:
            spec.write_text(updated, encoding="utf-8")
            written.append(family_dir.name)
    return written


def _run(argv: list[str], cwd: Path) -> None:
    proc = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, check=False)
    if proc.returncode:
        raise SystemExit(f"{argv[0]} failed in {cwd}: {proc.stderr.strip()[-400:]}")


def open_pull_request(repo_dir: Path, spec_ids: list[str]) -> None:
    """Branch, commit the declaration lines, push and open one draft pull request per repository."""
    title = "spec: declare the Canopy part of every spec"
    _run(["git", "checkout", "-b", BRANCH], repo_dir)
    _run(["git", "add", "--", "specs"], repo_dir)
    message = "spec: declare the Canopy part of every spec\n\nPart: lines moved from the pipelines architecture model (PIPE-PAGES-R063.5)."
    _run(["git", "commit", "-m", message], repo_dir)
    _run(["git", "push", "-u", "origin", BRANCH], repo_dir)
    body = "Moves the Canopy family claims into the repository: each spec declares its Part: line."
    if spec_ids:
        body += f"\n\nSpecs touched: {', '.join(spec_ids)}."
    _run(["gh", "pr", "create", "--draft", "--title", title, "--body", body], repo_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="emit_part_lines", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--workspace", type=Path, required=True, help="the workspace root the registry's local paths resolve under"
    )
    parser.add_argument("--model", type=Path, default=MODEL, help="the architecture model that holds the fam claims")
    parser.add_argument("--registry", type=Path, default=REGISTRY, help="the repository registry")
    parser.add_argument("--pr", action="store_true", help="open one draft pull request per changed repository")
    args = parser.parse_args(argv)
    model = json.loads(args.model.read_text(encoding="utf-8"))
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    claims = claimed_parts(model)
    changed = 0
    for entry in registry["repositories"]:
        repo_dir = args.workspace / entry["local"]
        if not repo_dir.is_dir():
            print(f"skip {entry['name']}: {repo_dir} is absent", file=sys.stderr)
            continue
        written = emit_repository(
            repo_dir, claims, entry["name"], (registry.get("pages_node") or {}).get(entry["name"])
        )
        if not written:
            continue
        changed += 1
        print(f"{entry['name']}: {len(written)} spec(s) declared: {', '.join(written)}")
        if args.pr:
            open_pull_request(repo_dir, written)
    print(f"emit_part_lines: {changed} repository(ies) changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
