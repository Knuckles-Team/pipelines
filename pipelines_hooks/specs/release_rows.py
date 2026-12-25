"""spec-release: a version ships only when each requirement of it has a bound test.

``pipelines-hook spec-release --version X.Y.Z`` reads the version that is being
released and every live requirement row of ``specs/*/requirements.md``. A row
without a bound test (:mod:`pipelines_hooks.specs.trailers` says what that is)
names the version it is planned for with ``Release: X.Y.Z.`` in its row:

- no such clause: ``RELEASE_NOT_STATED``;
- more than one, or one that is no version: ``RELEASE_NOT_A_VERSION``;
- this version or an earlier one: ``ROW_WITHOUT_TEST``;
- a later one: the row may wait.

It runs at a release, not at a push: between two releases a row without a test
is an open requirement and no fault.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from packaging.version import InvalidVersion, Version

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.specs.aliases import load_aliases
from pipelines_hooks.specs.requirements_doc import parse_rows
from pipelines_hooks.specs.trailers import _bound_ids, _unproven

_CLAUSE = re.compile(r"(?:^|[\s|])Release:\s*(?P<text>[^|]*?)(?:\.(?=\s|\||$)|\||$)")
_ROW_ID = re.compile(r"^\|\s*`(?P<id>[^`]+)`")


def _live_lines(root: Path) -> dict[str, str]:
    """Each live requirement ID with the text of its row."""
    found: dict[str, str] = {}
    for path in sorted(root.glob("specs/*/requirements.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise CannotRun(f"could not read {path}: {exc}") from exc
        live = {row.id for row in parse_rows(text) if row.retired_reason is None}
        for line in text.splitlines():
            match = _ROW_ID.match(line)
            if match and match.group("id") in live:
                found[match.group("id")] = line
    return found


def _finding(identifier: str, line: str, version: Version) -> str | None:
    stated = [match.group("text").strip() for match in _CLAUSE.finditer(line)]
    if not stated:
        return f"RELEASE_NOT_STATED: {identifier} has no bound test and names no release"
    try:
        planned = {Version(text) for text in stated}
    except InvalidVersion:
        return f"RELEASE_NOT_A_VERSION: {identifier} states {stated[0]!r}"
    if len(planned) != 1:
        return f"RELEASE_NOT_A_VERSION: {identifier} states more than one release"
    if min(planned) <= version:
        return f"ROW_WITHOUT_TEST: {identifier} belongs to {min(planned)} and has no bound test"
    return None


def findings(root: Path, version: Version) -> tuple[list[str], int]:
    """The findings for ``version``, and how many rows wait for a later release."""
    lines = _live_lines(root)
    if not lines:
        raise CannotRun("spec-release: no live requirement row under specs/")
    bound = _bound_ids(root, load_aliases(root))
    open_rows = sorted({leaf for identifier in lines for leaf in _unproven(identifier, bound, set(lines))})
    found = [finding for leaf in open_rows if (finding := _finding(leaf, lines[leaf], version))]
    return found, len(open_rows) - len(found)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="spec-release", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--version", required=True, help="the version that is being released")
    args = parser.parse_args(argv)
    try:
        version = Version(args.version)
    except InvalidVersion as exc:
        raise CannotRun(f"spec-release: {args.version!r} is no version") from exc
    # A candidate (3.3.6rc1) is held to the release it leads to.
    found, waiting = findings(repo_root(args.root), Version(version.base_version))
    for line in found:
        print(f"spec-release: FAIL: {line}")
    if found:
        print(f"spec-release: {len(found)} row(s) stop {args.version}; {waiting} wait for a later release")
        return 1
    print(f"spec-release: OK: {args.version}; {waiting} row(s) wait for a later release")
    return 0
