"""The release candidate is one explicit state machine from seal to publish (PIPE-RELEASE-R035.1, R035.2).

States: BUILT (sealed, nothing run), SMOKING (the cluster smoke is running), EVIDENCED (passing evidence recorded),
SIGNED_OFF (the accountable signer approved that evidence), PUBLISHING (an upload is in progress), PUBLISHED, and the
terminal exits FAILED, WITHDRAWN and SUPERSEDED. ``interrupt`` returns PUBLISHING to SIGNED_OFF so an upload can be
re-run with the same bytes; PUBLISHING takes no withdraw or supersede, so an upload is never abandoned half done.

The state is data: a JSON record (schema 2) next to the evidence, never inferred from which files exist.
``transition(record, event, ...)`` is the only code that assigns ``state``: it returns a new record or raises a typed
``Refusal`` and leaves the record as it was. ``TABLE`` is the one edge table; the machine is described in
``ontology/candidate_machine.ttl`` and a test keeps the two equal.

    pipelines-hook release-state init|advance|show --record R ...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from pipelines_hooks.release import candidate, candidate_source

SCHEMA = 2
INITIAL = "BUILT"
TERMINAL = ("PUBLISHED", "FAILED", "WITHDRAWN", "SUPERSEDED")
STATES = ("BUILT", "SMOKING", "EVIDENCED", "SIGNED_OFF", "PUBLISHING", "PUBLISHED", "FAILED", "WITHDRAWN", "SUPERSEDED")
EVENTS = (
    "start_smoke",
    "record_evidence_pass",
    "record_evidence_fail",
    "sign_off",
    "begin_publish",
    "confirm_published",
    "interrupt",
    "withdraw",
    "supersede",
)

#: ``(state, event) -> next state``; a missing cell is ``ILLEGAL_TRANSITION``.
TABLE: dict[tuple[str, str], str] = {
    ("BUILT", "start_smoke"): "SMOKING",
    ("SMOKING", "record_evidence_pass"): "EVIDENCED",
    ("SMOKING", "record_evidence_fail"): "FAILED",
    ("EVIDENCED", "sign_off"): "SIGNED_OFF",
    ("SIGNED_OFF", "begin_publish"): "PUBLISHING",
    ("PUBLISHING", "confirm_published"): "PUBLISHED",
    ("PUBLISHING", "interrupt"): "SIGNED_OFF",
    **{(s, "withdraw"): "WITHDRAWN" for s in ("BUILT", "SMOKING", "EVIDENCED", "SIGNED_OFF")},
    **{(s, "supersede"): "SUPERSEDED" for s in ("BUILT", "SMOKING", "EVIDENCED", "SIGNED_OFF")},
}

CODES = (
    "ILLEGAL_TRANSITION",
    "EVIDENCE_UNUSABLE",
    "EVIDENCE_FAILED",
    "MANIFEST_MISMATCH",
    "PLATFORM_LEG_MISSING",
    "PLATFORM_LEG_FAILED",
    "NOT_SIGNED_OFF",
    "SIGN_OFF_STALE",
    "NOT_TESTED_BYTES",
    "WRONG_COMMIT",
    "CANDIDATE_RECORD_UNREADABLE",
    "PREFLIGHT_MISSING",
    "CANDIDATE_BYTECODE",
    "CANDIDATE_NOT_REPRODUCIBLE",
    "LOCK_HASH_MISMATCH",
)


class Refusal(Exception):
    """A typed refusal of one event; the record is unchanged."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def next_state(state: str, event: str) -> str:
    """The one edge lookup; ``ILLEGAL_TRANSITION`` for any pair the table does not list."""
    try:
        return TABLE[(state, event)]
    except KeyError:
        raise Refusal("ILLEGAL_TRANSITION", f"no edge from {state} on {event}") from None


def manifest_digest(manifest: list[dict]) -> str:
    """The digest of what was sealed: the sorted (name, version, sha256, commit) rows."""
    rows = sorted((str(r["name"]), str(r["version"]), str(r["sha256"]), str(r["commit"])) for r in manifest)
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def evidence_digest(evidence: object) -> str:
    return hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()


def seal(candidate_id: str, commit: str | dict[str, str], manifest: list[dict], required: list[str]) -> dict:
    """The record of a freshly built candidate, in state BUILT."""
    return {
        "schema": SCHEMA,
        "candidate_id": candidate_id,
        "commit": commit,
        "state": INITIAL,
        "manifest_digest": manifest_digest(manifest),
        "required_platforms": list(required),
        "evidence_digest": None,
        "sign_off": None,
        "history": [],
    }


def _readable(record: object) -> dict:
    if (
        not isinstance(record, dict)
        or record.get("schema") != SCHEMA
        or record.get("state") not in STATES
        or not record.get("commit")
        or not isinstance(record.get("history"), list)
        or not isinstance(record.get("required_platforms"), list)
    ):
        raise Refusal("CANDIDATE_RECORD_UNREADABLE", "not a schema 2 candidate record")
    return record


def _evidence_guard(record: dict, evidence: object) -> None:
    """Well-formed, passing evidence for the sealed manifest with a passing leg for every required platform."""
    if not isinstance(evidence, dict) or evidence.get("schema") not in candidate.SCHEMAS:
        raise Refusal("EVIDENCE_UNUSABLE", "not a candidate evidence file")
    manifest = evidence.get("manifest")
    if not isinstance(manifest, list) or not manifest or not isinstance(evidence.get("checks"), list):
        raise Refusal("EVIDENCE_UNUSABLE", "the evidence lists no manifest or no checks")
    if any(
        not isinstance(r, dict) or not all(isinstance(r.get(k), str) for k in ("name", "version", "sha256", "commit"))
        for r in manifest
    ):
        raise Refusal("EVIDENCE_UNUSABLE", "an incomplete manifest row")
    image = evidence.get("image")
    if not evidence["checks"] or not isinstance(image, dict) or not str(image.get("digest", "")).startswith("sha256:"):
        raise Refusal("EVIDENCE_UNUSABLE", "no checks or no image digest")
    failed = [str(c.get("name")) for c in evidence["checks"] if not isinstance(c, dict) or c.get("passed") is not True]
    if failed or evidence.get("passed") is not True:
        raise Refusal("EVIDENCE_FAILED", ", ".join(failed) or "the evidence is not marked passed")
    if manifest_digest(manifest) != record["manifest_digest"]:
        raise Refusal("MANIFEST_MISMATCH", "the evidence manifest is not the sealed one")
    findings = candidate.legs_findings(evidence, record["required_platforms"])
    if findings:
        code = "PLATFORM_LEG_FAILED" if any(c == "PLATFORM_LEG_FAILED" for c, _ in findings) else findings[0][0]
        raise Refusal(code, "; ".join(t for _, t in findings))


def _preflight_guard(record: dict, report: object) -> None:
    """start_smoke needs the preflight of the sealed manifest: clean files that rebuild and match the refreshed lock."""
    found = candidate_source.findings(report, record["manifest_digest"], manifest_digest)
    if found:
        order = ("PREFLIGHT_MISSING", "CANDIDATE_BYTECODE", "CANDIDATE_NOT_REPRODUCIBLE", "LOCK_HASH_MISMATCH")
        code = min((c for c, _ in found), key=order.index)
        raise Refusal(code, "; ".join(t for c, t in found if c == code))


def _guard(record: dict, event: str, evidence: object, files: list[Path], signer: str) -> None:
    if event == "start_smoke":
        _preflight_guard(record, evidence)
    elif event == "record_evidence_pass":
        _evidence_guard(record, evidence)
    elif event == "sign_off":
        if not signer.strip():
            raise Refusal("NOT_SIGNED_OFF", "a sign-off names the accountable signer")
        if record["evidence_digest"] is None or evidence_digest(evidence) != record["evidence_digest"]:
            raise Refusal("SIGN_OFF_STALE", "the evidence is not the evidence that was recorded")
    elif event in ("begin_publish", "confirm_published"):
        sign_off = record["sign_off"]
        if not sign_off:
            raise Refusal("NOT_SIGNED_OFF", "no sign-off is recorded")
        if (
            evidence_digest(evidence) != sign_off["evidence_digest"]
            or sign_off["evidence_digest"] != record["evidence_digest"]
        ):
            raise Refusal("SIGN_OFF_STALE", "the sign-off names other evidence than the one presented")
        _evidence_guard(record, evidence)
        found = (
            candidate.file_findings(evidence, record["commit"], files) if files else [("NOT_TESTED_BYTES", "no files")]
        )
        if not found and len(files) != len(evidence["manifest"]):
            found = [("NOT_TESTED_BYTES", f"{len(files)} file(s) for {len(evidence['manifest'])} manifest row(s)")]
        if found:
            code = "WRONG_COMMIT" if all(c == "WRONG_COMMIT" for c, _ in found) else "NOT_TESTED_BYTES"
            raise Refusal(code, "; ".join(t for _, t in found))


def transition(
    record: dict,
    event: str,
    *,
    evidence: object = None,
    files: list[Path] | None = None,
    signer: str = "",
    reason: str = "",
    now: datetime | None = None,
) -> dict:
    """The record after one event: a new dict or a Refusal. The only function that assigns ``state``."""
    record = _readable(record)
    target = next_state(record["state"], event)
    _guard(record, event, evidence, files or [], signer)
    entry = {
        "event": event,
        "from": record["state"],
        "to": target,
        "at": (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if signer:
        entry["signer"] = signer
    if reason:
        entry["reason"] = reason
    after = {**record, "state": target, "history": [*record["history"], entry]}
    if event == "record_evidence_pass":
        after["evidence_digest"] = evidence_digest(evidence)
    elif event == "sign_off":
        after["sign_off"] = {"signer": signer, "evidence_digest": record["evidence_digest"]}
    return after


def load(path: Path) -> dict:
    try:
        return _readable(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        raise Refusal("CANDIDATE_RECORD_UNREADABLE", f"{path} cannot be read") from None


def save(path: Path, record: dict) -> None:
    """Atomic write: a reader sees the old record or the new one, never half of one."""
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".candidate-record.")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=2) + "\n")
    os.replace(temporary, path)


def _read_json(path: Path | None) -> object:
    if path is None:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal("EVIDENCE_UNUSABLE", f"{path} cannot be read") from None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("init", "advance", "show"))
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--event", choices=EVENTS)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--manifest", type=Path, help="init: the sealed manifest rows (JSON list)")
    parser.add_argument("--candidate-id", default="")
    parser.add_argument("--required", action="append", default=[], help="init: a required platform tag, or name:tag")
    parser.add_argument("--commit", action="append", default=[], help="init: a sha, or name=sha (repeat per package)")
    parser.add_argument("--signer", default="")
    parser.add_argument("--reason", default="")
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "init":
            commit = candidate.parse_commits(args.commit)
            manifest = _read_json(args.manifest)
            if (
                args.record.exists()
                or not commit
                or not isinstance(manifest, list)
                or not manifest
                or not args.candidate_id
            ):
                raise Refusal(
                    "CANDIDATE_RECORD_UNREADABLE", "init needs a new --record, --candidate-id, --commit and --manifest"
                )
            record = seal(args.candidate_id, commit, manifest, args.required)
        else:
            record = load(args.record)
        if args.action == "advance":
            if not args.event:
                parser.error("advance needs --event")
            record = transition(
                record,
                args.event,
                evidence=_read_json(args.evidence),
                files=args.files,
                signer=args.signer,
                reason=args.reason,
            )
        if args.action != "show":
            save(args.record, record)
    except Refusal as refusal:
        print(f"release-state: REFUSED {refusal}")
        return 1
    print(f"release-state: {record['state']}")
    return 0
