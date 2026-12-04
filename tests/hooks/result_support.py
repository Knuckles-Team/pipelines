"""Shared fixtures of the result reuse tests: a declared check over a fixture repository."""

from __future__ import annotations

import sys
from pathlib import Path

from tests.hooks.conftest import Repo

DECLARATION = '[checks."probe"]\nfiles = ["src/**"]\nconfig = ["probe.cfg"]\n'


def sentinel_command(sentinel: Path, *, exit_code: int = 0) -> list[str]:
    """A command that appends one byte to ``sentinel`` each time it runs, then exits."""
    code = f"import sys; open({str(sentinel)!r}, 'a').write('x'); sys.exit({exit_code})"
    return [sys.executable, "-c", code]


def runs(sentinel: Path) -> int:
    """How many times the sentinel command ran."""
    return len(sentinel.read_text()) if sentinel.exists() else 0


def declared(repo: Repo, declaration: str = DECLARATION) -> Repo:
    """The fixture repository with a committed declaration and the files it names."""
    repo.commit(
        {".config/check-inputs.toml": declaration, "src/a.txt": "a\n", "probe.cfg": "cfg\n", "other/b.txt": "b\n"},
        "declare",
    )
    return repo
