"""bump-files-retired: no bump2version, bumpversion or bump-my-version file or dependency is tracked.

`autoversioner` replaces them and finds the places that carry a version from project metadata. A changelog
entry that names the old tool is history and is not read.
"""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text, nul_split, repo_root

_FILES = (".bumpversion.cfg", ".config/bumpversion.cfg", ".bumpversion.toml", ".bump-my-version.toml", "bumpversion.cfg")
_TOOL = re.compile(r"^\s*(bump2version|bumpversion|bump-my-version)\b", re.IGNORECASE)


def _requirements(data: dict) -> list[str]:
    project = data.get("project", {})
    found = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        found.extend(group)
    for group in data.get("dependency-groups", {}).values():
        found.extend(item for item in group if isinstance(item, str))
    found.extend(data.get("build-system", {}).get("requires", []))
    return found


def findings(root: Path) -> list[str]:
    tracked = nul_split(git_text(root, ["ls-files", "-z"]))
    out = [f"bump-files-retired: {path} is tracked; autoversioner replaces it, delete the file" for path in sorted(tracked) if path in _FILES]
    if "pyproject.toml" in tracked and (root / "pyproject.toml").is_file():
        try:
            data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError:
            return out
        out.extend(
            f"bump-files-retired: pyproject.toml requires {item}; remove it, autoversioner replaces it"
            for item in _requirements(data)
            if _TOOL.match(item)
        )
        tools = data.get("tool", {})
        out.extend(f"bump-files-retired: pyproject.toml has [tool.{name}]; remove it" for name in ("bumpversion", "bump-my-version") if name in tools)
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if repo_root(root).resolve() != root:
        raise CannotRun("--root must identify the consumer repository root")
    out = findings(root)
    for line in out:
        print(line)
    return 1 if out else 0
