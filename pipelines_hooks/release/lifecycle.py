"""The release of a candidate is an explicit state machine (PIPE-RELEASE-R029.7).

States: ``candidate`` (built, nothing proven), ``smoked`` (the cluster run passed every check), ``evidenced``
(the evidence file is complete: every check and leg passed, every required platform present), ``signed_off`` (the
owner approved those bytes), ``published`` (the index serves them) and the two exits ``refused`` and ``withdrawn``.
``refused`` and ``withdrawn`` are terminal, and so is nothing else: ``published`` can still be withdrawn.

Events are guarded. The guard of an event is a pure function of the record, the evidence and the files; a guard
that fails refuses the event with a typed code and leaves the record as it was. The state is data: a JSON record
(``release-state.json``) written next to the evidence, never inferred from which files exist. ``transition`` is the
one function that maps ``(state, event)`` to the next state; every other function only decides whether the event is
allowed. The machine is described in ``ontology/release_lifecycle.ttl`` and a test keeps the two equal.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from pipelines_hooks.release import candidate

SCHEMA = 1
INITIAL = "candidate"
TERMINAL = ("refused", "withdrawn")
STATES = ("candidate", "smoked", "evidenced", "signed_off", "published", *TERMINAL)
EVENTS = ("smoke_pass", "write_evidence", "sign_off", "publish", "refuse", "withdraw")

#: The sparse matrix ``(state, event) -> next state``; a missing cell is ``ILLEGAL_TRANSITION``.
TABLE: dict[tuple[str, str], str] = {
    ("candidate", "smoke_pass"): "smoked",
    ("smoked", "write_evidence"): "evidenced",
    ("evidenced", "sign_off"): "signed_off",
    ("signed_off", "publish"): "published",
    ("candidate", "refuse"): "refused",
    ("smoked", "refuse"): "refused",
    ("evidenced", "refuse"): "refused",
    ("signed_off", "refuse"): "refused",
    ("published", "withdraw"): "withdrawn",
}

#: Every code a refusal can carry.
CODES = (
    "ILLEGAL_TRANSITION",
    "SMOKE_NOT_PASSED",
    "EVIDENCE_UNUSABLE",
    "PLATFORM_MISSING",
    "LEG_FAILED",
    "SIGN_OFF_MISSING",
    "NOT_TESTED_BYTES",
    "REASON_MISSING",
    "RECORD_UNUSABLE",
)


class Refusal(Exception):
    """A typed refusal of one event; the record is unchanged."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def transition(state: str, event: str) -> str:
    """The next state of one edge; ``ILLEGAL_TRANSITION`` on any missing cell. The only place edges are decided."""
    try:
        return TABLE[(state, event)]
    except KeyError:
        raise Refusal("ILLEGAL_TRANSITION", f"no edge from {state} on {event}") from None


def new_record(commit: str | dict[str, str]) -> dict:
    return {"schema": SCHEMA, "state": INITIAL, "commit": commit, "history": []}


def _usable(record: object) -> dict:
    if (
        not isinstance(record, dict)
        or record.get("schema") != SCHEMA
        or record.get("state") not in STATES
        or not isinstance(record.get("commit"), (str, dict))
        or not record.get("commit")
        or not isinstance(record.get("history"), list)
    ):
        raise Refusal("RECORD_UNUSABLE", "not a schema 1 release record")
    return record


def guard(event: str, evidence: object, commit: str | dict[str, str], files: list[Path], by: str, reason: str) -> None:
    """Raise the typed refusal when the event may not fire for this evidence and these files."""
    if event == "smoke_pass":
        checks = evidence.get("checks") if isinstance(evidence, dict) else None
        if (
            not isinstance(checks, list)
            or not checks
            or any(not isinstance(c, dict) or c.get("passed") is not True for c in checks)
        ):
            raise Refusal("SMOKE_NOT_PASSED", "the cluster run recorded no checks or a failed one")
    elif event in ("write_evidence", "sign_off"):
        _evidence_guard(evidence)
        if event == "sign_off" and not by.strip():
            raise Refusal("SIGN_OFF_MISSING", "a sign-off names who approved the bytes")
    elif event == "publish":
        _evidence_guard(evidence)
        problems = candidate.file_problems(evidence, commit, files) if files else ["no files to publish"]  # type: ignore[arg-type]
        if problems:
            raise Refusal("NOT_TESTED_BYTES", "; ".join(problems))
    elif event in ("refuse", "withdraw") and not reason.strip():
        raise Refusal("REASON_MISSING", f"{event} records why")


def _evidence_guard(evidence: object) -> None:
    problems = candidate.evidence_problems(evidence)
    if not problems:
        return
    if isinstance(evidence, dict):
        missing = candidate.matrix_problems(evidence)
        if missing:
            raise Refusal("PLATFORM_MISSING", "; ".join(missing))
        legs = candidate.leg_problems(evidence)
        if legs:
            raise Refusal("LEG_FAILED", "; ".join(legs))
    raise Refusal("EVIDENCE_UNUSABLE", "; ".join(problems))


def advance(
    record: dict,
    event: str,
    *,
    evidence: object = None,
    files: list[Path] | None = None,
    by: str = "",
    reason: str = "",
    now: datetime | None = None,
) -> dict:
    """The record after one event: a new dict, or a Refusal. Nothing is written here."""
    record = _usable(record)
    target = transition(record["state"], event)
    guard(event, evidence, record["commit"], files or [], by, reason)
    stamp = (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry = {"event": event, "from": record["state"], "to": target, "at": stamp}
    if by:
        entry["by"] = by
    if reason:
        entry["reason"] = reason
    return {**record, "state": target, "history": [*record["history"], entry]}


def load(path: Path) -> dict:
    try:
        return _usable(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        raise Refusal("RECORD_UNUSABLE", f"{path} cannot be read") from None


def save(path: Path, record: dict) -> None:
    """Atomic write: a reader sees the old record or the new one, never half of one."""
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".release-state.")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=2) + "\n")
    os.replace(temporary, path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("init", "advance", "show"))
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--event", choices=EVENTS)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--commit", action="append", default=[], help="a sha, or name=sha (repeat per package)")
    parser.add_argument("--by", default="")
    parser.add_argument("--reason", default="")
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "init":
            if args.record.exists():
                raise Refusal("RECORD_UNUSABLE", f"{args.record} already exists")
            commit = candidate.parse_commits(args.commit)
            if not commit:
                raise Refusal("RECORD_UNUSABLE", "init needs --commit <sha> or name=sha pairs")
            record = new_record(commit)
        else:
            record = load(args.record)
        if args.action == "advance":
            if not args.event:
                parser.error("advance needs --event")
            evidence = None
            if args.evidence:
                try:
                    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    raise Refusal("EVIDENCE_UNUSABLE", f"{args.evidence} cannot be read") from None
            record = advance(record, args.event, evidence=evidence, files=args.files, by=args.by, reason=args.reason)
        if args.action != "show":
            save(args.record, record)
    except Refusal as refusal:
        print(f"release-state: REFUSED {refusal}")
        return 1
    print(f"release-state: {record['state']}")
    return 0
