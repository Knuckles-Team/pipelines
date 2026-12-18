"""The candidate files are clean, rebuild from their commit and match the lock (PIPE-RELEASE-R035.7, R035.8)."""

import hashlib
import io
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

from pipelines_hooks.release import candidate_machine as machine
from pipelines_hooks.release import candidate_source as source
from pipelines_hooks.release import reproducible_build


def _wheel(path: Path, extra: dict[str, bytes] | None = None) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("pkg/__init__.py", b"x = 1\n")
        for name, data in (extra or {}).items():
            archive.writestr(name, data)
    return path


def _sdist(path: Path, extra: dict[str, bytes] | None = None) -> Path:
    with tarfile.open(path, "w:gz") as archive:
        for name, data in {"pkg-1.0/pkg/__init__.py": b"x = 1\n", **(extra or {})}.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    reproducible_build.normalize_sdist(path)  # a published sdist went through the one reproducible build step
    return path


@pytest.mark.spec("PIPE-RELEASE-R035.7")
def test_a_wheel_or_sdist_with_bytecode_is_found(tmp_path):
    clean = _wheel(tmp_path / "pkg-1.0-py3-none-any.whl")
    dirty = _wheel(tmp_path / "dirty-1.0-py3-none-any.whl", {"pkg/skills/__pycache__/x.cpython-314.pyc": b"\0"})
    stray = _sdist(tmp_path / "pkg-1.0.tar.gz", {"pkg-1.0/pkg/mod.pyc": b"\0"})
    assert source.bytecode_members(clean) == []
    assert source.bytecode_members(dirty) == ["pkg/skills/__pycache__/x.cpython-314.pyc"]
    assert source.bytecode_members(stray) == ["pkg-1.0/pkg/mod.pyc"]


def _repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    _sdist(repo / "pkg-1.0.tar.gz")
    for args in (["init", "-q", "-b", "main"], ["add", "--", "pkg-1.0.tar.gz"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@e.test", "commit", "-q", "-m", "x"],
        check=True,
    )
    return repo, subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()


BUILD = "cp pkg-1.0.tar.gz {out}/pkg-1.0.tar.gz"


@pytest.mark.spec("PIPE-RELEASE-R035.7")
def test_a_file_rebuilds_byte_identical_from_its_commit_only(tmp_path):
    repo, commit = _repo(tmp_path)
    good = _sdist(tmp_path / "pkg-1.0.tar.gz")
    assert source.rebuild(good, repo, commit, BUILD) == hashlib.sha256(good.read_bytes()).hexdigest()
    edited = _sdist(tmp_path / "pkg-1.0.tar.gz", {"pkg-1.0/pkg/extra.py": b"y = 2\n"})
    assert source.rebuild(edited, repo, commit, BUILD) != hashlib.sha256(edited.read_bytes()).hexdigest()
    assert source.rebuild(tmp_path / "other-1.0.tar.gz", repo, commit, BUILD) == ""


LOCK = """
version = 1
[[package]]
name = "pkg"
version = "1.0"
sdist = { hash = "sha256:%s" }
wheels = [{ hash = "sha256:%s" }]
[[package]]
name = "third-party"
version = "9"
wheels = [{ hash = "sha256:%s" }]
"""


def _candidate(tmp_path: Path, lock_wheel: str | None = None, extra_lock_hash: str = "") -> tuple[dict, Path, Path]:
    repo, commit = _repo(tmp_path)
    sdist = tmp_path / "pkg-1.0.tar.gz"
    sdist.write_bytes((repo / "pkg-1.0.tar.gz").read_bytes())
    wheel = _wheel(tmp_path / "pkg-1.0-py3-none-any.whl")
    wheel_hash, sdist_hash = (hashlib.sha256(p.read_bytes()).hexdigest() for p in (wheel, sdist))
    candidate = {
        "wheels": [{"name": "pkg", "version": "1.0", "sha256": wheel_hash, "commit": commit, "platform": "any"}],
        "sdists": [{"name": "pkg", "version": "1.0", "sha256": sdist_hash, "commit": commit, "platform": "sdist"}],
    }
    lock = tmp_path / "uv.lock"
    lock.write_text(LOCK % (sdist_hash, lock_wheel or wheel_hash, "e" * 64) + extra_lock_hash)
    return candidate, repo, lock


def _report(tmp_path, **kwargs):
    candidate, repo, lock = _candidate(tmp_path, **kwargs)
    # the wheel is not rebuilt by the default builder here; the sdist is, with the copy build
    return source.preflight(candidate, tmp_path, {"pkg": repo}, lock, {"pkg": BUILD}), candidate


@pytest.mark.spec("PIPE-RELEASE-R035.8")
def test_the_lock_hashes_of_the_candidate_packages_must_equal_the_candidate_files(tmp_path):
    report, candidate = _report(tmp_path)
    rows = {r["platform"]: r for r in report["rows"]}
    assert (
        rows["any"]["in_lock"] and rows["sdist"]["in_lock"] and rows["sdist"]["rebuilt"] and not rows["any"]["rebuilt"]
    )
    assert report["lock_extra"] == []
    (tmp_path / "w").mkdir()
    wrong, _ = _report(tmp_path / "w", lock_wheel="d" * 64)
    assert not {r["platform"]: r for r in wrong["rows"]}["any"]["in_lock"]
    assert any(
        code == "LOCK_HASH_MISMATCH"
        for code, _ in source.findings(wrong, machine.manifest_digest(wrong["rows"]), machine.manifest_digest)
    )


@pytest.mark.spec("PIPE-RELEASE-R035.8")
def test_a_lock_hash_that_is_no_candidate_file_is_stale(tmp_path):
    lock_extra = '\n[[package]]\nname = "pkg"\nversion = "1.0"\nwheels = [{ hash = "sha256:%s" }]\n' % ("c" * 64)
    candidate, repo, lock = _candidate(tmp_path, extra_lock_hash=lock_extra)
    assert source.lock_extras(lock, candidate) == [f"pkg 1.0: {'c' * 12}"]


@pytest.mark.spec("PIPE-RELEASE-R035.8")
def test_the_candidate_index_lists_every_file_with_its_hash(tmp_path):
    candidate, _, _ = _candidate(tmp_path)
    out = tmp_path / "index"
    (page,) = source.candidate_index(candidate, tmp_path, out)
    text = page.read_text()
    for entry in [*candidate["wheels"], *candidate["sdists"]]:
        assert f"#sha256={entry['sha256']}" in text
    assert (out / "files/pkg-1.0.tar.gz").read_bytes() == (tmp_path / "pkg-1.0.tar.gz").read_bytes()


def test_the_preflight_command_refuses_with_the_typed_code_and_writes_the_report(tmp_path, capsys):
    candidate, repo, lock = _candidate(tmp_path)
    (tmp_path / "candidate.json").write_text(json.dumps(candidate))
    args = [
        "preflight",
        "--candidate",
        str(tmp_path / "candidate.json"),
        "--source",
        f"pkg={repo}",
        "--build",
        f"pkg={BUILD}",
        "--lock",
        str(lock),
        "--out",
        str(tmp_path / "report.json"),
    ]
    assert source.main(args) == 1
    assert "CANDIDATE_NOT_REPRODUCIBLE" in capsys.readouterr().out  # the wheel cannot be rebuilt by the copy build
    assert json.loads((tmp_path / "report.json").read_text())["rows"]
