"""Refresh the one stale pre-commit cache entry of the installed hooks (PIPE-GATES-R122).

Consumers reference this repository at ``rev: main``. pre-commit clones a branch once and never
refreshes it, so a local run keeps serving gates older than ``main`` until the cache is cleared.
Before a gate runs, :func:`refresh_if_stale` compares the revision this package was installed at
with the head of ``main`` and, when they differ, drops only the cache entries that hold it.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from pipelines_hooks.core.settings import setting

#: How long a looked-up ``main`` head is trusted before the remote is asked again.
FRESHNESS_SECONDS = 600
#: The remote lookup gives up quickly: a hook never waits on the network for long.
LOOKUP_TIMEOUT_SECONDS = 10

Runner = Callable[[list[str]], str]


@dataclass(frozen=True)
class Installed:
    """Where the running package came from: the repository URL and the commit it was built at."""

    url: str
    commit: str


def installed_source() -> Installed | None:
    """The git source and commit this package was installed from, or None when it is not a git install."""
    try:
        raw = distribution("pipelines-hooks").read_text("direct_url.json")
    except PackageNotFoundError:
        return None
    if not raw:
        return None
    info = json.loads(raw)
    commit = (info.get("vcs_info") or {}).get("commit_id")
    url = info.get("url")
    return Installed(str(url), str(commit)) if url and commit else None


def cache_home() -> Path:
    """The pre-commit cache directory, resolved as pre-commit does."""
    explicit = setting("PRE_COMMIT_HOME")
    if explicit:
        return Path(explicit)
    return Path(setting("XDG_CACHE_HOME") or str(Path.home() / ".cache")) / "pre-commit"


def _git_ls_remote(command: list[str]) -> str:
    return subprocess.run(command, check=True, capture_output=True, text=True, timeout=LOOKUP_TIMEOUT_SECONDS).stdout


def main_head(url: str, home: Path, *, now: float, run: Runner = _git_ls_remote) -> str | None:
    """The head commit of ``main`` at ``url``, remembered for :data:`FRESHNESS_SECONDS` under ``home``."""
    stamp = home / ".pipelines-hooks-main-head"
    try:
        stored = json.loads(stamp.read_text())
        if stored["url"] == url and now - float(stored["at"]) < FRESHNESS_SECONDS:
            return str(stored["sha"])
    except (OSError, ValueError, KeyError):
        pass
    try:
        out = run(["git", "ls-remote", url, "refs/heads/main"])
    except (OSError, subprocess.SubprocessError):
        return None
    sha = out.split()[0] if out.split() else ""
    if not sha:
        return None
    try:
        stamp.write_text(json.dumps({"url": url, "sha": sha, "at": now}))
    except OSError:
        pass
    return sha


def _holds_hooks(repo: str, ref: str, url: str) -> bool:
    """Whether a cache row is the hook repository at ``main`` (its dependency variants carry a ``:deps`` suffix)."""
    bare = url.removesuffix(".git").rstrip("/")
    return ref == "main" and (repo == bare or repo.startswith(bare + ":"))


def drop_entries(home: Path, url: str, prefix: str) -> int:
    """Delete the cache rows that hold this package: the hook repository at ``main`` and the env running now.

    Only the database rows go. The directories stay until ``pre-commit gc``, because the running
    process imports its gate modules lazily from the env it is in.
    """
    database = home / "db.db"
    if not database.exists():
        return 0
    with sqlite3.connect(database, timeout=5) as connection:
        rows = connection.execute("SELECT repo, ref, path FROM repos").fetchall()
        doomed = [
            path
            for repo, ref, path in rows
            if _holds_hooks(repo, ref, url) or (str(path).rstrip("/") and prefix.startswith(str(path).rstrip("/")))
        ]
        for path in doomed:
            connection.execute("DELETE FROM repos WHERE path = ?", (path,))
    return len(doomed)


def refresh_if_stale(
    *,
    source: Installed | None = None,
    home: Path | None = None,
    now: float | None = None,
    run: Runner = _git_ls_remote,
    prefix: str | None = None,
) -> bool:
    """Drop the stale cache entries when the installed revision is behind ``main``; never fails a gate."""
    source = source or installed_source()
    if source is None:
        return False
    home = home or cache_home()
    head = main_head(source.url, home, now=time.time() if now is None else now, run=run)
    if head is None or head == source.commit:
        return False
    try:
        dropped = drop_entries(home, source.url, prefix or sys.prefix)
    except sqlite3.Error as exc:
        print(f"pipelines-hook: hooks are behind main but the cache could not be refreshed: {exc}", file=sys.stderr)
        return False
    if dropped:
        print(
            f"pipelines-hook: installed {source.commit[:8]} is behind main {head[:8]}; "
            f"dropped {dropped} cache entr{'y' if dropped == 1 else 'ies'}, the next hook run installs main",
            file=sys.stderr,
        )
    return bool(dropped)
