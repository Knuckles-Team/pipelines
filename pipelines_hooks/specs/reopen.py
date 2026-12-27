"""Rows that go back to SPECIFIED: ``Spec-Reopen`` declarations (PIPE-CONNSPEC-R001.8).

A delivered row can turn out to be built but reached by nothing. The row stays, and a commit that carries
``Spec-Reopen: <IDs>`` and ``Spec-Reopen-Reason: <text>`` cancels every landing of those IDs in its own history.
A later commit that names an ID in ``Spec:`` lands it again.
"""

from __future__ import annotations

from pathlib import Path

from pipelines_hooks.core.gitenv import git_text
from pipelines_hooks.specs.trailer_ids import named_ids

_RECORD = "\x01"
_FIELD = "\x02"
_FORMAT = (
    "%x01%H%x02%(trailers:key=Spec-Reopen,valueonly,separator=%x2C)"
    "%x02%(trailers:key=Spec-Reopen-Reason,valueonly,separator=%x20)"
)
MIN_REASON = 20


def declarations(root: Path, revisions: str) -> list[tuple[str, set[str], str]]:
    """Each declaring commit's SHA, reopened IDs and reason."""
    raw = git_text(root, ("log", "--no-merges", "--grep=^Spec-Reopen", f"--format={_FORMAT}", revisions))
    found = []
    for record in raw.split(_RECORD):
        sha, _, rest = record.strip().partition(_FIELD)
        ids, _, reason = rest.partition(_FIELD)
        if ids.strip() or reason.strip():
            found.append((sha, set(named_ids([ids])), " ".join(reason.split())))
    return found


def cancelled_landings(root: Path, head: str, gone: set[str]) -> dict[str, set[str]]:
    """Reopened ID -> every commit that no longer counts as a landing of it.

    These are the declaring commit and its ancestors. A reverted declaration cancels nothing.
    """
    cancelled: dict[str, set[str]] = {}
    for sha, ids, _ in declarations(root, head):
        if sha in gone:
            continue
        history = set(git_text(root, ("rev-list", sha)).split())
        for rid in ids:
            cancelled.setdefault(rid, set()).update(history)
    return cancelled


def reopen_failures(root: Path, base: str | None, *, known: set[str], bound: set[str], gone: set[str]) -> list[str]:
    """Why a declaration in the range is refused: no ID, no reason, an unknown ID, or a test that still claims it."""
    failures = []
    for sha, ids, reason in declarations(root, f"{base}..HEAD" if base else "HEAD"):
        if sha in gone:
            continue
        where = f"spec-trailers: FAIL: {sha[:12]}: Spec-Reopen"
        if not ids or len(reason) < MIN_REASON:
            failures.append(f"{where} needs IDs and a Spec-Reopen-Reason of {MIN_REASON}+ characters")
        failures += [f"{where} names {rid}, which is no requirement row; a row is kept" for rid in sorted(ids - known)]
        failures += [
            f"{where} names {rid}, but a test still claims it; remove that marker" for rid in sorted(ids & bound)
        ]
    return failures
