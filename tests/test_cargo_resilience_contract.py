"""Contract tests for cargo download resilience on every reusable Rust-running surface.

Each reusable workflow that downloads or builds crates sets the same cargo environment (a
retrying download with a two-minute timeout over the sparse index) and restores the same
registry and git caches keyed on the caller's lockfile, so a stalled crates.io download
cannot fail a gate. The light-gates workflow carries the pattern; these are the surfaces
that run cargo through a gate script or a cargo-deny audit, whose subprocesses inherit the
workflow environment.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"

#: Each reusable workflow that runs cargo, and the jobs whose steps download or build crates.
RUST_SURFACES = {
    "build-gate.yml": ("build-gate",),
    "gates_pipeline.yml": ("rust-units", "per-unit"),
    "main_pipeline.yml": ("supply-chain",),
    "nightly-conformance.yml": ("conformance",),
    "required-runtime.yml": ("required-runtime",),
}

CARGO_ENV = {
    "CARGO_NET_RETRY": "10",
    "CARGO_HTTP_TIMEOUT": "120",
    "CARGO_REGISTRIES_CRATES_IO_PROTOCOL": "sparse",
}

CACHE_STEP = "Restore the cargo registry and git caches"
CACHE_PATHS = ("~/.cargo/registry/index", "~/.cargo/registry/cache", "~/.cargo/git/db")
CACHE_KEY = "cargo-registry-${{ runner.os }}-${{ hashFiles('Cargo.lock') }}"
CACHE_RESTORE_PREFIX = "cargo-registry-${{ runner.os }}-"


def _workflow(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(RUST_SURFACES))
def test_every_rust_surface_sets_the_cargo_download_environment(name: str) -> None:
    """The workflow-level environment reaches every cargo call, including the gate scripts' subprocesses."""
    assert _workflow(name)["env"] == CARGO_ENV


@pytest.mark.parametrize("name", sorted(RUST_SURFACES))
def test_every_rust_job_restores_the_lockfile_keyed_cargo_caches(name: str) -> None:
    for job_name in RUST_SURFACES[name]:
        steps = _workflow(name)["jobs"][job_name]["steps"]
        restore = next(step for step in steps if step.get("name") == CACHE_STEP)
        assert str(restore["uses"]).startswith("actions/cache@")
        with_ = restore["with"]
        assert [line.strip() for line in with_["path"].splitlines()] == list(CACHE_PATHS)
        assert with_["key"] == CACHE_KEY
        assert with_["restore-keys"].strip() == CACHE_RESTORE_PREFIX
        # The key reads the caller's lockfile, so the restore follows the checkout.
        checkout = next(i for i, step in enumerate(steps) if str(step.get("uses", "")).startswith("actions/checkout@"))
        assert checkout < next(i for i, step in enumerate(steps) if step.get("name") == CACHE_STEP)


def test_the_main_pipeline_cargo_cache_runs_only_for_a_rust_caller() -> None:
    """The supply-chain job runs cargo-deny only for a Rust caller, so the cache carries the same condition."""
    steps = _workflow("main_pipeline.yml")["jobs"]["supply-chain"]["steps"]
    restore = next(step for step in steps if step.get("name") == CACHE_STEP)
    assert restore["if"] == "inputs.rust"
