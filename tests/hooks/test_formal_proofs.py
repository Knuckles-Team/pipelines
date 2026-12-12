"""formal-proofs: the pin gates every run; an absent toolchain is provisioned or refused.

The model-side coverage (the four theorems, the differential oracle) lives in
``tests/formal/``; these tests plant the gate's own refusals and its
provision decision tree without a real prover toolchain: a fake elan home
carries fake executables, so the committed suite never provisions for real,
and every provisioning code path (download, installer run, toolchain
install, version discovery) runs for real against them.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipelines_hooks.formal import provision
from pipelines_hooks.formal.proofs import PROOFS
from pipelines_hooks.formal.registry import SCHEMA_VERSION, VERDICT_CLEAN, content_hash
from pipelines_hooks.formal.toolchain import Pin, canonical_libraries, sha256_text
from tests.hooks.conftest import Repo

RELEASE = "leanprover/lean4:v4.37.0-rc2"
VERSION = "4.37.0-rc2"

#: The fake elan installer: it materialises the fake elan under ``ELAN_HOME``.
_INSTALLER = """\
#!/bin/sh
mkdir -p "$ELAN_HOME/bin"
cat > "$ELAN_HOME/bin/elan" <<'ELAN'
#!/bin/sh
echo "elan $*" >> "$ELAN_HOME/calls.log"
if [ "$1" = toolchain ] && [ "$2" = install ]; then
  bin="$ELAN_HOME/toolchains/pinned/bin"
  mkdir -p "$bin"
  printf '%s\\n' '#!/bin/sh' 'echo "Lean (version VERSION, commit 00000000000000000000000000000000)"' > "$bin/lean"
  printf '%s\\n' '#!/bin/sh' 'exit 0' > "$bin/lake"
  chmod +x "$bin/lean" "$bin/lake"
fi
ELAN
chmod +x "$ELAN_HOME/bin/elan"
"""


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


def _isolated_homes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point every elan home at an empty directory; return the install target.

    With ``FORMAL_ELAN_HOME`` first and the other homes empty, discovery
    finds no elan and no toolchain, so the gate must provision.
    """
    homes = tmp_path / "elan-home"
    for name, path in (
        ("FORMAL_ELAN_HOME", homes),
        ("XDG_DATA_HOME", tmp_path / "xdg"),
        ("HOME", tmp_path / "home"),
    ):
        monkeypatch.setenv(name, str(path))
        path.mkdir(parents=True, exist_ok=True)
    monkeypatch.delenv("ELAN_HOME", raising=False)
    return homes


def _plant_provisioning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, reachable: bool) -> None:
    """Stand in for the installer download: a fake installer, or an unreachable source."""
    installer = tmp_path / "elan-init.sh"
    installer.write_text(_INSTALLER.replace("VERSION", VERSION), encoding="utf-8")
    installer.chmod(0o755)
    monkeypatch.setattr(
        provision,
        "BOOTSTRAP_URL",
        f"file://{installer}" if reachable else f"file://{tmp_path / 'absent' / 'elan-init.sh'}",
    )


def _plant_models(repo: Repo) -> None:
    """Plant every declared model and bound-code file so the check path can complete."""
    for unit in PROOFS:
        repo.write(unit.model, f'-- planted model\ntheoremName : String := "{unit.theorem}"\n')
        for bound in unit.bound_code:
            repo.write(bound, "# planted bound code\n")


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


def test_an_absent_toolchain_is_provisioned_then_checked(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gate provisions the pinned release when it is absent, then checks every touched model.

    The run carries ``CI`` unset: the provision-or-check decision is the same
    locally as in CI, and the gate never passes by absence.
    """
    _pin_text(repo, release_digest=sha256_text(RELEASE))
    _plant_models(repo)
    homes = _isolated_homes(tmp_path, monkeypatch)
    _plant_provisioning(tmp_path, monkeypatch, reachable=True)
    monkeypatch.delenv("CI")
    assert repo.run("formal-proofs") == 0
    out = capsys.readouterr().out
    assert "4 proof(s) re-checked" in out
    calls = (homes / "calls.log").read_text(encoding="utf-8")
    assert f"toolchain install {RELEASE}" in calls
    assert (repo.root / "formal" / "proof-registry.json").is_file()


def test_a_failed_provisioning_refuses_with_its_reason(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Provisioning that cannot complete refuses by name; the gate never exits zero."""
    _pin_text(repo, release_digest=sha256_text(RELEASE))
    _isolated_homes(tmp_path, monkeypatch)
    _plant_provisioning(tmp_path, monkeypatch, reachable=False)
    assert repo.run("formal-proofs") == 1
    out = capsys.readouterr().out
    assert provision.PROVISION_FAILED in out
    assert "could not be downloaded" in out
    assert not (tmp_path / "elan-home" / "toolchains").exists()
