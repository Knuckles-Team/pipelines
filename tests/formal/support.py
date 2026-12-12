"""Shared support for the formal tests: the pinned toolchain and the model runner.

Every model check here runs under the repository's pinned prover toolchain
(``formal/toolchain.toml``, verified before any build). A test whose Lean half
cannot run reports skipped by name; the Python halves run everywhere.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import pytest

from pipelines_hooks.formal.toolchain import PinError, find_toolchain, load_pin

#: The repository the formal tests serve.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: The Lean project: models, lakefile and pin live here.
FORMAL_DIR = REPO_ROOT / "formal"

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


def _env(toolchain: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = f"{toolchain}{os.pathsep}{env.get('PATH', '')}"
    return env


def _ensure_library(toolchain: Path) -> None:
    """Build the SpecFormal library once per process, as the formal-proofs gate does."""
    global _BUILT
    if _BUILT:
        return
    result = subprocess.run(
        ["lake", "build", "SpecFormal"],
        cwd=str(FORMAL_DIR),
        env=_env(toolchain),
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"the SpecFormal library build failed: {detail[-500:]}")
    _BUILT = True


def run_model_file(model_rel: str, *, timeout: int = 900) -> str:
    """Run one model file of the project under the pinned toolchain; return its stdout."""
    toolchain = require_toolchain()
    _ensure_library(toolchain)
    result = subprocess.run(
        ["lake", "env", "lean", model_rel],
        cwd=str(FORMAL_DIR),
        env=_env(toolchain),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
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
        result = subprocess.run(
            ["lake", "env", "lean", str(path)],
            cwd=str(FORMAL_DIR),
            env=_env(toolchain),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"the model check failed: {detail[-500:]}")
    return result.stdout


def battery_lines(stdout: str) -> list[list[str]]:
    """A model battery's stdout as tab-separated rows, one per checked line."""
    return [line.split("\t") for line in stdout.strip().splitlines() if line.strip()]
