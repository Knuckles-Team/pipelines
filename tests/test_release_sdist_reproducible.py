"""One build step makes a release reproducible and proves it by building twice (PIPE-RELEASE-R035.9)."""

import io
import subprocess
import tarfile
import time
from pathlib import Path

import pytest

from pipelines_hooks.release import candidate_source as source
from pipelines_hooks.release import reproducible_build as rb

pytestmark = pytest.mark.spec("PIPE-RELEASE-R035.9")


def _stamped_sdist(path: Path, mtime: float, user: str) -> Path:
    with tarfile.open(path, "w:gz") as archive:
        for name, data in (("pkg-1.0/b.py", b"b = 2\n"), ("pkg-1.0/a.py", b"a = 1\n")):
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.uname, info.uid = len(data), mtime, user, 1000
            archive.addfile(info, io.BytesIO(data))
    return path


def test_an_sdist_rewrite_removes_the_build_stamps(tmp_path):
    one = _stamped_sdist(tmp_path / "one.tar.gz", 1_700_000_000, "alice")
    two = _stamped_sdist(tmp_path / "two.tar.gz", 1_800_000_000, "bob")
    assert one.read_bytes() != two.read_bytes()
    rb.normalize_sdist(one)
    rb.normalize_sdist(two)
    assert one.read_bytes() == two.read_bytes()
    with tarfile.open(one) as archive:
        assert [m.name for m in archive] == ["pkg-1.0/a.py", "pkg-1.0/b.py"]
        assert {(m.mtime, m.uid, m.uname) for m in archive} == {(0, 0, "")}
        assert archive.extractfile("pkg-1.0/a.py").read() == b"a = 1\n"


def _tree(tmp_path: Path) -> Path:
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "payload.txt").write_text("fixed\n")
    return tree


STAMPED = (
    "mkdir -p stage/pkg-1.0 && cp payload.txt stage/pkg-1.0/ && "
    "tar -C stage -czf {out}/pkg-1.0.tar.gz --owner=nobody --mtime=@$(date +%s) pkg-1.0 && sleep 1.1"
)


def test_two_builds_of_one_tree_are_identical_only_when_the_build_is(tmp_path):
    files = rb.build(_tree(tmp_path), tmp_path / "out", STAMPED)
    assert [f.name for f in files] == ["pkg-1.0.tar.gz"]
    with pytest.raises(rb.NotReproducible, match="differ: x.bin"):
        rb.build(tmp_path / "tree", tmp_path / "out2", "head -c 8 /dev/urandom > {out}/x.bin")
    assert not (tmp_path / "out2").exists()
    with pytest.raises(rb.NotReproducible, match="no files"):
        rb.build(tmp_path / "tree", tmp_path / "out3", "true")


def test_the_preflight_rebuild_normalizes_the_sdist(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "payload.txt").write_text("fixed\n")
    subprocess.run(["git", "-C", str(repo), "add", "payload.txt"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "x"],
        check=True,
    )
    commit = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    published = tmp_path / "pkg-1.0.tar.gz"
    command = STAMPED
    first = source.rebuild(published, repo, commit, command)
    time.sleep(1.1)
    assert first and first == source.rebuild(published, repo, commit, command)
