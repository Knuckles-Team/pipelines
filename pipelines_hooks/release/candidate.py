"""release-candidate: upload only files that a passing candidate evidence file vouches for.

A candidate is built once, smoke-tested as those exact files in a cluster, and published as the same bytes.
The cluster run writes one evidence JSON: the manifest (name, version, sha256, source commit of every wheel), the
image digest and each check with its result. This check is what a release tool runs before it uploads anything.
Every file must have a sha256 that appears in the manifest of a passing evidence file, and that manifest row must
carry the commit being released. A file the evidence does not list, a changed byte, a failing check or an evidence
file for another commit refuses the whole upload.

Platforms (schema 2, PIPE-RELEASE-R035.3). Each manifest row names its ``platform`` (the wheel tag, or ``sdist``). The
evidence carries ``legs``: one ``{platform, sha256, passed, run}`` per file, the cluster smoke for the files the cluster
ran and the build leg (roundtrip) for the others. ``required_platforms`` (an exact tag such as
``manylinux_2_28_x86_64``, or ``name:tag`` for one package) must each have a passing leg on a manifest row of that
platform, and every manifest row of a required platform is covered by exactly one leg.

Evidence shape (schema 1)::

    {"schema": 1, "passed": true,
     "manifest": [{"name": "arbora", "version": "0.1.12", "sha256": "<hex>", "commit": "<sha>"}],
     "image": {"digest": "sha256:<hex>"},
     "checks": [{"name": "restart-read", "passed": true}]}

    pipelines-hook release-candidate check --evidence <file> --commit <sha> <release file>...
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

SCHEMAS = (1, 2)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def evidence_problems(evidence: object, required: list[str] | None = None) -> list[str]:
    """Why the evidence file itself cannot vouch for anything; empty when it is a passing, well-formed one."""
    if not isinstance(evidence, dict) or evidence.get("schema") not in SCHEMAS:
        return [f"the evidence is not a schema {'/'.join(map(str, SCHEMAS))} candidate evidence file"]
    manifest, checks = evidence.get("manifest"), evidence.get("checks")
    if not isinstance(manifest, list) or not manifest:
        return ["the evidence lists no manifest"]
    if not isinstance(checks, list) or not checks:
        return ["the evidence records no checks"]
    problems = []
    for row in manifest:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k] for k in ("name", "version", "sha256", "commit")
        ):
            problems.append(f"incomplete manifest row: {row!r}")
    failed = [str(c.get("name")) for c in checks if not isinstance(c, dict) or c.get("passed") is not True]
    if failed:
        problems.append(f"checks that did not pass: {', '.join(failed)}")
    problems += legs_problems(evidence, required or [])
    image = evidence.get("image")
    if not isinstance(image, dict) or not str(image.get("digest", "")).startswith("sha256:"):
        problems.append("the evidence names no image digest")
    if evidence.get("passed") is not True:
        problems.append("the evidence is not marked passed")
    return problems


def _norm(name: object) -> str:
    return str(name).lower().replace("_", "-")


def _required(entry: str) -> tuple[str, str]:
    """``name:platform`` or a bare ``platform`` (every package) -> (name or empty, platform)."""
    name, _, platform = entry.rpartition(":")
    return _norm(name) if name else "", platform


def legs_findings(evidence: dict, required: list[str]) -> list[tuple[str, str]]:
    """``(code, text)`` for every required platform without a passing leg of a manifest row."""
    rows = [r for r in evidence.get("manifest") or [] if isinstance(r, dict)]
    legs = [leg for leg in evidence.get("legs") or [] if isinstance(leg, dict)]
    by_sha: dict[str, list[dict]] = {}
    for leg in legs:
        by_sha.setdefault(str(leg.get("sha256")), []).append(leg)
    known = {str(r.get("sha256")) for r in rows}
    findings = [
        ("MANIFEST_MISMATCH", f"a {leg.get('platform')} leg names a file that is not a manifest row")
        for leg in legs
        if str(leg.get("sha256")) not in known
    ]
    for entry in required:
        name, platform = _required(entry)
        wanted = [r for r in rows if r.get("platform") == platform and (not name or _norm(r.get("name")) == name)]
        if not wanted:
            findings.append(("PLATFORM_LEG_MISSING", f"the required platform {entry} has no file in the candidate"))
        for row in wanted:
            covering = by_sha.get(str(row.get("sha256")), [])
            if len(covering) != 1 or covering[0].get("platform") != platform:
                findings.append(
                    ("PLATFORM_LEG_MISSING", f"{row.get('name')} {platform}: needs exactly one {platform} leg")
                )
            elif covering[0].get("passed") is not True:
                findings.append(("PLATFORM_LEG_FAILED", f"{row.get('name')} {platform}: its leg did not pass"))
    return findings


def legs_problems(evidence: dict, required: list[str]) -> list[str]:
    return [text for _, text in legs_findings(evidence, required)]


def commit_for(commit: str | dict[str, str], name: str) -> str:
    """The commit a row of package ``name`` must carry: one commit for every package, or one per package."""
    return commit if isinstance(commit, str) else commit.get(name, "")


def parse_commits(values: list[str]) -> str | dict[str, str]:
    """``--commit`` values: one bare sha for every package, or ``name=sha`` pairs for a multi-package candidate."""
    pairs = [v.split("=", 1) for v in values if "=" in v]
    if pairs and len(pairs) == len(values):
        return {name.strip().lower().replace("_", "-"): sha for name, sha in pairs}
    return values[0] if len(values) == 1 and "=" not in values[0] else ""


def file_findings(evidence: dict, commit: str | dict[str, str], files: list[Path]) -> list[tuple[str, str]]:
    """``(code, text)`` for every file the evidence does not vouch for at ``commit``."""
    rows = {row["sha256"]: row for row in evidence.get("manifest") or []}
    findings = []
    for path in files:
        if not path.is_file():
            findings.append(("NOT_TESTED_BYTES", f"{path}: no such file"))
            continue
        row = rows.get(_sha256(path))
        if row is None:
            findings.append(
                ("NOT_TESTED_BYTES", f"{path.name}: sha256 is not in the candidate evidence (not the tested bytes)")
            )
            continue
        wanted = commit_for(commit, _norm(row["name"]))
        if row["commit"] != wanted:
            findings.append(
                ("WRONG_COMMIT", f"{path.name}: the evidence is for commit {row['commit'][:12]}, not {wanted[:12]}")
            )
    return findings


def file_problems(evidence: dict, commit: str | dict[str, str], files: list[Path]) -> list[str]:
    return [text for _, text in file_findings(evidence, commit, files)]


def check(evidence_path: Path, commit: str | dict[str, str], files: list[Path]) -> list[str]:
    """Every reason the upload must be refused; empty when every file is vouched for."""
    if not commit:
        return ["no commit given"]
    if not files:
        return ["no files given"]
    try:
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"{evidence_path}: cannot read the evidence: {error}"]
    problems = evidence_problems(evidence, evidence.get("required_platforms") if isinstance(evidence, dict) else None)
    return problems or file_problems(evidence, commit, files)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("check",))
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--commit", required=True, action="append", help="a sha, or name=sha (repeat per package)")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    commit = parse_commits(args.commit)
    problems = check(args.evidence, commit, args.files)
    for problem in problems:
        print(f"release-candidate: REFUSED: {problem}")
    if not problems:
        print(f"release-candidate: {len(args.files)} file(s) are the tested bytes of the named commit(s)")
    return 1 if problems else 0
