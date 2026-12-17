"""connector-version: the version lives in ``pyproject.toml`` alone; this command reads and bumps it.

    pipelines-connector version [--root R] read
    pipelines-connector version [--root R] bump {major,minor,patch}
    pipelines-connector version [--root R] set X.Y.Z

``autoversioner`` finds every place that carries the version (the project table, the lock file, the image pin) and
changes them together. Every other consumer reads package metadata (``importlib.metadata.version``).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from autoversioner import AutoversionerError, Version, apply, detect, plan

from pipelines_hooks.core.errors import CannotRun

_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def read_version(root: Path) -> str:
    try:
        return detect(root).version
    except AutoversionerError as error:
        raise CannotRun(f"{error.code}: {error}") from error


def write_version(root: Path, version: str) -> str:
    """Set the version everywhere it is carried; returns the previous version."""
    try:
        change = plan(root, version, repair=True)
        apply(change, allow_dirty=True)
    except AutoversionerError as error:
        raise CannotRun(f"{error.code}: {error}") from error
    return change.old


def bumped(version: str, part: str) -> str:
    try:
        return str(Version.parse(version).bump(part))
    except AutoversionerError as error:
        raise CannotRun(f"{error.code}: {error}") from error


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="connector-version", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("read")
    bump = sub.add_parser("bump")
    bump.add_argument("part", choices=("major", "minor", "patch"))
    setter = sub.add_parser("set")
    setter.add_argument("version")
    args = parser.parse_args(argv)
    root = args.root
    if args.command == "read":
        print(read_version(root))
        return 0
    new = bumped(read_version(root), args.part) if args.command == "bump" else str(args.version)
    if not _VERSION.match(new):
        raise CannotRun(f"version {new!r} is not MAJOR.MINOR.PATCH")
    old = write_version(root, new)
    print(f"{old} -> {new}")
    return 0
