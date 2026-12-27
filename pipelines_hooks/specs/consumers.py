"""The public repositories that import a repository's package, checked out for the caller chains.

The page build decides the exports of a library with these checkouts. ``spec-status`` runs in hooks and in offline
validation, so it fetches them only with ``--importers``; then both show the same states. A repository whose
importers are too many to check out is not listed: its exports stay not provable.
"""

from __future__ import annotations

import atexit
import os
import shutil
import subprocess
import tempfile
from functools import cache
from pathlib import Path

from pipelines_hooks.core.gitenv import sanitized_env
from pipelines_hooks.core.settings import setting

#: repository -> the public repositories that import its package.
IMPORTERS = {
    "arbora": ("overstory",),
    "arbora-city": ("axil", "overstory"),
    "medulla": ("arbora", "overstory", "scion-sdk"),
    "meristem": ("arbora", "overstory"),
}
SOURCE = "https://github.com/Knuckles-Team/{}.git"
SETTING = "PIPELINES_SPEC_CONSUMERS"


class ImporterUnavailable(RuntimeError):
    """An importer could not be fetched, so the states that depend on it can not be computed."""


@cache
def _clone(name: str) -> Path | None:
    """A shallow clone of ``name`` kept until the process ends; ``None`` when it can not be fetched."""
    target = Path(tempfile.mkdtemp(prefix=f"spec-importer-{name}-"))
    atexit.register(shutil.rmtree, target, ignore_errors=True)
    env = {**sanitized_env(), "GIT_HTTP_LOW_SPEED_LIMIT": "1000", "GIT_HTTP_LOW_SPEED_TIME": "30"}
    command = ["git", "clone", "-q", "--depth", "1", SOURCE.format(name), str(target)]
    try:
        subprocess.run(command, env=env, check=True, capture_output=True, timeout=75)
    except (OSError, subprocess.SubprocessError):
        return None
    return target


def checkouts(repository: str, *, fetch: bool) -> tuple[Path, ...]:
    """The importers of ``repository`` as directories: the ones ``PIPELINES_SPEC_CONSUMERS`` names, else, with
    ``fetch``, a clone of each. Without any, an export without a caller inside is not provable.

    All or none: a missing importer would read as no caller, so it raises :class:`ImporterUnavailable`.
    """
    named = setting(SETTING)
    if named:
        return tuple(Path(path) for path in named.split(os.pathsep) if path)
    found: list[Path] = []
    for name in IMPORTERS.get(repository, ()) if fetch else ():
        target = _clone(name)
        if target is None:
            raise ImporterUnavailable(f"the importing repository {name} of {repository} could not be fetched")
        found.append(target)
    return tuple(found)
