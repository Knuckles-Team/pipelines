#!/usr/bin/env python3
"""Establish or verify the pinned prover toolchain for the formal proofs.

This is the explicit "establish the toolchain" path the ``formal-proofs``
gate names as its remedy. It is a thin command line over the provisioning
mechanism (:mod:`pipelines_hooks.formal.provision`): the pin is read and its
digests verified, an absent pinned release is provisioned from the pin's
per-platform archives — every archive is downloaded and its sha256 verified
before anything is executed or extracted — and the result is verified before
anything builds. The install never widens the pin; it establishes exactly the
declared release.

Refusals, by name:

* ``FORMAL_TOOLCHAIN_MISMATCH`` — the pin file is absent, malformed, a
  declared digest does not match its declared content, a downloaded archive's
  bytes do not match its pinned digest, or the installed toolchain is not the
  pinned release.
* ``FORMAL_PROVISION_FAILED`` — a provisioning step cannot complete.

Exit status: 0 when the pinned toolchain is present and verified, 1 on any
refusal. The refusal codes belong to the one taxonomy.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running from a source checkout without installation.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipelines_hooks.formal.provision import PROVISION_FAILED, ProvisionError, ensure_pin  # noqa: E402
from pipelines_hooks.formal.toolchain import PinError  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="formal_setup", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--install", action="store_true", help="provision the pinned release when absent (the default)")
    arguments = parser.parse_args(argv)
    root = arguments.root.resolve()
    try:
        pin, toolchain = ensure_pin(root)
    except PinError as exc:
        print(f"{exc.code}: {exc.reason}", file=sys.stderr)
        return 1
    except ProvisionError as exc:
        print(f"{PROVISION_FAILED}: {exc.reason}", file=sys.stderr)
        return 1
    print(f"formal: pinned toolchain {pin.release} verified at {toolchain}")
    print(f"formal: toolchain digest {pin.digest}")
    print(f"formal: library cache digest {pin.libraries_digest} ({len(pin.libraries)} entr(ies))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
