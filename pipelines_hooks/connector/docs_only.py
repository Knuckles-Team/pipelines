"""Whether a change holds nothing but documentation, so it cannot alter the tools a connector serves.

The list of documentation is closed: ``README.md`` and ``CHANGELOG.md`` of the repository, and the
Markdown files and images below ``docs/``. Every other file is code, a Markdown file inside the
package too, because a tool may read it as a prompt or a skill.

The answer is ``False``, so the full check runs, whenever it is not certain: no change is found,
the base is unknown or no ancestor of ``HEAD``, the run is no commit, push or pull request, a
changed path is a symlink or is reached through one, or the build configuration names ``docs``.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from pipelines_hooks.core.baseref import ZERO_SHA, commit
from pipelines_hooks.core.comparison import comparison
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text, nul_split, run_git
from pipelines_hooks.core.settings import setting

__all__ = ["documentation_only"]

_DOCUMENTATION = re.compile(r"README\.md|CHANGELOG\.md|docs/(?:[^/]+/)*[^/]+\.(?:md|png|jpe?g|gif|svg|webp)")
#: The build tables that can put a file outside the package into the wheel.
_BUILD_TABLES = ("setuptools", "hatch", "poetry", "pdm", "flit")


def _changed(root: Path) -> list[str]:
    """Every added, changed or deleted path; empty when the change is not known for certain."""
    event = setting("GITHUB_EVENT_NAME")
    if event not in {"", "pull_request"}:
        return []
    pushed = setting("PRE_COMMIT_FROM_REF")
    if not event and not pushed:
        staged = ("diff", "--cached", "--no-renames", "--name-only", "-z", "--")
        return nul_split(git_text(root, staged, preserve_index=True))
    base = comparison(root)[1] if event else commit(root, pushed) if pushed != ZERO_SHA else None
    if base is None or run_git(root, ("merge-base", "--is-ancestor", base, "HEAD")).returncode != 0:
        return []
    return nul_split(git_text(root, ("diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--")))


def _reached_through_a_link(root: Path, changed: list[str]) -> bool:
    """Whether a tracked symlink is one of the changed paths or leads to one of them."""
    top = root.resolve()
    targets = {(top / path).resolve() for path in changed}
    for entry in nul_split(git_text(root, ("ls-files", "-s", "-z"))):
        mode, _, path = entry.partition("\t")
        if not mode.startswith("120000"):
            continue
        led = (top / path).resolve()
        if path in changed or any(led == target or led in target.parents for target in targets):
            return True
    return False


def _ships_docs(root: Path) -> bool:
    """Whether the build configuration names ``docs``, so a file there may be part of the wheel."""
    tool = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8")).get("tool", {})
    return any("docs" in json.dumps(tool.get(table, {}), default=str) for table in _BUILD_TABLES)


def documentation_only(root: Path) -> bool:
    """``True`` only when the change is known and every changed path is on the closed list."""
    try:
        changed = _changed(root)
        return (
            bool(changed)
            and all(_DOCUMENTATION.fullmatch(path) for path in changed)
            and not _reached_through_a_link(root, changed)
            and not _ships_docs(root)
        )
    except (CannotRun, OSError, UnicodeError, tomllib.TOMLDecodeError):
        return False
