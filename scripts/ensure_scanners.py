"""Ensure the pinned native scanners the scanner-marked suite tests run resolve (PIPE-GATES-R136).

The pre-push setup hook runs this. A scanner that resolves from any of the
repository's install locations — a previous ``scripts/bootstrap.sh --scanners``,
a package manager, an operator export — is left alone; the missing ones are
installed by ``scripts/install_scanners.sh`` into the state root that the
suite's ``pinned_scanners`` fixture bridges onto PATH. A host whose toolchain
cannot build them (no cargo) fails here, naming the remedy, instead of letting
the suite skip or hide the gap.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.tools import PINNED_VERSIONS, resolve

SCANNER_ROOT = Path.home() / ".local" / "share" / "pipelines-scanners"


def main() -> int:
    missing: list[str] = []
    for tool in sorted(PINNED_VERSIONS):
        try:
            resolve(tool)
        except CannotRun:
            missing.append(tool)
    if not missing:
        print("ensure_scanners: every pinned scanner resolves (" + ", ".join(sorted(PINNED_VERSIONS)) + ")")
        return 0
    print("ensure_scanners: installing the missing scanners: " + ", ".join(missing), file=sys.stderr)
    result = subprocess.run(
        ["bash", str(Path(__file__).resolve().parent / "install_scanners.sh"), str(SCANNER_ROOT), *missing]
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
