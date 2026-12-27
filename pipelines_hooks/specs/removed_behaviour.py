"""Built behaviour is not removed under ``Spec: none`` (PIPE-CONNSPEC-R001.6).

A push that deletes a product source file names a row for it. The row writes the file (or its directory) in
backticks and says where the behaviour is: ``Behaviour now: <repository> <row id>``, or ``Behaviour now: served
nowhere`` together with a ``Spec-Reopen`` of that row, or ``Behaviour now: ended on purpose: <what holds
instead>`` when a test is bound to that row. A file that the range moves needs none, and so does a file that no
other product file and no test named before the range. A built row stays in ``requirements.md``.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import blob_text, git_text, sanitized_env
from pipelines_hooks.specs.aliases import Aliases, canonical_id, canonical_ids
from pipelines_hooks.specs.caller_index import CODE, declared_in, is_test_path
from pipelines_hooks.specs.generator import LEGACY_FILE
from pipelines_hooks.specs.git_log import landing_commits
from pipelines_hooks.specs.ids import BIND_RE, ID, ROW_RE, is_product_path
from pipelines_hooks.specs.records import mentioned_tokens
from pipelines_hooks.specs.reopen import declarations

_NOW = re.compile(
    r"\bBehaviour now:\s*(?:(?P<nowhere>served nowhere)"
    r"|(?P<ended>ended on purpose)(?::\s*(?P<instead>[^|\s]))?"
    rf"|[^|]*?(?P<row>{ID}))",
    re.I,
)
_IMPORT_WORD = re.compile(r"\b(?:import|from|use|mod|require)\b")
_QUALIFIER = re.compile(r"\b(\w+)::")
_QUOTED = re.compile(r"""[/"'](\w+)(?:\.[a-z]+)?["']""")
_WORD = re.compile(r"\w+")
_MAX_BYTES = 1_000_000
#: A package file is named by its directory.
_PACKAGE_FILES = ("__init__", "index", "mod", "lib")
_SHOWN = 5


def _removed(root: Path, base: str) -> list[str]:
    """Deleted product source files that the range did not move."""
    fields = git_text(root, ("diff", "--name-status", "-z", "--find-renames", base, "HEAD")).split("\0")
    deleted: list[str] = []
    added: set[str] = set()
    index = 0
    while index + 1 < len(fields):
        status = fields[index]
        width = 3 if status[:1] in ("R", "C") else 2
        if status == "D":
            deleted.append(fields[index + 1])
        elif status == "A":
            added.add(PurePosixPath(fields[index + 1]).name)
        index += width
    product = [p for p in deleted if p.endswith(CODE) and is_product_path(p) and not is_test_path(p)]
    # A file that arrives elsewhere under its own name moved, however much of it changed on the way.
    return [p for p in product if PurePosixPath(p).name not in added]


def _blobs(root: Path, base: str) -> dict[str, str]:
    """path -> text of every file at ``base`` outside specs and notes, read in one Git process."""
    entries = git_text(root, ("ls-tree", "-r", "-l", "-z", "--full-tree", base)).split("\0")
    wanted: list[tuple[str, str]] = []
    for entry in filter(None, entries):
        meta, path = entry.split("\t", 1)
        _, kind, sha, size = meta.split()
        if kind == "blob" and int(size) <= _MAX_BYTES and not path.startswith(("specs/", "docs/")):
            if not path.endswith(".md"):
                wanted.append((path, sha))
    try:
        output = subprocess.run(
            ["git", "cat-file", "--batch"],
            cwd=root,
            env=sanitized_env(),
            input="".join(f"{sha}\n" for _, sha in wanted).encode(),
            capture_output=True,
            check=True,
            timeout=60,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise CannotRun(f"cannot read the tree before the range: {exc}") from None
    texts, offset = {}, 0
    for path, _ in wanted:
        header_end = output.index(b"\n", offset)
        length = int(output[offset:header_end].split()[-1])
        texts[path] = output[header_end + 1 : header_end + 1 + length].decode("utf-8", "replace")
        offset = header_end + length + 2
    return texts


def _import_lines(text: str) -> list[str]:
    """Each line that imports something, found by its keyword so that a long line costs one pass."""
    lines, end = [], -1
    for match in _IMPORT_WORD.finditer(text):
        if match.start() > end:
            end = text.find("\n", match.start()) % (len(text) + 1)
            lines.append(text[text.rfind("\n", 0, match.start()) + 1 : end])
    return lines


class _Before:
    """What every file of the tree before the range named, indexed once."""

    def __init__(self, texts: dict[str, str]) -> None:
        self.texts = texts
        self.imports: dict[str, set[str]] = defaultdict(set)
        self.words: dict[str, set[str]] = defaultdict(set)
        for path, text in texts.items():
            named = {word for line in _import_lines(text) for word in _WORD.findall(line)}
            named.update(_QUALIFIER.findall(text))
            named.update(_QUOTED.findall(text))
            for word in named:
                self.imports[word].add(path)
            for word in set(_WORD.findall(text)):
                self.words[word].add(path)

    def namers(self, path: str) -> list[str]:
        """Files that named ``path``: by importing it, or by a distinctive name that it declares."""
        pure = PurePosixPath(path)
        found = set(self.imports.get(pure.parent.name if pure.stem in _PACKAGE_FILES else pure.stem, ()))
        for name in declared_in(path, self.texts.get(path, "")):
            if len(name) > 4 and ("_" in name.strip("_") or name[1:] != name[1:].lower()):
                found |= self.words.get(name, set())
        return sorted(found - {path})


def _rows_of_tests(texts: dict[str, str], tests: list[str]) -> list[str]:
    found: set[str] = set()
    for path in tests:
        for match in BIND_RE.finditer(texts.get(path, "")):
            found.update(re.findall(ID, match.group(1) or match.group(2) or ""))
    return sorted(found)


def _rows(root: Path, revision: str) -> dict[str, str]:
    """Requirement ID -> row text of every ``requirements.md`` at ``revision``."""
    rows: dict[str, str] = {}
    listed = git_text(root, ("ls-tree", "-r", "--name-only", revision, "--", "specs")).splitlines()
    for path in listed:
        if path.endswith("/requirements.md"):
            for line in (blob_text(root, f"{revision}:{path}") or "").splitlines():
                match = ROW_RE.match(line)
                if match:
                    rows.setdefault(match.group(1), match.group(2))
    return rows


def _clause(body: str, path: str) -> re.Match[str] | None:
    """What the row says about the behaviour of ``path``, when it names the file or a directory above it."""
    written = re.findall(r"`([^`]+)`", body)
    if not any(token == path or (token.endswith("/") and path.startswith(token)) for token in written):
        return None
    return _NOW.search(body)


def _says_where(now: re.Match[str], reopened: bool, tested: bool) -> bool:
    """Served nowhere needs the row sent back; ended on purpose needs what holds instead and a test of it."""
    if now["nowhere"]:
        return reopened
    if now["ended"]:
        return bool(now["instead"]) and tested
    return True


def _listed(label: str, items: list[str]) -> str:
    more = f" and {len(items) - _SHOWN} more" if len(items) > _SHOWN else ""
    return f"{label} {', '.join(items[:_SHOWN])}{more}" if items else f"no {label}"


def _file_failures(
    root: Path, base: str, deleted: list[str], named: set[str], aliases: Aliases, bound: set[str]
) -> list[str]:
    reopened = {canonical_id(r, aliases) for _, ids, _ in declarations(root, f"{base}..HEAD") for r in ids}
    head = _rows(root, "HEAD")
    candidates = {rid: head[rid] for rid in named | reopened if rid in head}
    failures = []
    before: _Before | None = None
    for path in deleted:
        clauses = {rid: now for rid, body in candidates.items() if (now := _clause(body, path))}
        if any(_says_where(now, rid in reopened, rid in bound) for rid, now in clauses.items()):
            continue
        before = before or _Before(_blobs(root, base))
        namers = before.namers(path)
        if not namers:
            continue
        tests = [p for p in namers if is_test_path(p)]
        callers = [p for p in namers if not is_test_path(p)]
        untested = sorted(rid for rid, now in clauses.items() if now["ended"] and rid not in bound)
        note = f"; {', '.join(untested)} says ended on purpose and no test is bound to it" if untested else ""
        failures.append(
            f"spec-trailers: FAIL: {path} is deleted and no row of this range says where its behaviour is now; "
            f"before the range: {_listed('callers', callers)}; {_listed('tests', tests)}; "
            f"{_listed('rows', _rows_of_tests(before.texts, tests))}{note}"
        )
    return failures


def _vanished_failures(root: Path, base: str, aliases: Aliases, bound_at: Callable[[str], set[str]]) -> list[str]:
    """Rows that were built before the range and are in no ``requirements.md`` now."""
    head = set(canonical_ids(set(_rows(root, "HEAD")), aliases))
    gone = sorted(rid for rid in _rows(root, base) if canonical_id(rid, aliases) not in head)
    if not gone:
        return []
    built = bound_at(base) | set(mentioned_tokens(landing_commits(root, base)))
    built |= set(json.loads(blob_text(root, f"{base}:{LEGACY_FILE}") or "{}"))
    built = set(canonical_ids(built, aliases))
    return [
        f"spec-trailers: FAIL: {rid} was built and is gone from requirements.md; a built row stays, open or "
        "with its successor"
        for rid in gone
        if canonical_id(rid, aliases) in built
    ]


def removal_failures(
    root: Path, base: str | None, *, named: set[str], aliases: Aliases, bound_at: Callable[[str], set[str]]
) -> list[str]:
    """Why the range removes built behaviour without saying so; with no published base nothing was built yet."""
    if base is None:
        return []
    deleted = _removed(root, base)
    bound = set(canonical_ids(bound_at("HEAD"), aliases)) if deleted else set()
    failures = _file_failures(root, base, deleted, named, aliases, bound) if deleted else []
    return failures + _vanished_failures(root, base, aliases, bound_at)
