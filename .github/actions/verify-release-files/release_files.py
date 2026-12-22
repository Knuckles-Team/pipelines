"""Hand the release files from the build job to later jobs by their digests (PIPE-RELEASE-R018.9).

Usage: release_files.py record | check

``record`` prints one JSON object, path to SHA-256, of the one wheel in ``dist`` and the one source
distribution in ``dist-sdist``. ``check`` compares the files in the working directory with the object in
``RELEASE_FILE_DIGESTS`` and exits 1 on any difference, a missing file or an extra one.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path


def digests(root: Path) -> dict[str, str]:
    """Path to SHA-256 of every file a release would upload; ValueError unless it is one of each kind."""
    wheels, sdists = sorted(root.glob("dist/*.whl")), sorted(root.glob("dist-sdist/*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError(f"expected one wheel and one source distribution, found {len(wheels)} and {len(sdists)}")
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in wheels + sdists
    }


def main(argv: list[str]) -> int:
    if argv not in (["record"], ["check"]):
        print("usage: release_files.py record | check", file=sys.stderr)
        return 2
    try:
        expected = os.environ.get("RELEASE_FILE_DIGESTS", "")
        if argv == ["check"] and not expected.strip():
            raise ValueError("the build job recorded no digests")
        if argv == ["check"] and not any(Path.cwd().glob("dist*/*")):
            raise ValueError("no files are stored for this release (expired or deleted); release a new version")
        found = digests(Path.cwd())
        if argv == ["check"] and json.loads(expected) != found:
            raise ValueError("the files differ from the digests of the build job")
    except (OSError, ValueError) as error:
        print(f"::error::release files refused: {error}", file=sys.stderr)
        return 1
    print(json.dumps(found, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
