"""``pipelines-connector release-check``: the connector's own checks before its release (PIPE-RELEASE-R019.10).

The connector SDK knows which tool shows a secret without a question. This command runs
``scion-connector check`` and then ``connector-release-pack`` from the locked environment of
the connector. It is red when one of them is red, is missing or does not finish, and when the
SDK is older than the first one with these checks. A check that did not run has not passed.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from packaging.version import InvalidVersion, Version

from pipelines_hooks.core.distributions import SDK, distribution

#: The first SDK whose release pack refuses a secret in an answer.
OLDEST_SDK = Version("0.18.0")
#: The pack writes files into the tree, so the check of the tree goes first.
COMMANDS = (("scion-connector", "check"), ("connector-release-pack",))
TIMEOUT_SECONDS = 2400
_READ_VERSION = "import importlib.metadata as m, json, sys; print(json.dumps(m.version(sys.argv[1])))"


def _sdk_fault(python: Path) -> str:
    """Why the SDK of the environment does not fit; empty when it does."""
    name = distribution(SDK)
    command = [str(python), "-I", "-c", _READ_VERSION, name]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)
        found = Version(json.loads(done.stdout)) if done.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, InvalidVersion):
        found = None
    if found is None:
        return f"RELEASE_CHECK_MISSING: {name} is not in the environment of the connector"
    if found < OLDEST_SDK:
        return f"RELEASE_SDK_TOO_OLD: {name} {found} is older than {OLDEST_SDK}; rebuild the connector first"
    return ""


def release_fault(root: Path) -> str:
    """The first reason that stops the release of the connector in ``root``; empty when none does."""
    folder = root / ".venv" / "bin"
    if fault := _sdk_fault(folder / "python"):
        return fault
    for name, *arguments in COMMANDS:
        program = folder / name
        if not program.is_file():
            return f"RELEASE_CHECK_MISSING: {name} is not in the environment of the connector"
        try:
            code = subprocess.run([str(program), *arguments, "."], cwd=root, timeout=TIMEOUT_SECONDS, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            return f"RELEASE_CHECK_FAILED: {name} did not finish: {type(exc).__name__}"
        if code.returncode != 0:
            return f"RELEASE_CHECK_FAILED: {name} ended with status {code.returncode}"
    return ""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipelines-connector release-check", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="the connector repository")
    args = parser.parse_args(argv)
    if fault := release_fault(args.root.resolve()):
        print(f"::error::{fault}", file=sys.stderr)
        return 1
    print("the connector may be released")
    return 0
