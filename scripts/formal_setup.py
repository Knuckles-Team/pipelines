#!/usr/bin/env python3
"""Set up and verify the pinned prover toolchain for the formal proofs.

This is the explicit "establish the toolchain" path the ``formal-proofs`` gate
names as its remedy. It reads the pin (``formal/toolchain.toml``) and refuses,
by name and before any build, an unpinned, drifted or missing toolchain:

* ``FORMAL_TOOLCHAIN_MISMATCH`` — the pin file is absent, malformed, or its
  declared digest does not match the declared release; or an installed
  toolchain is not the pinned release.
* ``FORMAL_TOOLCHAIN_MISSING`` — no lean toolchain is installed.

By default it only verifies. With ``--install`` it installs the pinned release
through ``elan`` (when elan is reachable) and re-verifies; the install never
widens the pin, it establishes exactly the declared release.

Exit status: 0 when the pinned toolchain is present and verified, 1 on any
refusal. The refusal codes belong to the one taxonomy.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Allow running from a source checkout without installation.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipelines_hooks.formal.toolchain import (  # noqa: E402
    TOOLCHAIN_MISSING,
    TOOLCHAIN_MISMATCH,
    Pin,
    PinError,
    find_toolchain,
    installed_toolchains,
    load_pin,
)


def _elan_bin() -> Path | None:
    """The elan executable, from ``FORMAL_ELAN_HOME``/``ELAN_HOME`` or PATH."""
    for name in ("FORMAL_ELAN_HOME", "ELAN_HOME"):
        value = os.environ.get(name, "").strip()
        if value:
            candidate = Path(value) / "bin" / "elan"
            if candidate.is_file():
                return candidate
    found = shutil.which("elan")
    return Path(found) if found else None


def _elan_home() -> Path | None:
    for name in ("FORMAL_ELAN_HOME", "ELAN_HOME"):
        value = os.environ.get(name, "").strip()
        if value:
            return Path(value)
    return None


def _install(pin: Pin) -> None:
    """Install exactly the pinned release through elan; never widens the pin."""
    elan = _elan_bin()
    if elan is None:
        raise PinError(
            TOOLCHAIN_MISSING,
            f"elan is not reachable to install {pin.release}; install elan or set FORMAL_ELAN_HOME",
        )
    env = dict(os.environ)
    home = _elan_home()
    if home is not None:
        env["ELAN_HOME"] = str(home)
    result = subprocess.run(
        [str(elan), "toolchain", "install", pin.release],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise PinError(
            TOOLCHAIN_MISSING,
            f"elan could not install {pin.release}: {(result.stderr or result.stdout).strip()[-300:]}",
        )


def _verify(root: Path, install: bool) -> tuple[Pin, str]:
    pin = load_pin(root)  # refuses an absent, malformed or drifted pin
    if install and find_toolchain(pin) is None:
        _install(pin)
    toolchain = find_toolchain(pin)
    if toolchain is not None:
        return pin, str(toolchain)
    installed = installed_toolchains()
    if installed:
        seen = ", ".join(sorted({version for _, version in installed}))
        raise PinError(
            TOOLCHAIN_MISMATCH,
            f"the installed toolchain is not the pinned {pin.release} (installed: {seen})",
        )
    raise PinError(
        TOOLCHAIN_MISSING,
        f"no {pin.release} toolchain is installed; run with --install or install elan",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="formal_setup", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--install", action="store_true", help="install the pinned release via elan if absent")
    arguments = parser.parse_args(argv)
    root = arguments.root.resolve()
    try:
        pin, toolchain = _verify(root, arguments.install)
    except PinError as exc:
        print(f"{exc.code}: {exc.reason}", file=sys.stderr)
        return 1
    print(f"formal: pinned toolchain {pin.release} verified at {toolchain}")
    print(f"formal: toolchain digest {pin.digest}")
    print(f"formal: library cache digest {pin.libraries_digest} ({len(pin.libraries)} entr(ies))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
