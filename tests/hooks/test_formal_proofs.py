"""formal-proofs: the pin is verified before any build, and an untouched registry needs no check.

The model-side coverage (the four theorems, the differential oracle) lives in
``tests/formal/``; these tests plant the gate's own refusals and pin its
decision tree without a prover toolchain.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipelines_hooks.formal.proofs import PROOFS
from pipelines_hooks.formal.registry import SCHEMA_VERSION, VERDICT_CLEAN, content_hash
from pipelines_hooks.formal.toolchain import Pin, canonical_libraries, sha256_text
from tests.hooks.conftest import Repo

RELEASE = "leanprover/lean4:v4.37.0-rc2"


def _libraries_digest() -> str:
    """The digest of the fixture's empty library cache, under the pin's own scheme."""
    return sha256_text(canonical_libraries([]))


def _pin_text(repo: Repo, *, release_digest: str) -> None:
    """Write a pin file declaring RELEASE with the given (possibly drifted) toolchain digest."""
    (repo.root / "formal").mkdir(parents=True, exist_ok=True)
    (repo.root / "formal" / "toolchain.toml").write_text(
        f'[toolchain]\nrelease = "{RELEASE}"\ndigest = "{release_digest}"\n\n'
        f'[libraries]\nentries = []\ndigest = "{_libraries_digest()}"\n',
        encoding="utf-8",
    )


def test_a_drifted_pin_refuses_the_run_before_any_build(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    """A pin whose release does not match its digest refuses with its code, never a verdict."""
    _pin_text(repo, release_digest="0" * 64)
    assert repo.run("formal-proofs") == 1
    assert "FORMAL_TOOLCHAIN_MISMATCH" in capsys.readouterr().out


def test_an_untouched_registry_makes_no_check_call(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every unit's record current against the fixture content: the gate reports no touched proof.

    The toolchain is faked only so the pin resolves on any host; with an empty
    touch set the gate makes no check call at all.
    """
    digest = sha256_text(RELEASE)
    _pin_text(repo, release_digest=digest)
    registry = {
        "schema": SCHEMA_VERSION,
        "toolchain": {"release": RELEASE, "digest": digest},
        "proofs": {
            unit.model: {
                "theorem": unit.theorem,
                "content_hash": content_hash(repo.root, unit),
                "toolchain_digest": digest,
                "verdict": VERDICT_CLEAN,
            }
            for unit in PROOFS
        },
    }
    (repo.root / "formal" / "proof-registry.json").write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    pin = Pin(release=RELEASE, digest=digest, libraries=(), libraries_digest=_libraries_digest())
    monkeypatch.setattr(
        "pipelines_hooks.formal.toolchain.installed_toolchains", lambda: [(Path("/unused-toolchain/bin"), pin.version)]
    )
    assert repo.run("formal-proofs") == 0
    assert "no proof touched" in capsys.readouterr().out


def test_an_absent_toolchain_fails_closed_in_ci(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    """A valid pin with no prover installed is an environment fact the CI never passes over."""
    _pin_text(repo, release_digest=sha256_text(RELEASE))
    monkeypatch.setattr("pipelines_hooks.formal.toolchain.installed_toolchains", lambda: [])
    # The autouse fixture runs these tests with CI=true.
    assert repo.run("formal-proofs") == 2


def test_an_absent_toolchain_is_a_visible_skip_locally(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same absence is a named skip locally, with the remedy the gate prints."""
    _pin_text(repo, release_digest=sha256_text(RELEASE))
    monkeypatch.setattr("pipelines_hooks.formal.toolchain.installed_toolchains", lambda: [])
    monkeypatch.delenv("CI")
    assert repo.run("formal-proofs") == 0
    err = capsys.readouterr().err
    assert "SKIPPED (formal-proofs)" in err
    assert "scripts/formal_setup.py" in err
