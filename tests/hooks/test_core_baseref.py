"""The base revision a differential gate compares against: pipelines_hooks/core/baseref.py."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pipelines_hooks.core import baseref
from pipelines_hooks.core.errors import CannotRun
from tests.hooks.conftest import Repo


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(key)
    monkeypatch.delenv("PRE_COMMIT_FROM_REF", raising=False)
    monkeypatch.delenv("CX_DUP_BASE_REF", raising=False)


class Fork:
    """main: m1 - m2 ; branch ``topic`` from m1: b1 - b2, with origin/main at m2."""

    def __init__(self, root: Path) -> None:
        self.repo = Repo(root)
        root.mkdir()
        self.repo.git("init", "-q", "-b", "main")
        self.m1 = self.repo.commit({"a.txt": "1\n"}, "m1")
        self.repo.git("checkout", "-q", "-b", "topic")
        self.b1 = self.repo.commit({"b.txt": "1\n"}, "b1")
        self.b2 = self.repo.commit({"b.txt": "2\n"}, "b2")
        self.repo.git("checkout", "-q", "main")
        self.m2 = self.repo.commit({"a.txt": "2\n"}, "m2")
        self.repo.git("update-ref", "refs/remotes/origin/main", self.m2)
        self.repo.git("checkout", "-q", "topic")

    @property
    def root(self) -> Path:
        return self.repo.root


@pytest.fixture
def fork(tmp_path: Path) -> Fork:
    return Fork(tmp_path / "work")


def test_zero_sha_is_forty_zeros() -> None:
    assert baseref.ZERO_SHA == "0" * 40


def test_commit_resolves_branches_tags_and_full_ids(fork: Fork) -> None:
    fork.repo.git("tag", "release", fork.b1)
    assert baseref.commit(fork.root, "topic") == fork.b2
    assert baseref.commit(fork.root, "release") == fork.b1
    assert baseref.commit(fork.root, fork.b1[:10]) == fork.b1
    assert baseref.commit(fork.root, "HEAD~1") == fork.b1


def test_commit_peels_an_annotated_tag_to_its_commit(fork: Fork) -> None:
    fork.repo.git("tag", "-a", "-m", "note", "annotated", fork.b1)
    assert baseref.commit(fork.root, "annotated") == fork.b1


def test_commit_returns_none_for_what_does_not_resolve(fork: Fork) -> None:
    assert baseref.commit(fork.root, "no-such-ref") is None
    blob = fork.repo.git("rev-parse", "HEAD:b.txt").strip()
    assert baseref.commit(fork.root, blob) is None


@pytest.mark.parametrize("ref", ["", "--all", "-x", "a\x00b"])
def test_commit_refuses_an_option_shaped_empty_or_nul_ref(fork: Fork, ref: str) -> None:
    with pytest.raises(CannotRun, match="base ref must be a revision, not an option"):
        baseref.commit(fork.root, ref)


def test_commit_accepts_a_ref_with_a_dash_inside(fork: Fork) -> None:
    fork.repo.git("branch", "feature-x")
    assert baseref.commit(fork.root, "feature-x") == fork.b2


def test_pushed_from_is_none_without_a_value_or_with_the_zero_sha(fork: Fork, monkeypatch: pytest.MonkeyPatch) -> None:
    assert baseref._pushed_from(fork.root) is None
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", baseref.ZERO_SHA)
    assert baseref._pushed_from(fork.root) is None


def test_pushed_from_resolves_a_value_and_ignores_an_unresolvable_one(
    fork: Fork, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", fork.b1)
    assert baseref._pushed_from(fork.root) == fork.b1
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "f" * 40)
    assert baseref._pushed_from(fork.root) is None


def test_fork_point_is_the_merge_base_so_later_work_on_the_ref_is_excluded(fork: Fork) -> None:
    assert baseref._fork_point(fork.root, fork.m2) == fork.m1
    assert baseref._fork_point(fork.root, fork.b1) == fork.b1


def test_fork_point_falls_back_to_the_ref_without_a_common_ancestor(fork: Fork) -> None:
    fork.repo.git("checkout", "-q", "--orphan", "island")
    island = fork.repo.commit({"island.txt": "i\n"}, "island")
    fork.repo.git("checkout", "-q", "topic")
    assert baseref._fork_point(fork.root, island) == island


def test_is_ancestor(fork: Fork) -> None:
    assert baseref._is_ancestor(fork.root, fork.m1, fork.b2) is True
    assert baseref._is_ancestor(fork.root, fork.b2, fork.m1) is False
    assert baseref._is_ancestor(fork.root, fork.m2, fork.b2) is False


def test_an_explicit_ref_is_measured_from_its_fork_point(fork: Fork) -> None:
    assert baseref.upstream_base(fork.root, "main") == fork.m1
    assert baseref.upstream_base(fork.root, fork.b1) == fork.b1


def test_an_explicit_ref_that_does_not_resolve_cannot_run(fork: Fork) -> None:
    with pytest.raises(CannotRun, match="^base ref 'nope' does not resolve to a commit$"):
        baseref.upstream_base(fork.root, "nope")


def test_the_explicit_ref_wins_over_the_pushed_revision(fork: Fork, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", fork.b1)
    assert baseref.upstream_base(fork.root, "main") == fork.m1


def test_origin_main_is_measured_from_its_fork_point(fork: Fork) -> None:
    assert baseref.upstream_base(fork.root, None) == fork.m1
    assert baseref.upstream_base(fork.root, "") == fork.m1


def test_without_any_base_the_whole_history_is_unpublished(fork: Fork) -> None:
    fork.repo.git("update-ref", "-d", "refs/remotes/origin/main")
    assert baseref.upstream_base(fork.root, None) is None


def test_the_pushed_revision_is_the_base_when_it_contains_the_fork_point(
    fork: Fork, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", fork.b1)
    assert baseref.upstream_base(fork.root, None) == fork.b1


def test_the_pushed_revision_is_the_base_without_an_origin_main(fork: Fork, monkeypatch: pytest.MonkeyPatch) -> None:
    fork.repo.git("update-ref", "-d", "refs/remotes/origin/main")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", fork.b1)
    assert baseref.upstream_base(fork.root, None) == fork.b1


def test_a_branch_that_merged_main_since_its_last_push_is_measured_from_main(
    fork: Fork, monkeypatch: pytest.MonkeyPatch
) -> None:
    fork.repo.git("merge", "-q", "--no-edit", "main")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", fork.b1)
    assert baseref.upstream_base(fork.root, None) == fork.m2


def test_an_unresolvable_pushed_revision_falls_back_to_origin_main(fork: Fork, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "f" * 40)
    assert baseref.upstream_base(fork.root, None) == fork.m1


def test_change_base_prefers_the_explicit_ref_then_the_environment(fork: Fork, monkeypatch: pytest.MonkeyPatch) -> None:
    assert baseref.change_base(fork.root, fork.b1) == fork.b1
    monkeypatch.setenv("CX_DUP_BASE_REF", fork.b1)
    assert baseref.change_base(fork.root, None) == fork.b1
    assert baseref.change_base(fork.root, "main") == fork.m1


def test_change_base_defaults_to_the_upstream_fork_point(fork: Fork) -> None:
    assert baseref.change_base(fork.root, None) == fork.m1


def test_change_base_falls_back_to_main_when_there_is_no_upstream(fork: Fork) -> None:
    fork.repo.git("update-ref", "-d", "refs/remotes/origin/main")
    assert baseref.change_base(fork.root, None) == fork.m2


def test_change_base_falls_back_to_the_parent_commit_on_main_itself(fork: Fork) -> None:
    fork.repo.git("update-ref", "-d", "refs/remotes/origin/main")
    fork.repo.git("checkout", "-q", "main")
    assert baseref.change_base(fork.root, None) == fork.m1


def test_change_base_never_returns_head_itself(fork: Fork) -> None:
    fork.repo.git("update-ref", "-d", "refs/remotes/origin/main")
    fork.repo.git("checkout", "-q", "main")
    assert baseref.change_base(fork.root, "HEAD") == fork.m1


def test_a_single_commit_repository_has_no_base(tmp_path: Path) -> None:
    repo = Repo(tmp_path / "single")
    repo.root.mkdir()
    repo.git("init", "-q", "-b", "main")
    repo.commit({"a.txt": "a\n"})
    assert baseref.change_base(repo.root, None) is None


def _answer(monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: str | None) -> None:
    import subprocess

    monkeypatch.setattr(
        baseref, "run_git", lambda *_a, **_k: subprocess.CompletedProcess(["git"], returncode, stdout=stdout, stderr="")
    )


@pytest.mark.parametrize(("returncode", "stdout"), [(1, "abc123\n"), (0, ""), (0, None), (0, "\n"), (1, "")])
def test_commit_needs_both_a_clean_exit_and_an_id(
    fork: Fork, monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: str | None
) -> None:
    _answer(monkeypatch, returncode, stdout)
    assert baseref.commit(fork.root, "topic") is None


@pytest.mark.parametrize(("returncode", "stdout"), [(1, "abc123\n"), (0, ""), (0, None), (0, "\n"), (1, "")])
def test_fork_point_needs_both_a_clean_exit_and_an_id(
    fork: Fork, monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: str | None
) -> None:
    _answer(monkeypatch, returncode, stdout)
    assert baseref._fork_point(fork.root, "the-ref") == "the-ref"


def test_commit_and_fork_point_accept_a_clean_exit_with_an_id(fork: Fork, monkeypatch: pytest.MonkeyPatch) -> None:
    _answer(monkeypatch, 0, " abc123 \n")
    assert baseref.commit(fork.root, "topic") == "abc123"
    assert baseref._fork_point(fork.root, "the-ref") == "abc123"
