"""The public repositories that import a repository's package, checked out for the caller chains.

``spec-status`` and the page build both decide the exports of a library with these checkouts, so both show the
same states. A repository whose importers are too many to check out is not listed: its exports stay not provable.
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


def checkouts(repository: str) -> tuple[Path, ...] | None:
    """The importers of ``repository`` as directories, or ``None`` when one of them can not be had.

    ``PIPELINES_SPEC_CONSUMERS`` names them instead. All or none: a missing importer would read as no caller.
    """
    named = setting(SETTING)
    if named:
        return tuple(Path(path) for path in named.split(os.pathsep) if path)
    found = [_clone(name) for name in IMPORTERS.get(repository, ())]
    return None if None in found else tuple(found)
