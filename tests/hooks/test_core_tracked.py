"""Tracked-file discovery: pipelines_hooks/core/tracked.py."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.core import tracked
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.tracked import skipped, tracked_or_walked, tracked_paths
from tests.hooks.conftest import Repo


@pytest.fixture(autouse=True)
def _clean_git_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(key)


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    fixture = Repo(tmp_path / "work")
    fixture.root.mkdir()
    fixture.git("init", "-q")
    return fixture


def test_the_skipped_directories_are_the_never_scanned_set() -> None:
    assert tracked.SKIP_DIRECTORIES == frozenset(
        {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", ".tox"}
    )


@pytest.mark.parametrize("part", sorted(tracked.SKIP_DIRECTORIES))
def test_skipped_is_true_for_a_path_through_a_skip_directory(part: str) -> None:
    assert skipped(Path("a") / part / "b.py") is True
    assert skipped(Path(part)) is True


def test_skipped_is_false_for_ordinary_and_lookalike_paths() -> None:
    assert skipped(Path("src/app/main.py")) is False
    assert skipped(Path("src/builds/main.py")) is False
    assert skipped(Path("distribution/x.py")) is False
    assert skipped(Path("")) is False


def test_tracked_paths_lists_only_tracked_files_and_honours_pathspecs(repo: Repo) -> None:
    repo.commit({"a.py": "a\n", "src/b.py": "b\n", "src/c.txt": "c\n", "odd\nname.py": "n\n"})
    repo.write("untracked.py", "u\n")
    assert sorted(tracked_paths(repo.root)) == ["a.py", "odd\nname.py", "src/b.py", "src/c.txt"]
    assert tracked_paths(repo.root, ("src",)) == ["src/b.py", "src/c.txt"]
    assert tracked_paths(repo.root, ("*.txt",)) == ["src/c.txt"]


def test_tracked_paths_fails_closed_on_a_git_error(tmp_path: Path) -> None:
    with pytest.raises(CannotRun):
        tracked_paths(tmp_path / "missing")


def test_tracked_paths_reads_the_staged_index_unless_told_not_to(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.commit({"a.py": "a\n"})
    alternate = repo.root.parent / "alt-index"
    monkeypatch.setenv("GIT_INDEX_FILE", str(alternate))
    subprocess.run(["git", "read-tree", "--empty"], cwd=repo.root, check=True, env=dict(os.environ))
    assert tracked_paths(repo.root) == []
    assert tracked_paths(repo.root, preserve_index=True) == []
    assert tracked_paths(repo.root, preserve_index=False) == ["a.py"]


def test_pathspecs_for_the_root_without_patterns_is_the_whole_tree(tmp_path: Path) -> None:
    assert tracked._pathspecs(tmp_path, tmp_path, ()) == ["."]


def test_pathspecs_for_a_subdirectory_is_anchored_with_its_prefix(tmp_path: Path) -> None:
    assert tracked._pathspecs(tmp_path / "src" / "pkg", tmp_path, ()) == ["src/pkg/"]
    assert tracked._pathspecs(tmp_path / "src", tmp_path, ("*.py", "*.rs")) == ["src/*.py", "src/*.rs"]
    assert tracked._pathspecs(tmp_path, tmp_path, ("*.py",)) == ["*.py"]


def test_pathspecs_outside_the_root_is_a_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        tracked._pathspecs(tmp_path / "a", tmp_path / "b", ())


def test_walked_finds_files_for_each_pattern_sorted_and_without_directories(tmp_path: Path) -> None:
    (tmp_path / "z.py").write_text("", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.rs").write_text("", encoding="utf-8")
    (tmp_path / "sub" / "dir.py").mkdir()
    assert tracked._walked(tmp_path, ("*.py", "*.rs")) == [tmp_path / "sub" / "a.rs", tmp_path / "z.py"]
    assert tracked._walked(tmp_path, ()) == [tmp_path / "sub" / "a.rs", tmp_path / "z.py"]


def test_tracked_or_walked_prefers_the_tracked_set_over_ignored_files(repo: Repo) -> None:
    repo.commit({"a.py": "a\n", "src/b.py": "b\n", ".gitignore": "ignored.py\n"})
    repo.write("ignored.py", "i\n")
    repo.write("src/untracked.py", "u\n")
    found = tracked_or_walked(repo.root, ("*.py",), root=repo.root)
    assert found == [repo.root / "a.py", repo.root / "src" / "b.py"]
    assert tracked_or_walked(repo.root / "src", ("*.py",), root=repo.root) == [repo.root / "src" / "b.py"]


def test_tracked_or_walked_without_patterns_lists_everything_below_the_target(repo: Repo) -> None:
    repo.commit({"src/b.py": "b\n", "src/deep/c.txt": "c\n", "other.py": "o\n"})
    assert tracked_or_walked(repo.root / "src", (), root=repo.root) == [
        repo.root / "src" / "b.py",
        repo.root / "src" / "deep" / "c.txt",
    ]


def test_tracked_or_walked_skips_a_tracked_path_that_is_not_a_file(repo: Repo) -> None:
    repo.commit({"a.py": "a\n"})
    (repo.root / "a.py").unlink()
    assert tracked_or_walked(repo.root, ("*.py",), root=repo.root) == []


def test_tracked_or_walked_walks_when_git_knows_no_matching_file(repo: Repo) -> None:
    repo.commit({"a.py": "a\n"})
    repo.write("fresh.txt", "f\n")
    assert tracked_or_walked(repo.root, ("*.txt",), root=repo.root) == [repo.root / "fresh.txt"]


def test_tracked_or_walked_walks_a_target_outside_the_root(repo: Repo, tmp_path: Path) -> None:
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "x.py").write_text("", encoding="utf-8")
    assert tracked_or_walked(foreign, ("*.py",), root=repo.root) == [foreign / "x.py"]


def test_tracked_or_walked_walks_a_directory_that_is_not_a_work_tree(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "x.py").write_text("", encoding="utf-8")
    assert tracked_or_walked(plain, ("*.py",), root=plain) == [plain / "x.py"]


def test_tracked_or_walked_reads_the_index_being_committed(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.commit({"a.py": "a\n", "c.py": "c\n"})
    monkeypatch.setenv("GIT_INDEX_FILE", str(repo.root.parent / "alt-index"))
    env = dict(os.environ)
    subprocess.run(["git", "read-tree", "--empty"], cwd=repo.root, check=True, env=env)
    subprocess.run(["git", "add", "--", "a.py"], cwd=repo.root, check=True, env=env)
    assert tracked_or_walked(repo.root, ("*.py",), root=repo.root) == [repo.root / "a.py"]
