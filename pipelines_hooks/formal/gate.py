"""formal-proofs: the touched-proof gate.

Re-checks exactly the proofs whose model files or bound code changed, under the
pinned prover toolchain (PIPE-CONNSPEC-R191; the gate design of
MEDULLA-FORMAL-VERIFICATION-R001.1/R001.2, which every repository reuses):

* the pin file is read and verified before any build; a drifted or absent pin
  refuses with ``FORMAL_TOOLCHAIN_MISMATCH``; an absent pinned toolchain is
  provisioned by the mechanism (``formal/provision.py``), and a
  provisioning that cannot complete refuses with ``FORMAL_PROVISION_FAILED``
  — the gate never passes by absence and never exits zero without checking;
* the touch set is the declared proof units whose content hash — model file
  plus bound code — differs from the recorded verdict in the proof registry,
  or that have no record; an empty touch set makes no check call;
* every touched model must check clean under the pinned toolchain, and the
  model must declare the theorem its row names; a failed check refuses with
  ``FORMAL_CHECK_FAILED``;
* the registry records one verdict per checked unit; untouched units keep
  their recorded verdict. The gate never keeps a second proof list.

The gate is the pre-push hook ``formal-proofs`` and the reusable workflow
``formal_proofs.yml``; CI runs it with ``--no-write``.
"""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import sanitized_env
from pipelines_hooks.formal.proofs import PROOFS, ProofUnit
from pipelines_hooks.formal.registry import (
    REGISTRY_FILE,
    SCHEMA_VERSION,
    VERDICT_CLEAN,
    content_hash,
    is_current,
    load_registry,
    record_for,
    save_registry,
)
from pipelines_hooks.formal.provision import PROVISION_FAILED, ProvisionError, ensure_pin
from pipelines_hooks.formal.toolchain import PinError

#: One model check stays at or below this many seconds of wall clock.
CHECK_TIMEOUT_S = 900

_CHECK_FAILED = "FORMAL_CHECK_FAILED"


def _run(command: list[str], cwd: Path, env: dict[str, str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=timeout, check=False)


def toolchain_env(toolchain_bin: Path) -> dict[str, str]:
    """The sanitized environment with the pinned toolchain's bin first on PATH.

    The formal mechanism owns the toolchain call: the runners below are the
    only places the package spawns the prover, so the gate, the setup
    script's verification and the bound tests all run the checker through
    one verified pin.
    """
    env = sanitized_env()
    env["PATH"] = f"{toolchain_bin}{os.pathsep}{env.get('PATH', '')}"
    return env


def build_library(root: Path, toolchain_bin: Path, timeout: int) -> subprocess.CompletedProcess[str]:
    """Build the project's Lean library under the pinned toolchain."""
    return _run(["lake", "build", "SpecFormal"], root / "formal", toolchain_env(toolchain_bin), timeout)


def run_lean(root: Path, toolchain_bin: Path, source: str, timeout: int) -> subprocess.CompletedProcess[str]:
    """Run one Lean source under the pinned toolchain (``lake env lean``)."""
    return _run(["lake", "env", "lean", source], root / "formal", toolchain_env(toolchain_bin), timeout)


def _check(root: Path, unit: ProofUnit, toolchain_bin: Path, timeout: int) -> str | None:
    """Check one touched proof; ``None`` on success, a refusal reason on failure."""
    model = root / unit.model
    if not model.is_file():
        return f"{unit.model}: the declared model is absent"
    declared = f'theoremName : String := "{unit.theorem}"'
    if declared not in model.read_text(encoding="utf-8"):
        return f"{unit.model}: does not declare the bound theorem {unit.theorem}"
    for bound in unit.bound_code:
        if not (root / bound).is_file():
            return f"{bound}: bound code of {unit.model} is absent"
    formal_dir = root / "formal"
    try:
        model_rel = model.relative_to(formal_dir)
    except ValueError:
        return f"{unit.model}: the model is outside the formal/ project"
    try:
        result = run_lean(root, toolchain_bin, str(model_rel), timeout)
    except subprocess.TimeoutExpired:
        return f"{unit.model}: the check exceeded {timeout}s"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"{unit.model}: the check could not run ({exc})"
    if result.returncode != 0:
        lines = [line for line in (result.stderr or result.stdout).strip().splitlines() if line.strip()]
        errors = [line for line in lines if "error" in line.lower()]
        detail = (errors[-1] if errors else lines[-1] if lines else "the check failed")[:300]
        return f"{unit.model}: {detail}"
    return None


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="formal-proofs", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--no-write", action="store_true", help="check without recording (CI)")
    parser.add_argument("--timeout", type=int, default=CHECK_TIMEOUT_S, help="per-check wall clock budget")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    arguments = _parse_args(argv)
    root = arguments.root
    try:
        pin, toolchain_bin = ensure_pin(root)
    except ProvisionError as exc:
        # Provisioning could not complete: a named refusal, never a skip and
        # never a silent pass. The gate exits one with the reason on screen.
        print(f"{PROVISION_FAILED}: {exc.reason}")
        return 1
    except PinError as exc:
        print(f"{exc.code}: {exc.reason}")
        return 1
    registry = load_registry(root)
    touched = [unit for unit in PROOFS if _touched(root, registry, unit, pin.digest)]
    if not touched:
        print(f"formal-proofs: OK — no proof touched ({len(PROOFS)} registered)")
        return 0
    try:
        build = build_library(root, toolchain_bin, arguments.timeout)
    except (OSError, subprocess.SubprocessError, subprocess.TimeoutExpired) as exc:
        print(f"{_CHECK_FAILED}: the library build could not run ({exc})")
        return 1
    if build.returncode != 0:
        print(f"{_CHECK_FAILED}: the library build failed: {(build.stderr or build.stdout).strip()[-300:]}")
        return 1
    proofs = registry.setdefault("proofs", {})
    checked = 0
    for unit in touched:
        reason = _check(root, unit, toolchain_bin, arguments.timeout)
        if reason is not None:
            print(f"{_CHECK_FAILED}: {reason}")
            return 1
        proofs[unit.model] = {
            "theorem": unit.theorem,
            "content_hash": content_hash(root, unit),
            "toolchain_digest": pin.digest,
            "verdict": VERDICT_CLEAN,
        }
        checked += 1
        print(f"formal-proofs: {unit.theorem} checks clean")
    registry["schema"] = SCHEMA_VERSION
    registry["toolchain"] = {"release": pin.release, "digest": pin.digest}
    if not arguments.no_write:
        try:
            save_registry(root, registry)
        except (OSError, ValueError) as exc:
            raise CannotRun(f"formal-proofs: could not write {REGISTRY_FILE} ({exc})") from exc
    print(f"formal-proofs: OK — {checked} proof(s) re-checked, {len(PROOFS)} registered")
    return 0


def _touched(root: Path, registry: dict, unit: ProofUnit, toolchain_digest: str) -> bool:
    """One unit is touched when its record is not current (the gate's touch set)."""
    record = record_for(registry, unit.theorem)
    if record is None:
        return True
    return not is_current(record, content_hash(root, unit), toolchain_digest)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main([]))
