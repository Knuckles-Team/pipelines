"""Landing commits: non-merge commits reachable from ``head`` that touch product paths."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import NamedTuple

from pipelines_hooks.core.gitenv import git_text, run_git
from pipelines_hooks.specs.bindings import ids_in_match
from pipelines_hooks.specs.ids import BIND_RE, TOKEN_RE, expand_ranges, is_product_path
from pipelines_hooks.specs.trailer_ids import NONE_EXEMPTION

_RECORD_SEP = "\x1e"
_FIELD_SEP = "\x1f"
_REVERT_RE = re.compile(r"This reverts commit ([0-9a-f]{40})")
_SQUASH_SEPARATOR = re.compile(r"(?m)^-{3,}\s*$")
_SQUASH_PR_SUBJECT = re.compile(r"\s\(#\d+\)\s*$")
_SPEC_LINE = re.compile(r"(?m)^Spec:\s*(.+?)\s*$")
_WITHDRAW_LINE = re.compile(r"(?m)^Spec-Withdraw:\s*(.+?)\s*$")


class _Record(NamedTuple):
    sha: str
    message: str
    trailers: str
    files: str


def _parse_record(record: str) -> _Record | None:
    if _FIELD_SEP not in record:
        return None
    sha, message, trailers, files = record.split(_FIELD_SEP, 3)
    return _Record(sha, message, trailers, files)


def _declarations(message: str, trailers: str) -> str:
    """Explicit Spec trailers, plus GitHub squash-commit source trailers.

    GitHub's squash message embeds the source commit messages in a bullet list
    (and, for multi-commit PRs, a ``---------`` footer).  Git's trailer parser
    only sees the final footer block, so source ``Spec:`` trailers would
    otherwise disappear from canonical status history.  Restrict recovery to
    the recognizable squash shape; ordinary prose is still ignored.
    """
    subject = message.splitlines()[0] if message else ""
    if subject.lower().startswith("spec:"):
        trailers += "\n" + subject.partition(":")[2].strip()
    if _SQUASH_SEPARATOR.search(message) or _SQUASH_PR_SUBJECT.search(subject):
        source_block = _SQUASH_SEPARATOR.split(message, maxsplit=1)[0]
        trailers += "\n" + "\n".join(_SPEC_LINE.findall(source_block))
    return expand_ranges("\n".join(line for line in trailers.splitlines() if not NONE_EXEMPTION.match(line.strip())))


def _without_withdrawn(declared: str, message: str) -> str:
    """``declared`` minus the IDs a ``Spec-Withdraw:`` line of the same commit names.

    The whole message is read, so the withdrawal a squash carries in its body counts too.
    """
    lines = _WITHDRAW_LINE.findall(message)
    if not lines:
        return declared
    withdrawn = set(TOKEN_RE.findall(expand_ranges("\n".join(lines))))
    return TOKEN_RE.sub(lambda match: "" if match.group(1) in withdrawn else match.group(0), declared)


def _merge_members(root: Path, sha: str) -> set[str]:
    """A reverted merge (``git revert -m 1``) undoes every commit it brought in.

    A revert message can name a commit this clone does not have (it was never
    pushed, or its branch was deleted). Such a commit brought nothing into this
    history, so it has no members here.
    """
    if run_git(root, ("cat-file", "-e", f"{sha}^{{commit}}")).returncode != 0:
        return set()
    parents = git_text(root, ("rev-list", "--parents", "-n", "1", sha)).split()[1:]
    if len(parents) < 2:
        return set()
    return set(git_text(root, ("rev-list", f"{parents[0]}..{sha}")).split())


def expand_reverted(root: Path, reverted: set[str]) -> set[str]:
    """Reverted SHAs plus every member of a reverted merge."""
    out = set(reverted)
    for sha in reverted:
        out |= _merge_members(root, sha)
    return out


def landing_commits(root: Path, head: str) -> dict[str, str]:
    """commit SHA -> expanded declarations, for non-merge product commits.

    A commit named by a later ``This reverts commit <sha>`` is dropped: it
    stops counting as a landing (SPEC-STATUS-LIFECYCLE.md Sec3).
    """
    log_format = (
        f"--format={_RECORD_SEP}%H{_FIELD_SEP}%B{_FIELD_SEP}%(trailers:key=Spec,valueonly,unfold=true){_FIELD_SEP}"
    )
    raw = git_text(root, ("log", head, "--no-merges", "--no-renames", log_format, "--name-only"))
    commits: dict[str, str] = {}
    reverted: set[str] = set()
    for record in raw.split(_RECORD_SEP):
        parsed = _parse_record(record)
        if parsed is None:
            continue
        sha, message, trailers, files = parsed
        reverted |= set(_REVERT_RE.findall(message))
        if any(is_product_path(f) for f in files.split()):
            commits[sha] = _without_withdrawn(_declarations(message, trailers), message)
    for sha in expand_reverted(root, reverted):
        commits.pop(sha, None)
    return commits


def reverted_shas(root: Path, head: str) -> set[str]:
    """Every commit undone by a later revert reachable from ``head`` (merge members included)."""
    raw = git_text(root, ("log", head, "--format=%B", "--grep=This reverts commit"))
    return expand_reverted(root, set(_REVERT_RE.findall(raw)))


def reachable_shas(root: Path, head: str) -> set[str]:
    """Every commit SHA reachable from ``head`` (for legacy evidence validation)."""
    return set(git_text(root, ("rev-list", head)).split())


ATTRIBUTION_FILE = ".config/spec-landing-attributions.json"
_SHA_RE = re.compile(r"[0-9a-f]{40}")


def _added_marker_ids(root: Path, sha: str) -> tuple[bool, set[str]]:
    """(touches a product path, requirement IDs whose marker the commit's diff adds in a product file)."""
    diff = git_text(root, ("show", "--no-ext-diff", "--format=", "-U0", sha))
    touches = False
    path = ""
    ids: set[str] = set()
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
            touches = touches or is_product_path(path)
        elif line.startswith("+") and path and is_product_path(path):
            for match in BIND_RE.finditer(line[1:]):
                ids |= set(ids_in_match(match))
    return touches, ids


def _attribution_refusal(
    root: Path, head: str, rid: str, sha: object, bound: dict[str, list[str]], gone: set[str]
) -> str | None:
    if not isinstance(sha, str) or not _SHA_RE.fullmatch(sha):
        return "the value is not a 40-hex sha"
    if run_git(root, ("merge-base", "--is-ancestor", sha, head)).returncode != 0:
        return f"{sha[:12]} is not reachable from {head}"
    if sha in gone:
        return f"{sha[:12]} is reverted"
    touches, ids = _added_marker_ids(root, sha)
    if not touches:
        return f"{sha[:12]} touches no product path"
    if rid not in ids:
        return f"{sha[:12]} does not add a spec marker for {rid} in a product file"
    if not bound.get(rid):
        return f"no marker for {rid} remains at {head} in a bound test"
    return None


def checked_attributions(root: Path, head: str, bound: dict[str, list[str]]) -> tuple[dict[str, str], list[str]]:
    """Attributions of ``.config/spec-landing-attributions.json`` that pass every proof, and the refusals.

    Accepted: ``{requirement id: sha}``. Refused: one ``<id>: <reason>`` line each. Attributions only add
    to trailer landings; they never override them.
    """
    path = root / ATTRIBUTION_FILE
    if not path.exists():
        return {}, []
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {}, [f"{ATTRIBUTION_FILE}: not valid JSON ({exc})"]
    if not isinstance(loaded, dict):
        return {}, [f"{ATTRIBUTION_FILE}: not a JSON object of id to sha"]
    gone = reverted_shas(root, head)
    accepted: dict[str, str] = {}
    refused: list[str] = []
    for rid, sha in sorted(loaded.items()):
        reason = _attribution_refusal(root, head, rid, sha, bound, gone)
        if reason:
            refused.append(f"{rid}: {reason}")
        else:
            accepted[rid] = str(sha)
    return accepted, refused
