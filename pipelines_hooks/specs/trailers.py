"""spec-trailers: PR-only checks on ``Spec:`` commit trailers (lifecycle doc S6.3-5).

Given ``--base-ref`` (default the remote revision pre-commit is pushing over,
else ``origin/main``; see :func:`pipelines_hooks.core.baseref.upstream_base`)
and ``HEAD``, this walks the commits in ``base..HEAD`` and fails
when:

3. a commit touches a product path (anything outside ``specs/``, ``docs/``,
   ``.github/`` and ``*.md``) and no commit in the range carries a ``Spec:``
   trailer at all (``Spec: none (<reason>)`` counts as carrying one). A
   configured dependency bot's commit that changes only manifests and locks is
   treated as ``Spec: none (deps)`` (:mod:`pipelines_hooks.specs.dependency_bots`);
4. a trailer names a requirement ID that is not a table row in any
   ``specs/*/requirements.md`` (a ``PREFIX-R001..R005``-shaped token expands
   to the individual IDs in that inclusive range first);
5. a trailered, known ID has no bound test anywhere in the tree: a Python
   ``mark.spec("ID")`` call, or a ``// spec: ID`` / ``# spec: ID`` line. A
   rollup parent with live child rows is proven by its children: it passes when
   every leaf under it is bound, and the failure names the unbound leaves.

Commits already reachable from the current ``origin/main`` are excluded even
when the pushed-over base is older; new branch commits are still checked
against the current requirement and test-binding tree. A merge commit is
excluded only when it is a pure upstream integration: it has exactly two
parents, its incoming second parent is reachable from trusted ``origin/main``
or the pushed-over base, and its tree is exactly Git's clean ``merge-tree``
result. Merge commits with conflict-resolution edits remain in the check.

Commits reachable from a declared imported parent are excluded too
(:mod:`pipelines_hooks.specs.imported_history`); the merge itself is checked.

A repository's ``.config/spec-aliases.toml`` (see :mod:`pipelines_hooks.specs.aliases`)
maps retired ID prefixes to canonical ones: a trailer or binding with a retired
prefix counts for the canonical ID, and a trailer in the range that still uses a
retired prefix only prints a WARN line.

Explicit evidence withdrawals additionally validate the complete PR diff against
its merge base. See ``reference/spec-standard.md`` for the restricted contract.

History and bindings use bounded history/grep scans. Candidate merge commits
add one bounded ``merge-tree`` check. Withdrawals additionally inspect the
affected source blobs.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

from pipelines_hooks.core.baseref import commit, upstream_base
from pipelines_hooks.core.bounded_json import read_bounded_json
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text, repo_root, run_git
from pipelines_hooks.core.settings import setting
from pipelines_hooks.specs.aliases import (
    Aliases,
    canonical_id,
    canonical_ids,
    load_aliases,
    canonical_trailer_ids,
)
from pipelines_hooks.specs.bindings import test_bindings
from pipelines_hooks.specs.dependency_bots import Bot, is_dependency_only_bot_commit, load_bots
from pipelines_hooks.specs.git_log import reverted_shas
from pipelines_hooks.specs.removed_behaviour import removal_failures
from pipelines_hooks.specs.reopen import reopen_failures
from pipelines_hooks.specs.requirements_doc import parse_rows
from pipelines_hooks.specs.imported_history import Boundary, load_boundaries
from pipelines_hooks.specs.trailer_ids import TRAILER_JOIN
from pipelines_hooks.specs.withdrawal import withdrawals

#: Framing bytes for the single combined ``git log`` call: start-of-record,
#: then sha/trailer separator. Both are illegal in a sha or a trailer value.
_RECORD = "\x01"
_FIELD = "\x02"
_LOG_FORMAT = f"{_RECORD}%H{_FIELD}%P{_FIELD}%T{_FIELD}%an{_FIELD}%ae{_FIELD}%(trailers:key=Spec,valueonly,separator={TRAILER_JOIN})"

_EXEMPT_PREFIXES = ("specs/", "docs/", ".github/")
_PULL_MERGE_REF = re.compile(r"^refs/pull/(?P<number>[1-9][0-9]*)/merge$")
MAX_EVENT_BYTES = 2 * 1024 * 1024

_ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-R?\d{2,3}(?:\.\d+)*"
_ID_IN_BACKTICKS = re.compile(rf"`({_ID})`")
_ID_ANYWHERE = re.compile(_ID)

#: One extended-regex alternation covers every binding shape in one grep.
_BOUND_TEST_PATTERN = r"mark\.spec\(|//[[:space:]]*spec:|#[[:space:]]*spec:"


@dataclass(frozen=True)
class _Commit:
    """One commit's identity, parents/tree, raw trailer text, and changed paths."""

    sha: str
    parents: tuple[str, ...]
    tree: str
    trailer_raw: str
    paths: tuple[str, ...]
    author: Bot = ("", "")


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="spec-trailers", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base-ref", default=None, help="default: see module docstring")
    return parser.parse_args(argv)


def _parse_log(raw: str) -> list[_Commit]:
    commits = []
    for chunk in raw.split(_RECORD):
        if not chunk:
            continue
        header, _, remainder = chunk.partition("\n")
        fields = header.split(_FIELD)
        if len(fields) != 6:
            raise CannotRun("spec-trailers: malformed git log record")
        sha, parent_raw, tree, author_name, author_email, trailer_raw = fields
        paths = tuple(line for line in remainder.splitlines() if line)
        commits.append(
            _Commit(
                sha=sha,
                parents=tuple(parent_raw.split()),
                tree=tree,
                trailer_raw=trailer_raw,
                paths=paths,
                author=(author_name, author_email),
            )
        )
    return commits


def _is_ancestor(root: Path, ancestor: str, descendant: str) -> bool:
    result = run_git(root, ("merge-base", "--is-ancestor", ancestor, descendant))
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    detail = (result.stderr or "").strip()[:400]
    raise CannotRun(f"git merge-base --is-ancestor failed: {detail}")


def _is_pure_upstream_merge(root: Path, record: _Commit, base: str | None) -> bool:
    """Whether an untrailered merge only integrates a trusted upstream tree."""
    if len(record.parents) != 2:
        return False

    protected = []
    current_main = commit(root, "origin/main")
    if current_main is not None:
        protected.append(current_main)
    if base is not None and base not in protected:
        protected.append(base)
    if not protected or not any(_is_ancestor(root, record.parents[1], ref) for ref in protected):
        return False

    merged = run_git(root, ("merge-tree", "--write-tree", record.parents[0], record.parents[1]))
    if merged.returncode != 0:
        # A conflict or an unavailable merge input is never an exemption.
        return False
    merge_tree = (merged.stdout or "").splitlines()
    return bool(merge_tree) and merge_tree[0].strip() == record.tree


def _github_synthetic_merge(root: Path, base: str | None) -> str | None:
    """Return a verified GitHub PR merge ref SHA, never an arbitrary merge SHA.

    GitHub checks out ``refs/pull/<number>/merge`` for pull-request workflows.
    That generated commit has no author-supplied trailer, so it is excluded only
    when the event payload and its two Git parents identify the same base/head
    pair. Missing or malformed metadata leaves the merge in the range.
    """
    if setting("GITHUB_EVENT_NAME") != "pull_request" or base is None:
        return None
    ref_match = _PULL_MERGE_REF.fullmatch(setting("GITHUB_REF"))
    event_path = setting("GITHUB_EVENT_PATH")
    if ref_match is None or not event_path:
        return None
    try:
        payload = read_bounded_json(Path(event_path), MAX_EVENT_BYTES, what="GitHub event payload", error=ValueError)
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    pull_request = payload.get("pull_request")
    if not isinstance(pull_request, dict):
        return None
    number = payload.get("number")
    if isinstance(number, bool) or not isinstance(number, int) or str(number) != ref_match.group("number"):
        return None

    def event_sha(container: object, key: str) -> str | None:
        if not isinstance(container, dict):
            return None
        value = container.get(key)
        if not isinstance(value, str):
            return None
        return commit(root, value)

    event_base = event_sha(pull_request.get("base"), "sha")
    event_head = event_sha(pull_request.get("head"), "sha")
    event_merge = event_sha(pull_request, "merge_commit_sha")
    if event_base is None or event_head is None or event_merge is None or event_base != base:
        return None
    head = git_text(root, ("rev-parse", "HEAD")).strip()
    if head != event_merge:
        return None
    parents = git_text(root, ("rev-list", "--parents", "-n", "1", "HEAD")).split()
    if len(parents) != 3 or set(parents[1:]) != {event_base, event_head}:
        return None
    return head


def _load_commits(root: Path, base: str | None, boundaries: tuple[Boundary, ...] = ()) -> list[_Commit]:
    rev_range = f"{base}..HEAD" if base else "HEAD"
    arguments = [
        "log",
        "--no-renames",
        "--diff-merges=first-parent",
        f"--format={_LOG_FORMAT}",
        "--name-only",
        rev_range,
    ]
    # PRE_COMMIT_FROM_REF can be older than a freshly advanced origin/main. A
    # topic branch may merge that current main and inherit commits with Spec
    # trailers that are no longer part of the branch's unpublished changes.
    # Exclude the current main reachability independently of the pushed-over
    # base, while retaining every commit unique to the branch.
    current_main = commit(root, "origin/main")
    # ``--not`` toggles, so one flag negates every ref that follows it.
    negated = [*([current_main] if current_main is not None else []), *(boundary.parent for boundary in boundaries)]
    if negated:
        arguments.extend(("--not", *negated))
    raw = git_text(root, tuple(arguments))
    commits = _parse_log(raw)
    synthetic_merge = _github_synthetic_merge(root, base)
    if synthetic_merge is not None:
        commits = [commit for commit in commits if commit.sha != synthetic_merge]
    return [commit for commit in commits if not _is_pure_upstream_merge(root, commit, base)]


def _imported_count(root: Path, base: str | None, boundary: Boundary) -> int:
    """How many commits of the checked range this boundary removes."""
    rev_range = f"{base}..HEAD" if base else "HEAD"
    current_main = commit(root, "origin/main")
    excluded = (current_main,) if current_main is not None else ()
    whole = git_text(root, ("rev-list", "--count", rev_range, *(("--not", *excluded) if excluded else ()))).strip()
    kept = git_text(root, ("rev-list", "--count", rev_range, "--not", *excluded, boundary.parent)).strip()
    return int(whole) - int(kept)


def _is_product_path(path: str) -> bool:
    """True when ``path`` is not exempt (not specs/docs/.github and not *.md)."""
    if path.endswith(".md"):
        return False
    return not path.startswith(_EXEMPT_PREFIXES)


def _missing_trailer_failures(commits: list[_Commit], bots: frozenset[Bot] = frozenset()) -> list[str]:
    """Item 3: a product-path commit exists, but no commit carries ``Spec:`` at all.

    A configured bot's dependency-only commit counts as ``Spec: none (deps)``:
    it is not a product change, so it never demands a trailer of its own.
    """
    touches_product = any(
        any(_is_product_path(path) for path in commit.paths)
        for commit in commits
        if not is_dependency_only_bot_commit(bots, commit.author, commit.paths)
    )
    has_trailer = any(commit.trailer_raw.strip() for commit in commits)
    if touches_product and not has_trailer:
        return [
            "spec-trailers: FAIL: a commit touches a product path but no commit in the "
            "range carries a Spec: trailer (use 'Spec: none (<reason>)' when none applies)"
        ]
    return []


def _known_requirement_ids(root: Path) -> set[str]:
    """Every backtick-quoted ID in a ``specs/*/requirements.md`` table row."""
    ids: set[str] = set()
    for path in sorted(root.glob("specs/*/requirements.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise CannotRun(f"could not read {path}: {exc}") from exc
        ids.update(_ID_IN_BACKTICKS.findall(text))
    return ids


def _unknown_id_failures(named: list[str], known: set[str]) -> list[str]:
    """Item 4: a trailer names an ID with no requirements.md row."""
    unknown = sorted({identifier for identifier in named if identifier not in known})
    if not unknown:
        return []
    return [f"spec-trailers: FAIL: unknown requirement id(s), no requirements.md row: {', '.join(unknown)}"]


def _bound_ids(root: Path, aliases: Aliases | None = None, revision: str | None = None) -> set[str]:
    """Every requirement ID on a bound-test line of the tree, or of ``revision``, via one grep call."""
    result = run_git(root, ("grep", "-n", "-I", "-E", _BOUND_TEST_PATTERN, *((revision,) if revision else ())))
    if result.returncode not in (0, 1):
        detail = (result.stderr or "").strip()[:400]
        raise CannotRun(f"git grep failed: {detail}")
    ids: set[str] = set()
    for line in (result.stdout or "").splitlines():
        ids.update(canonical_id(rid, aliases or {}) for rid in _ID_ANYWHERE.findall(line))
    return ids


def _live_requirement_ids(root: Path) -> set[str]:
    """Every ``specs/*/requirements.md`` row that is not a retired tombstone."""
    live: set[str] = set()
    for path in sorted(root.glob("specs/*/requirements.md")):
        try:
            rows = parse_rows(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            raise CannotRun(f"could not read {path}: {exc}") from exc
        live.update(row.id for row in rows if row.retired_reason is None)
    return live


def _unproven(identifier: str, bound: set[str], live: set[str]) -> list[str]:
    """The IDs still lacking a bound test for ``identifier``: itself, or the leaves of its live children.

    A rollup parent is proven by its children (the status rollup takes the minimum of
    them), so an unbound parent with live direct children is as proven as the least
    proven child; a parent bound directly, or a row with no live child, stands on its own.
    """
    if identifier in bound:
        return []
    children = [rid for rid in sorted(live) if rid.rsplit(".", 1)[0] == identifier and "." in rid[len(identifier) :]]
    if not children:
        return [identifier]
    return [rid for child in children for rid in _unproven(child, bound, live)]


def _unbound_id_failures(
    named: list[str], known: set[str], root: Path, *, aliases: Aliases | None = None, live: set[str] | None = None
) -> list[str]:
    """Item 5: a trailered, known ID with no bound test anywhere in the tree, directly or through its children."""
    known_named = sorted({identifier for identifier in named if identifier in known})
    if not known_named:
        return []
    bound = _bound_ids(root, aliases)
    rows = _live_requirement_ids(root) if live is None else live
    unbound = sorted({rid for identifier in known_named for rid in _unproven(identifier, bound, rows)})
    if not unbound:
        return []
    return [f"spec-trailers: FAIL: requirement id(s) with no bound test in the tree: {', '.join(unbound)}"]


def main(argv: list[str]) -> int:
    args = _parse_args(argv)
    root = repo_root(args.root)
    base = upstream_base(root, args.base_ref)
    boundaries = load_boundaries(root)
    commits = _load_commits(root, base, boundaries)
    for boundary in boundaries:
        print(
            f"spec-trailers: imported history: {_imported_count(root, base, boundary)} commit(s) excluded, "
            f"imported from {boundary.source} before merge {boundary.merge[:12]} (declared in pyproject.toml)"
        )
    # A delivery that was reverted in the same range delivers nothing: its
    # ``Spec:`` trailer must not demand a bound test for work that is gone.
    reverted = reverted_shas(root, "HEAD")
    aliases = load_aliases(root)
    named = canonical_trailer_ids([commit.trailer_raw for commit in commits if commit.sha not in reverted], aliases)
    known = set(canonical_ids(_known_requirement_ids(root), aliases))
    failures = _missing_trailer_failures(commits, load_bots(root))
    failures += _unknown_id_failures(named, known)
    bound = _bound_ids(root, aliases)
    claimed = set(canonical_ids(set(test_bindings(root)), aliases))
    failures += reopen_failures(root, base, known=known, bound=claimed, gone=reverted)
    withdrawn, withdrawal_errors = withdrawals(
        root,
        base,
        named=set(named),
        known=known,
        bound=bound,
        bound_at=lambda revision: _bound_ids(root, aliases, revision),
    )
    failures += withdrawal_errors
    failures += removal_failures(
        root, base, named=set(named), aliases=aliases, bound_at=lambda revision: _bound_ids(root, aliases, revision)
    )
    failures += _unbound_id_failures([rid for rid in named if rid not in withdrawn], known, root, aliases=aliases)
    if failures:
        for line in failures:
            print(line)
        return 1
    print(f"spec-trailers: OK: {len(commits)} commit(s) checked")
    return 0
