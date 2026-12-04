"""The key of one check: the digest of its declared inputs (PIPE-GATES-R110.2)."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Protocol

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import blob_bytes, git_text, nul_split, sanitized_env
from pipelines_hooks.core.settings import declared_environment
from pipelines_hooks.results.model import SCHEMA, CheckDeclaration, CheckKey
from pipelines_hooks.source_provider import FileProvider, blob_digest

TOOL_TIMEOUT_SECONDS = 10.0
#: The digest recorded for a tracked path whose bytes are not on disk (a staged deletion).
ABSENT = "absent"
#: A file modified this recently may be modified again within the clock's granularity: it is never memoized.
RACY_NS = 2_000_000_000


class ToolUnavailable(CannotRun):
    """A declared tool or command failed or timed out, so no key can be trusted."""


class KeySource(Protocol):
    """The tracked files of one source and their digests."""

    def paths(self) -> Sequence[str]: ...

    def digest(self, path: str) -> str | None:
        """The blob digest of ``path``, or ``None`` when it has no bytes (a staged deletion)."""
        ...


class TrackedSource:
    """The tracked files of a working copy, read as the working tree has them (a dirty file changes the key).

    A file whose size and modification time match the last digest is not read again; the memo lives in the
    git common dir, so a whole-tree declaration costs a stat per file after the first run.
    """

    def __init__(self, root: Path, memo: Path | None = None) -> None:
        self._root = root
        self._memo_path = memo
        self._memo: dict[str, list] = {}
        self._dirty = False
        if memo is not None:
            try:
                self._memo = json.loads(memo.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._memo = {}

    def paths(self) -> Sequence[str]:
        return nul_split(git_text(self._root, ("ls-files", "-z"), preserve_index=True))

    def digest(self, path: str) -> str | None:
        target = self._root / path
        try:
            info = target.stat()
        except OSError:
            return None
        if not target.is_file():
            return None
        stamp = [info.st_size, info.st_mtime_ns]
        remembered = self._memo.get(path)
        if remembered is not None and remembered[:2] == stamp:
            return str(remembered[2])
        digest = blob_digest(target.read_bytes())
        if time.time_ns() - info.st_mtime_ns > RACY_NS:
            self._memo[path] = [*stamp, digest]
            self._dirty = True
        return digest

    def flush(self) -> None:
        """Persist the memo of digests, dropping paths no longer tracked."""
        if self._memo_path is None or not self._dirty:
            return
        live = set(self.paths())
        kept = {path: row for path, row in self._memo.items() if path in live}
        try:
            self._memo_path.parent.mkdir(parents=True, exist_ok=True)
            scratch = self._memo_path.with_name(f".{self._memo_path.name}.{os.getpid()}")
            scratch.write_text(json.dumps(kept), encoding="utf-8")
            os.replace(scratch, self._memo_path)
        except OSError:
            return


class TreeSource:
    """The blobs of one commit; CI keys a pushed commit without a working copy."""

    def __init__(self, root: Path, rev: str) -> None:
        self._root, self._rev = root, rev

    def paths(self) -> Sequence[str]:
        return nul_split(git_text(self._root, ("ls-tree", "-r", "-z", "--name-only", self._rev)))

    def digest(self, path: str) -> str | None:
        blob = blob_bytes(self._root, f"{self._rev}:{path}")
        return None if blob is None else blob_digest(blob)


class ProviderSource:
    """Adapts a :class:`FileProvider` (a served or extracted tree) to a key source."""

    def __init__(self, provider: FileProvider) -> None:
        self._provider = provider

    def paths(self) -> Sequence[str]:
        return [entry.path for entry in self._provider.list_files()]

    def digest(self, path: str) -> str | None:
        return blob_digest(self._provider.read(path))


@lru_cache(maxsize=256)
def _glob_regex(pattern: str) -> re.Pattern[str]:
    """``**`` crosses directories, ``*`` and ``?`` stay inside one; ``**/`` may match nothing."""
    out, index = [], 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif pattern[index] == "*":
            out.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    return re.compile("".join(out) + r"\Z")


def selected_paths(paths: Sequence[str], patterns: Sequence[str]) -> list[str]:
    """The sorted paths that fit at least one pattern."""
    expressions = [_glob_regex(pattern) for pattern in patterns]
    return sorted(path for path in paths if any(expression.match(path) for expression in expressions))


def _internal(command: str, root: Path) -> str | None:
    """The output of an ``internal:`` input, answered in this process instead of a child process.

    ``internal:version:<distribution>`` is an installed package's version; ``internal:spec-state`` is the
    digest of the spec gates' non-tree inputs (``ambient``).
    """
    if command.startswith("internal:version:"):
        name = command.removeprefix("internal:version:")
        try:
            return f"{name}=={version(name)}"
        except PackageNotFoundError as exc:
            raise ToolUnavailable(f"RESULT_TOOL_UNAVAILABLE: {command}: {name} is not installed") from exc
    if command == "internal:spec-state":
        from pipelines_hooks.results.ambient import state_digest

        return state_digest(root)
    return None


def _command_output(command: str, root: Path, run: Callable[..., subprocess.CompletedProcess[str]]) -> str:
    answered = _internal(command, root)
    if answered is not None:
        return answered
    try:
        completed = run(
            shlex.split(command),
            cwd=str(root),
            env=sanitized_env(),
            capture_output=True,
            text=True,
            timeout=TOOL_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise ToolUnavailable(f"RESULT_TOOL_UNAVAILABLE: {command}: {exc}") from exc
    if completed.returncode != 0:
        raise ToolUnavailable(f"RESULT_TOOL_UNAVAILABLE: {command}: exit {completed.returncode}")
    return f"{completed.stdout}\n{completed.stderr}".strip()


def _label(command: str) -> str:
    """The command as declared: this interpreter's path differs between machines and is not an input."""
    return command.replace(sys.executable, "{python}")


def _file_digests(source: KeySource, patterns: Sequence[str]) -> list[list[str]]:
    rows = []
    for path in selected_paths(source.paths(), patterns):
        digest = source.digest(path)
        rows.append([path, ABSENT if digest is None else digest])
    return rows


def compute_key(
    decl: CheckDeclaration,
    source: KeySource,
    argv: Sequence[str],
    params: Mapping[str, str],
    *,
    root: Path | None = None,
    run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> CheckKey:
    """The key of ``decl`` over ``source``; a failing tool or command raises :class:`ToolUnavailable`."""
    where = root or Path.cwd()
    document = {
        "schema": SCHEMA,
        "check": decl.id,
        "argv": list(argv),
        "params": dict(sorted(params.items())),
        "files": _file_digests(source, (*decl.files, *decl.config)),
        "tools": [[_label(command), _command_output(command, where, run)] for command in decl.tools],
        "commands": [[_label(command), _command_output(command, where, run)] for command in decl.commands],
        "env": {name: declared_environment(name) for name in sorted(decl.env)},
    }
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return CheckKey(check=decl.id, digest=blob_digest(canonical.encode("utf-8")))
