"""version-agreement: every place that carries the version of the repository agrees with its one source.

The check is `autoversioner check` run as a library call. A repository with no version source passes: it has
nothing to agree on. Drift, an ambiguous source or a malformed manifest fails with the named places.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root


def findings(root: Path) -> list[str]:
    try:
        from autoversioner import AutoversionerError, check
    except ImportError as error:  # pragma: no cover - the dependency is declared in pyproject.toml
        raise CannotRun("autoversioner is not installed; it is a dependency of pipelines-hooks") from error
    try:
        report = check(root)
    except AutoversionerError as error:
        if error.code == "no-source":
            return []
        return [f"version-agreement: {error.code}: {error}"]
    return [f"version-agreement: {problem}" for problem in report.problems]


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
