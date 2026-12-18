"""Build a release twice from one source tree and require identical bytes (PIPE-RELEASE-R035.9).

The build backend stamps an sdist with the build time, the builder's user and a gzip timestamp, so the same
contents give different bytes. ``normalize_sdist`` rewrites an archive with sorted entries, one fixed mtime,
root ownership with no names, normalized modes and a gzip header with no timestamp; file contents are
untouched. ``build`` copies the source twice, runs the build command in each copy with
``SOURCE_DATE_EPOCH=0``, normalizes the sdists and refuses unless both builds are byte-identical.

Usage:
    pipelines-hook reproducible-build normalize <sdist.tar.gz> ...
    pipelines-hook reproducible-build build --source <dir> --out <dir> [--command "<shell, {out} is the output dir>"]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

DEFAULT_COMMAND = "uv build --wheel --sdist --out-dir {out}"


class NotReproducible(Exception):
    """The two builds of one source tree differ, or a build produced nothing."""


def normalize_sdist(path: Path, epoch: int = 0) -> None:
    """Rewrite ``path`` in place so the same contents always give the same bytes."""
    with tarfile.open(path, "r:gz") as source:
        members = sorted(source.getmembers(), key=lambda member: member.name)
        payload = {
            member.name: source.extractfile(member).read()  # type: ignore[union-attr]
            for member in members
            if member.isfile()
        }
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as target:
        for member in members:
            entry = tarfile.TarInfo(member.name)
            entry.mtime, entry.uid, entry.gid, entry.uname, entry.gname = epoch, 0, 0, "", ""
            if member.isdir():
                entry.type, entry.mode = tarfile.DIRTYPE, 0o755
                target.addfile(entry)
            elif member.isfile():
                entry.size = len(payload[member.name])
                entry.mode = 0o755 if member.mode & 0o100 else 0o644
                target.addfile(entry, io.BytesIO(payload[member.name]))
            else:
                raise ValueError(f"sdist member {member.name} is neither a file nor a directory")
    with path.open("wb") as out, gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0, compresslevel=9) as gz:
        gz.write(raw.getvalue())


def normalize_dir(directory: Path) -> None:
    """Normalize every sdist in ``directory``."""
    for sdist in sorted(directory.glob("*.tar.gz")):
        normalize_sdist(sdist)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run(source: Path, out: Path, command: str) -> None:
    env = {**os.environ, "SOURCE_DATE_EPOCH": "0"}
    done = subprocess.run(["bash", "-c", command.format(out=shlex.quote(str(out)))], cwd=source, env=env)
    if done.returncode != 0:
        raise NotReproducible(f"the build command failed with status {done.returncode}")
    normalize_dir(out)


def build(source: Path, out: Path, command: str = DEFAULT_COMMAND) -> list[Path]:
    """Build twice from copies of ``source``; copy the files to ``out`` only when both builds are identical."""
    with tempfile.TemporaryDirectory(prefix="reproducible-build-") as work:
        results = []
        for label in ("first", "second"):
            tree, built = Path(work, label, "source"), Path(work, label, "out")
            shutil.copytree(source, tree, symlinks=True)
            built.mkdir(parents=True)
            _run(tree, built, command)
            results.append(built)
        first = {p.name: _sha256(p) for p in sorted(results[0].iterdir()) if p.is_file()}
        second = {p.name: _sha256(p) for p in sorted(results[1].iterdir()) if p.is_file()}
        if not first:
            raise NotReproducible("the build produced no files")
        if first != second:
            differing = sorted(name for name in first.keys() | second.keys() if first.get(name) != second.get(name))
            raise NotReproducible(f"two builds of one tree differ: {', '.join(differing)}")
        out.mkdir(parents=True, exist_ok=True)
        return [Path(shutil.copy2(results[0] / name, out / name)) for name in first]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reproducible-build")
    sub = parser.add_subparsers(dest="action", required=True)
    norm = sub.add_parser("normalize")
    norm.add_argument("paths", nargs="+", type=Path)
    built = sub.add_parser("build")
    built.add_argument("--source", type=Path, default=Path("."))
    built.add_argument("--out", type=Path, required=True)
    built.add_argument("--command", default=DEFAULT_COMMAND)
    args = parser.parse_args(argv)
    if args.action == "normalize":
        for path in args.paths:
            normalize_sdist(path)
        return 0
    try:
        files = build(args.source, args.out, args.command)
    except NotReproducible as problem:
        print(f"reproducible-build: REFUSED NOT_REPRODUCIBLE: {problem}", file=sys.stderr)
        return 1
    for file in files:
        print(f"{_sha256(file)}  {file.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
