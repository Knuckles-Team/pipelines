"""The candidate files are clean, rebuild from their commit, and match the lock (PIPE-RELEASE-R035.7, R035.8).

A candidate set is only worth smoking when its bytes are the bytes of its source. Three checks, one per typed code:

* ``CANDIDATE_BYTECODE``: no wheel or sdist holds a ``__pycache__`` directory or a ``.pyc``/``.pyo`` file. A stray one
  means the build read a working tree, not a commit.
* ``CANDIDATE_NOT_REPRODUCIBLE``: the file rebuilds byte-identical from its recorded commit. The source is
  ``git archive <commit>`` into an empty directory and the build runs there with ``SOURCE_DATE_EPOCH=0``; a package that
  needs a step before the build (a bundled asset, a native toolchain) names its own build command.
* ``LOCK_HASH_MISMATCH``: the lock was refreshed against the candidate index, so its hashes for the candidate packages
  are exactly the candidate sha256 values (the committed lock stays valid after the bytes are published).

``preflight`` runs the three over a candidate manifest and writes one document; ``start_smoke`` of the candidate machine
accepts only a document that covers the sealed manifest with every check passed.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import shlex
import subprocess
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path

from pipelines_hooks.release import reproducible_build

SCHEMA = 1
BYTECODE_SUFFIXES = (".pyc", ".pyo")
UNREADABLE = "<unreadable archive>"
DEFAULT_BUILD = "uv build --wheel --sdist --out-dir {out}"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _norm(name: str) -> str:
    return name.strip().lower().replace("_", "-").replace(".", "-")


def members(path: Path) -> list[str]:
    """Every member name of a wheel (zip) or an sdist (tar)."""
    try:
        if path.suffix == ".whl":
            with zipfile.ZipFile(path) as archive:
                return archive.namelist()
        with tarfile.open(path) as archive:
            return archive.getnames()
    except (OSError, zipfile.BadZipFile, tarfile.TarError):
        return [UNREADABLE]


def bytecode_members(path: Path) -> list[str]:
    """The members that are bytecode or live in a bytecode cache directory."""
    return [
        n for n in members(path) if n == UNREADABLE or "__pycache__" in n.split("/") or n.endswith(BYTECODE_SUFFIXES)
    ]


def rebuild(path: Path, repo: Path, commit: str, build: str = DEFAULT_BUILD) -> str:
    """The sha256 of ``path``'s name as rebuilt from ``commit``, or an empty string when the build produced no such file."""
    with tempfile.TemporaryDirectory(prefix="candidate-rebuild-") as work:
        source, out = Path(work, "source"), Path(work, "out")
        source.mkdir()
        out.mkdir()
        archive = subprocess.run(["git", "-C", str(repo), "archive", commit], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(source)], input=archive, check=True)
        env = {**os.environ, "SOURCE_DATE_EPOCH": "0"}
        done = subprocess.run(
            ["bash", "-c", build.format(out=shlex.quote(str(out)))], cwd=source, env=env, capture_output=True
        )
        reproducible_build.normalize_dir(out)
        built = out / path.name
        return _sha256(built) if done.returncode == 0 and built.is_file() else ""


def lock_hashes(lock: Path) -> dict[str, dict[str, set[str]]]:
    """``{package: {version: {sha256 ...}}}`` from a uv.lock: every wheel and sdist hash the lock records."""
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    found: dict[str, dict[str, set[str]]] = {}
    for package in data.get("package", []):
        hashes = {w["hash"].removeprefix("sha256:") for w in package.get("wheels", []) if "hash" in w}
        sdist = package.get("sdist") or {}
        if "hash" in sdist:
            hashes.add(sdist["hash"].removeprefix("sha256:"))
        found.setdefault(_norm(package["name"]), {})[str(package.get("version", ""))] = hashes
    return found


def preflight(
    candidate: dict,
    directory: Path,
    sources: dict[str, Path],
    lock: Path | None,
    builds: dict[str, str] | None = None,
) -> dict:
    """One row per candidate file: its manifest fields and whether it is clean, rebuilds, and is in the lock."""
    builds = builds or {}
    hashes = lock_hashes(lock) if lock is not None else None
    rows = []
    for entry in [*candidate["wheels"], *candidate.get("sdists", [])]:
        name = _norm(entry["name"])
        path = directory / entry["filename"] if "filename" in entry else _find(directory, entry)
        repo = sources.get(name)
        rows.append(
            {
                "name": entry["name"],
                "version": entry["version"],
                "sha256": entry["sha256"],
                "commit": entry["commit"],
                "platform": entry["platform"],
                "file": path.name if path else "",
                "clean": bool(path) and not bytecode_members(path),
                "bytecode": bytecode_members(path)[:5] if path else [],
                "rebuilt": bool(
                    path
                    and repo
                    and rebuild(path, repo, entry["commit"], builds.get(name, DEFAULT_BUILD)) == entry["sha256"]
                ),
                "source": bool(repo),
                "in_lock": hashes is not None and entry["sha256"] in hashes.get(name, {}).get(entry["version"], set()),
            }
        )
    extra = lock_extras(lock, candidate) if lock is not None else []
    return {"schema": SCHEMA, "rows": rows, "lock_checked": lock is not None, "lock_extra": extra}


def _find(directory: Path, entry: dict) -> Path | None:
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix in (".whl", ".gz") and _sha256(path) == entry["sha256"]:
            return path
    return None


def findings(report: object, manifest_digest: str, digest_of) -> list[tuple[str, str]]:
    """``(code, text)`` for what the preflight report does not prove; empty when it proves everything."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA or not isinstance(report.get("rows"), list):
        return [("PREFLIGHT_MISSING", "no candidate preflight report")]
    rows = report["rows"]
    if digest_of(rows) != manifest_digest:
        return [("PREFLIGHT_MISSING", "the preflight report does not cover the sealed manifest")]
    out: list[tuple[str, str]] = []
    for row in rows:
        label = f"{row['name']} {row.get('platform', '')} {row['sha256'][:12]}"
        if not row.get("clean"):
            out.append(("CANDIDATE_BYTECODE", f"{label} holds bytecode or is unreadable: {row.get('bytecode')}"))
        if not row.get("rebuilt"):
            why = (
                "has no source repository to rebuild from"
                if not row.get("source")
                else "does not rebuild byte-identical from its commit"
            )
            out.append(("CANDIDATE_NOT_REPRODUCIBLE", f"{label} {why}"))
        if not report.get("lock_checked") or not row.get("in_lock"):
            out.append(("LOCK_HASH_MISMATCH", f"{label} is not a hash of its package in the lock"))
    for stale in report.get("lock_extra") or []:
        out.append(("LOCK_HASH_MISMATCH", f"the lock records a hash that is no candidate file: {stale}"))
    return out


def lock_extras(lock: Path, candidate: dict) -> list[str]:
    """Hashes the lock records for a candidate package that are not candidate files (a stale entry)."""
    ours = {(_norm(e["name"]), e["version"]): set() for e in candidate["wheels"]}
    for entry in [*candidate["wheels"], *candidate.get("sdists", [])]:
        ours.setdefault((_norm(entry["name"]), entry["version"]), set()).add(entry["sha256"])
    hashes = lock_hashes(lock)
    return sorted(
        f"{name} {version}: {h[:12]}"
        for (name, version), mine in ours.items()
        for h in hashes.get(name, {}).get(version, set()) - mine
    )


def candidate_index(candidate: dict, directory: Path, out: Path) -> list[Path]:
    """A static, read-only package index (PEP 503) of the candidate files: ``out/simple/<name>/index.html``.

    Every link carries the file's ``#sha256=`` fragment. Serve ``out`` with any static file server and give it to
    ``uv lock`` beside the public index to refresh a lock whose hashes equal the candidate's.
    """
    pages = []
    by_name: dict[str, list[dict]] = {}
    for entry in [*candidate["wheels"], *candidate.get("sdists", [])]:
        by_name.setdefault(_norm(entry["name"]), []).append(entry)
    for name, entries in by_name.items():
        page = out / "simple" / name / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        links = []
        for entry in entries:
            path = directory / entry["filename"] if "filename" in entry else _find(directory, entry)
            if path is None:
                raise FileNotFoundError(f"{name}: the file with sha256 {entry['sha256']} is not in {directory}")
            target = out / "files" / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
            links.append(
                f'<a href="../../files/{html.escape(path.name)}#sha256={entry["sha256"]}">{html.escape(path.name)}</a><br>'
            )
        page.write_text("<!DOCTYPE html><html><body>\n" + "\n".join(links) + "\n</body></html>\n", encoding="utf-8")
        pages.append(page)
    return pages


def main(argv: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("preflight", "index"))
    parser.add_argument("--candidate", type=Path, required=True, help="the candidate.json")
    parser.add_argument(
        "--dir", type=Path, help="the directory of the candidate files (default: beside candidate.json)"
    )
    parser.add_argument(
        "--source", action="append", default=[], metavar="NAME=REPO", help="preflight: a package's git repository"
    )
    parser.add_argument(
        "--build",
        action="append",
        default=[],
        metavar="NAME=COMMAND",
        help="preflight: a package's own build command; {out} is the output directory",
    )
    parser.add_argument("--lock", type=Path, help="preflight: the uv.lock refreshed against the candidate index")
    parser.add_argument(
        "--out", type=Path, required=True, help="preflight: the report file; index: the index directory"
    )
    args = parser.parse_args(argv)
    candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
    directory = args.dir or args.candidate.parent
    if args.action == "index":
        pages = candidate_index(candidate, directory, args.out)
        print(f"candidate-index: {len(pages)} package page(s) under {args.out}/simple")
        return 0
    sources = {_norm(k): Path(v) for k, v in (s.split("=", 1) for s in args.source)}
    builds = {_norm(k): v for k, v in (b.split("=", 1) for b in args.build)}
    report = preflight(candidate, directory, sources, args.lock, builds)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    from pipelines_hooks.release.candidate_machine import manifest_digest

    problems = findings(report, manifest_digest(report["rows"]), manifest_digest)
    for code, text in problems:
        print(f"candidate-preflight: REFUSED {code}: {text}")
    if not problems:
        print(
            f"candidate-preflight: {len(report['rows'])} file(s) are clean, rebuild from their commit and match the lock"
        )
    return 1 if problems else 0
