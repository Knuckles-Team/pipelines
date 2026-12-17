"""release-candidate: upload only files that a passing candidate evidence file vouches for.

A candidate is built once, smoke-tested as those exact files in a cluster, and published as the same bytes.
The cluster run writes one evidence JSON: the manifest (name, version, sha256, source commit of every wheel), the
image digest and each check with its result. This check is what a release tool runs before it uploads anything.
Every file must have a sha256 that appears in the manifest of a passing evidence file, and that manifest row must
carry the commit being released. A file the evidence does not list, a changed byte, a failing check or an evidence
file for another commit refuses the whole upload.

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

SCHEMA = 1


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def evidence_problems(evidence: object) -> list[str]:
    """Why the evidence file itself cannot vouch for anything; empty when it is a passing, well-formed one."""
    if not isinstance(evidence, dict) or evidence.get("schema") != SCHEMA:
        return [f"the evidence is not a schema {SCHEMA} candidate evidence file"]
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
    image = evidence.get("image")
    if not isinstance(image, dict) or not str(image.get("digest", "")).startswith("sha256:"):
        problems.append("the evidence names no image digest")
    if evidence.get("passed") is not True:
        problems.append("the evidence is not marked passed")
    return problems


def file_problems(evidence: dict, commit: str, files: list[Path]) -> list[str]:
    """One finding per file the evidence does not vouch for at ``commit``."""
    rows = {row["sha256"]: row for row in evidence["manifest"]}
    problems = []
    for path in files:
        if not path.is_file():
            problems.append(f"{path}: no such file")
            continue
        row = rows.get(_sha256(path))
        if row is None:
            problems.append(f"{path.name}: sha256 is not in the candidate evidence (not the tested bytes)")
        elif row["commit"] != commit:
            problems.append(f"{path.name}: the evidence is for commit {row['commit'][:12]}, not {commit[:12]}")
    return problems


def check(evidence_path: Path, commit: str, files: list[Path]) -> list[str]:
    """Every reason the upload must be refused; empty when every file is vouched for."""
    if not commit:
        return ["no commit given"]
    if not files:
        return ["no files given"]
    try:
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"{evidence_path}: cannot read the evidence: {error}"]
    problems = evidence_problems(evidence)
    return problems or file_problems(evidence, commit, files)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("check",))
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    problems = check(args.evidence, args.commit, args.files)
    for problem in problems:
        print(f"release-candidate: REFUSED: {problem}")
    if not problems:
        print(f"release-candidate: {len(args.files)} file(s) are the tested bytes of {args.commit[:12]}")
    return 1 if problems else 0
