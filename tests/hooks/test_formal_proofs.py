"""formal-proofs: the pin gates every run; an absent toolchain is provisioned from verified archives.

The model-side coverage (the four theorems, the differential oracle) lives in
``tests/formal/``; these tests plant the gate's own refusals and its
provision decision tree without a real prover toolchain: the pin declares
``file://`` sources carrying fake archives, so the committed suite never
provisions for real and never contacts a remote, and every provisioning
code path (download, digest verification, extraction, installer run,
toolchain link, version discovery) runs for real against them.
"""

from __future__ import annotations

import hashlib
import json
import tarfile
import zipfile
from pathlib import Path

import pytest

from pipelines_hooks.formal import provision
from pipelines_hooks.formal.proofs import PROOFS
from pipelines_hooks.formal.registry import SCHEMA_VERSION, VERDICT_CLEAN, content_hash
from pipelines_hooks.formal.toolchain import PLATFORMS, canonical_libraries, sha256_text
from tests.hooks.conftest import Repo

RELEASE = "leanprover/lean4:v4.37.0-rc2"
VERSION = "4.37.0-rc2"

#: The fake installer binary: it materialises the fake elan under ``ELAN_HOME``.
_FAKE_INIT = """\
#!/bin/sh
mkdir -p "$ELAN_HOME/bin" "$ELAN_HOME/toolchains"
cat > "$ELAN_HOME/bin/elan" <<'ELAN'
#!/bin/sh
echo "elan $*" >> "$ELAN_HOME/calls.log"
if [ "$1" = toolchain ] && [ "$2" = link ]; then
  linked=$(printf '%s' "$3" | sed 's|/|--|g; s|:|---|g')
  ln -s "$4" "$ELAN_HOME/toolchains/$linked"
fi
ELAN
chmod +x "$ELAN_HOME/bin/elan"
"""

#: The fake toolchain: a lean that reports the pinned version and a lake that passes.
_FAKE_LEAN = f'#!/bin/sh\necho "Lean (version {VERSION}, commit 00000000000000000000000000000000)"\n'
_FAKE_LAKE = "#!/bin/sh\nexit 0\n"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _plant_archives(tmp_path: Path) -> dict[str, tuple[Path, str]]:
    """The fake bootstrap and toolchain archives with their digests, keyed by role.

    The bootstrap is a tar.gz carrying the fake installer binary; the
    toolchain is a zip carrying a wrapped ``bin`` tree, the layout the real
    release archives use.
    """
    init = tmp_path / "src" / "elan-init"
    init.parent.mkdir(parents=True)
    init.write_text(_FAKE_INIT, encoding="utf-8")
    init.chmod(0o755)
    bootstrap = tmp_path / "elan-init.tar.gz"
    with tarfile.open(bootstrap, "w:gz") as bundle:
        bundle.add(init, arcname="elan-init")
    toolchain_src = tmp_path / "src" / "fake-toolchain" / "bin"
    toolchain_src.mkdir(parents=True)
    (toolchain_src / "lean").write_text(_FAKE_LEAN, encoding="utf-8")
    (toolchain_src / "lake").write_text(_FAKE_LAKE, encoding="utf-8")
    toolchain = tmp_path / "fake-toolchain.zip"
    with zipfile.ZipFile(toolchain, "w") as bundle:
        for path in sorted(toolchain_src.parent.rglob("*")):
            if path.is_file():
                bundle.write(path, arcname=str(path.relative_to(tmp_path / "src")))
    return {
        "bootstrap": (bootstrap, _sha256_file(bootstrap)),
        "toolchain": (toolchain, _sha256_file(toolchain)),
    }


def _libraries_digest() -> str:
    """The digest of the fixture's empty library cache, under the pin's own scheme."""
    return sha256_text(canonical_libraries([]))


def _pin_text(repo: Repo, *, release_digest: str, host: dict[str, tuple[str, str]]) -> None:
    """Write a pin file declaring RELEASE; ``host`` names this host's real archives.

    Every platform key is declared: the host's entries point at the fixture
    archives through ``file://`` sources, the others at absent files with
    well-formed digests (the mechanism reads only the host's entries).
    """
    key = provision.platform_key()
    lines = [
        "[toolchain]",
        f'release = "{RELEASE}"',
        f'digest = "{release_digest}"',
        "",
        "[platforms]",
    ]
    for platform in PLATFORMS:
        for role in ("bootstrap", "toolchain"):
            if platform == key and role in host:
                path, digest = host[role]
                url, archive = f"file://{path}", path.name
            else:
                archive = f"{platform}-{role}.tar.gz"
                url, digest = f"file://{repo.root}/absent/{archive}", "0" * 64
            lines += [
                "",
                f"[platforms.{platform}.{role}]",
                f'url = "{url}"',
                f'archive = "{archive}"',
                f'digest = "{digest}"',
            ]
    lines += ["", "[libraries]", "entries = []", f'digest = "{_libraries_digest()}"', ""]
    (repo.root / "formal").mkdir(parents=True, exist_ok=True)
    (repo.root / "formal" / "toolchain.toml").write_text("\n".join(lines), encoding="utf-8")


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


def _plant_models(repo: Repo) -> None:
    """Plant every declared model and bound-code file so the check path can complete."""
    for unit in PROOFS:
        repo.write(unit.model, f'-- planted model\ntheoremName : String := "{unit.theorem}"\n')
        for bound in unit.bound_code:
            repo.write(bound, "# planted bound code\n")


def test_a_drifted_pin_refuses_the_run_before_any_build(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    """A pin whose release does not match its digest refuses with its code, never a verdict."""
    _pin_text(repo, release_digest="0" * 64, host={})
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
    _pin_text(repo, release_digest=digest, host={})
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
    monkeypatch.setattr(
        "pipelines_hooks.formal.toolchain.installed_toolchains", lambda: [(Path("/unused-toolchain/bin"), VERSION)]
    )
    assert repo.run("formal-proofs") == 0
    assert "no proof touched" in capsys.readouterr().out


def test_an_absent_toolchain_is_provisioned_then_checked(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gate provisions the pinned release from the verified archives, then checks every touched model.

    The run carries ``CI`` unset: the provision-or-check decision is the same
    locally as in CI, and the gate never passes by absence.
    """
    _isolated_homes(tmp_path, monkeypatch)
    archives = _plant_archives(tmp_path)
    host = {role: (path, digest) for role, (path, digest) in archives.items()}
    _pin_text(repo, release_digest=sha256_text(RELEASE), host=host)
    _plant_models(repo)
    monkeypatch.delenv("CI")
    assert repo.run("formal-proofs") == 0
    out = capsys.readouterr().out
    assert "4 proof(s) re-checked" in out
    homes = tmp_path / "elan-home"
    calls = (homes / "calls.log").read_text(encoding="utf-8")
    assert f"toolchain link {RELEASE}" in calls
    assert (repo.root / "formal" / "proof-registry.json").is_file()


@pytest.mark.parametrize("wrong", ["bootstrap", "toolchain"])
def test_a_wrong_archive_digest_refuses_and_executes_nothing(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], wrong: str
) -> None:
    """An archive whose bytes do not match the pin refuses with FORMAL_TOOLCHAIN_MISMATCH.

    Both archives are verified before anything runs, so a mismatch in either
    refuses the run before the installer or the link executes: no elan, no
    toolchain registration and no installer call exist afterwards.
    """
    _isolated_homes(tmp_path, monkeypatch)
    archives = _plant_archives(tmp_path)
    host = {role: (path, "0" * 64 if role == wrong else digest) for role, (path, digest) in archives.items()}
    _pin_text(repo, release_digest=sha256_text(RELEASE), host=host)
    _plant_models(repo)
    assert repo.run("formal-proofs") == 1
    out = capsys.readouterr().out
    assert "FORMAL_TOOLCHAIN_MISMATCH" in out
    assert "does not match its pinned digest" in out
    homes = tmp_path / "elan-home"
    assert not (homes / "bin" / "elan").exists()
    assert not (homes / "toolchains").exists()
    assert not (homes / "calls.log").exists()


def test_a_failed_provisioning_refuses_with_its_reason(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Provisioning that cannot complete refuses by name; the gate never exits zero."""
    homes = _isolated_homes(tmp_path, monkeypatch)
    _pin_text(repo, release_digest=sha256_text(RELEASE), host={})
    assert repo.run("formal-proofs") == 1
    out = capsys.readouterr().out
    assert provision.PROVISION_FAILED in out
    assert "could not be downloaded" in out
    assert not (homes / "toolchains").exists()


def test_provisioning_is_idempotent(repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A second run finds the linked pinned toolchain and runs no installer again."""
    homes = _isolated_homes(tmp_path, monkeypatch)
    archives = _plant_archives(tmp_path)
    host = {role: (path, digest) for role, (path, digest) in archives.items()}
    _pin_text(repo, release_digest=sha256_text(RELEASE), host=host)
    pin, toolchain = provision.ensure_pin(repo.root)
    calls = (homes / "calls.log").read_text(encoding="utf-8")
    assert calls.count("toolchain link") == 1
    again, again_toolchain = provision.ensure_pin(repo.root)
    assert again.release == pin.release
    assert again_toolchain == toolchain
    assert (homes / "calls.log").read_text(encoding="utf-8").count("toolchain link") == 1


def test_an_unsupported_platform_refuses_with_its_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    """A host outside the pinned platform set refuses provisioning by reason."""
    monkeypatch.setattr(provision.host_platform, "system", lambda: "SunOS")
    monkeypatch.setattr(provision.host_platform, "machine", lambda: "sparc")
    with pytest.raises(provision.ProvisionError) as excinfo:
        provision.platform_key()
    assert "not one of the pinned platforms" in str(excinfo.value)
