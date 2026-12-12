"""Shared support for the formal tests: the pinned toolchain and the model runner.

Every model check here runs under the repository's pinned prover toolchain
(``formal/toolchain.toml``, verified before any build) through the formal
mechanism's runners (:mod:`pipelines_hooks.formal.gate`) — the mechanism owns
the toolchain call, so the tests add no second spawn path. A test whose Lean
half cannot run reports skipped by name; the Python halves run everywhere.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from pipelines_hooks.formal.gate import build_library, run_lean
from pipelines_hooks.formal.toolchain import PinError, find_toolchain, load_pin

#: The repository the formal tests serve.
REPO_ROOT = Path(__file__).resolve().parents[2]

_BUILT = False


def toolchain_bin() -> Path | None:
    """The pinned toolchain's bin directory, or None when the toolchain is absent or drifted."""
    try:
        pin = load_pin(REPO_ROOT)
    except PinError:
        return None
    return find_toolchain(pin)


def require_toolchain() -> Path:
    """The pinned toolchain's bin directory, or a named skip when it is not installed."""
    toolchain = toolchain_bin()
    if toolchain is None:
        pytest.skip(
            "the pinned Lean toolchain is not installed: the model halves of the "
            "formal tests need it (scripts/formal_setup.py --install)"
        )
    return toolchain


def _ensure_library(toolchain: Path) -> None:
    """Build the SpecFormal library once per process, as the formal-proofs gate does."""
    global _BUILT
    if _BUILT:
        return
    result = build_library(REPO_ROOT, toolchain, 900)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"the SpecFormal library build failed: {detail[-500:]}")
    _BUILT = True


def run_model_file(model_rel: str, *, timeout: int = 900) -> str:
    """Run one model file of the project under the pinned toolchain; return its stdout."""
    toolchain = require_toolchain()
    _ensure_library(toolchain)
    result = run_lean(REPO_ROOT, toolchain, model_rel, timeout)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"the model check failed: {detail[-500:]}")
    return result.stdout


def run_model_source(source: str, *, timeout: int = 900) -> str:
    """Run one ad-hoc Lean source under the pinned toolchain; return its stdout."""
    toolchain = require_toolchain()
    _ensure_library(toolchain)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "model.lean"
        path.write_text(source, encoding="utf-8")
        result = run_lean(REPO_ROOT, toolchain, str(path), timeout)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"the model check failed: {detail[-500:]}")
    return result.stdout


def battery_lines(stdout: str) -> list[list[str]]:
    """A model battery's stdout as tab-separated rows, one per checked line."""
    return [line.split("\t") for line in stdout.strip().splitlines() if line.strip()]
