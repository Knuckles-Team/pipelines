"""Print the release files that the package index does not serve yet, one per line (PIPE-RELEASE-R018.6).

Usage: pending_files.py <version> <file> [<file> ...]

A file the index serves with the same SHA-256 is left out, so a repeated publish completes an upload that
stopped halfway. A file the index serves with other bytes stops the release: the index never replaces a file.
The project name is read from ``pyproject.toml`` in the working directory.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path


def served(name: str, version: str) -> dict[str, str]:
    """File name to SHA-256 of one version on the index; empty when the index has no such version."""
    project = re.sub(r"[-_.]+", "-", name).lower()
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{project}/{version}/json", timeout=60) as response:  # noqa: S310 - fixed https host
            document = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise
    return {item["filename"]: item["digests"]["sha256"] for item in document["urls"]}


def pending(files: list[Path], index: dict[str, str]) -> list[Path]:
    """The files still to upload; ValueError when the index holds other bytes under one of the names."""
    left = []
    for path in files:
        known = index.get(path.name)
        if known is None:
            left.append(path)
        elif known != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f"the index already serves {path.name} with other bytes; release a new version")
        else:
            print(f"already on the index with the same bytes: {path.name}", file=sys.stderr)
    return left


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: pending_files.py <version> <file> [<file> ...]", file=sys.stderr)
        return 2
    name = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]["name"]
    try:
        for path in pending([Path(item) for item in argv[1:]], served(name, argv[0])):
            print(path)
    except (OSError, ValueError) as error:
        print(f"::error::cannot tell which files to upload: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
