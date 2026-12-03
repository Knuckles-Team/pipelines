"""Ambient-selector-free git access: pipelines_hooks/core/gitenv.py, judged by mutation."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.core import gitenv
from pipelines_hooks.core.errors import CannotRun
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


# --- _inside_extracted_tree -------------------------------------------------------------------


def test_extracted_tree_marker_makes_the_tree_extracted(tmp_path: Path) -> None:
    (tmp_path / gitenv.EXTRACTED_TREE_MARKER).write_text("{}", encoding="utf-8")
    child = tmp_path / "src" / "deep"
    child.mkdir(parents=True)
    assert gitenv._inside_extracted_tree(tmp_path) is True
    assert gitenv._inside_extracted_tree(child) is True


def test_a_marker_directory_is_not_a_receipt(tmp_path: Path) -> None:
    (tmp_path / gitenv.EXTRACTED_TREE_MARKER).mkdir()
    assert gitenv._inside_extracted_tree(tmp_path) is False


def test_a_working_copy_is_never_extracted_even_below_a_receipt(tmp_path: Path) -> None:
    (tmp_path / gitenv.EXTRACTED_TREE_MARKER).write_text("{}", encoding="utf-8")
    inner = tmp_path / "checkout"
    (inner / ".git").mkdir(parents=True)
    assert gitenv._inside_extracted_tree(inner) is False


def test_a_tree_without_marker_or_git_is_not_extracted(tmp_path: Path) -> None:
    assert gitenv._inside_extracted_tree(tmp_path) is False


# --- sanitized_env ----------------------------------------------------------------------------


def test_every_git_variable_is_removed_and_others_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/elsewhere")
    monkeypatch.setenv("GIT_WORK_TREE", "/elsewhere")
    monkeypatch.setenv("GIT_INDEX_FILE", "/elsewhere/index")
    monkeypatch.setenv("PIPELINES_KEEP_ME", "kept")
    environment = gitenv.sanitized_env()
    assert not [key for key in environment if key.startswith("GIT_")]
    assert environment["PIPELINES_KEEP_ME"] == "kept"
    assert "PATH" in environment


def test_preserve_index_keeps_only_the_index_selector(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/elsewhere")
    monkeypatch.setenv("GIT_INDEX_FILE", "/elsewhere/index")
    monkeypatch.setenv("PIPELINES_KEEP_ME", "kept")
    environment = gitenv.sanitized_env(preserve_index=True)
    assert environment["GIT_INDEX_FILE"] == "/elsewhere/index"
    assert "GIT_DIR" not in environment
    assert environment["PIPELINES_KEEP_ME"] == "kept"


# --- run_git / git_text -----------------------------------------------------------------------


def test_run_git_returns_text_and_reports_failure_without_raising(repo: Repo) -> None:
    ok = gitenv.run_git(repo.root, ("rev-parse", "--is-inside-work-tree"))
    assert ok.returncode == 0
    assert ok.stdout == "true\n"
    assert ok.stderr == ""
    bad = gitenv.run_git(repo.root, ("rev-parse", "--verify", "-q", "refs/heads/absent"))
    assert bad.returncode != 0


def test_run_git_drops_the_ambient_index_by_default(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_INDEX_FILE", str(repo.root / "alternate-index"))
    default = gitenv.run_git(repo.root, ("rev-parse", "--git-path", "index")).stdout.strip()
    kept = gitenv.run_git(repo.root, ("rev-parse", "--git-path", "index"), preserve_index=True).stdout.strip()
    assert default == ".git/index"
    assert kept.endswith("alternate-index")


def test_run_git_refuses_an_extracted_tree(tmp_path: Path) -> None:
    (tmp_path / gitenv.EXTRACTED_TREE_MARKER).write_text("{}", encoding="utf-8")
    with pytest.raises(CannotRun, match="extracted tree without a working copy"):
        gitenv.run_git(tmp_path, ("status",))


@pytest.mark.parametrize(
    "failure", [OSError("no git"), subprocess.TimeoutExpired("git", 1), UnicodeDecodeError("utf-8", b"", 0, 1, "bad")]
)
def test_run_git_turns_process_failure_into_cannot_run(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    def explode(*_args: object, **_kwargs: object) -> None:
        raise failure

    monkeypatch.setattr(gitenv.subprocess, "run", explode)
    with pytest.raises(CannotRun, match="could not execute git status"):
        gitenv.run_git(repo.root, ("status",))


def test_git_text_returns_stdout_and_names_the_failure(repo: Repo) -> None:
    assert gitenv.git_text(repo.root, ("rev-parse", "--is-inside-work-tree")) == "true\n"
    assert gitenv.git_text(repo.root, ("rev-parse", "--is-bare-repository")) == "false\n"
    with pytest.raises(CannotRun) as caught:
        gitenv.git_text(repo.root, ("rev-parse", "--verify", "refs/heads/absent"))
    message = str(caught.value)
    assert message.startswith("git rev-parse --verify refs/heads/absent failed: ")
    assert message.split("failed: ", 1)[1].startswith("fatal:")


def test_git_text_empty_output_is_the_empty_string(repo: Repo) -> None:
    assert gitenv.git_text(repo.root, ("status", "--porcelain")) == ""


def test_git_text_truncates_the_failure_detail(repo: Repo) -> None:
    long_name = "x" * 600
    with pytest.raises(CannotRun) as caught:
        gitenv.git_text(repo.root, ("rev-parse", "--verify", long_name))
    assert len(str(caught.value).split("failed: ", 1)[1]) <= 400


def test_git_text_failure_detail_is_empty_when_stderr_is_empty(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    quiet = subprocess.CompletedProcess(["git"], 1, stdout="", stderr="")
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: quiet)
    with pytest.raises(CannotRun) as caught:
        gitenv.git_text(repo.root, ("anything",))
    assert str(caught.value) == "git anything failed: "


def test_git_text_failure_detail_with_none_stderr(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    quiet = subprocess.CompletedProcess(["git"], 1, stdout=None, stderr=None)
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: quiet)
    with pytest.raises(CannotRun, match="git anything failed: $"):
        gitenv.git_text(repo.root, ("anything",))


def test_git_text_none_stdout_is_empty(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    quiet = subprocess.CompletedProcess(["git"], 0, stdout=None, stderr="")
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: quiet)
    assert gitenv.git_text(repo.root, ("anything",)) == ""


# --- nul_split / repo_root / has_head ---------------------------------------------------------


def test_nul_split_drops_empty_items_and_keeps_newlines() -> None:
    assert gitenv.nul_split("a\x00b\nc\x00\x00d\x00") == ["a", "b\nc", "d"]
    assert gitenv.nul_split("") == []


def test_repo_root_is_the_toplevel_from_a_subdirectory(repo: Repo) -> None:
    sub = repo.root / "a" / "b"
    sub.mkdir(parents=True)
    assert gitenv.repo_root(sub).resolve() == repo.root.resolve()


def test_repo_root_outside_a_work_tree_cannot_run(tmp_path: Path) -> None:
    outside = tmp_path / "plain"
    outside.mkdir()
    with pytest.raises(CannotRun, match="rev-parse --show-toplevel failed"):
        gitenv.repo_root(outside)


def test_repo_root_with_blank_toplevel_cannot_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gitenv, "git_text", lambda *_a, **_k: "  \n")
    with pytest.raises(CannotRun, match="is not inside a git work tree"):
        gitenv.repo_root(tmp_path)


def test_has_head_follows_the_first_commit(repo: Repo) -> None:
    assert gitenv.has_head(repo.root) is False
    repo.commit({"a.txt": "a\n"})
    assert gitenv.has_head(repo.root) is True


# --- blobs ------------------------------------------------------------------------------------


def test_blob_text_reads_head_and_index_and_reports_absence(repo: Repo) -> None:
    repo.commit({"a.txt": "committed\n"})
    repo.stage({"a.txt": "staged\n"})
    assert gitenv.blob_text(repo.root, "HEAD:a.txt") == "committed\n"
    assert gitenv.blob_text(repo.root, ":a.txt") == "staged\n"
    assert gitenv.blob_text(repo.root, "HEAD:missing.txt") is None


def test_blob_text_reads_the_preserved_alternate_index(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.commit({"a.txt": "committed\n"})
    alternate = repo.root.parent / "alternate-index"
    monkeypatch.setenv("GIT_INDEX_FILE", str(alternate))
    subprocess.run(["git", "read-tree", "HEAD"], cwd=repo.root, check=True, env=dict(os.environ))
    (repo.root / "only.txt").write_text("alternate only\n", encoding="utf-8")
    subprocess.run(["git", "add", "--", "only.txt"], cwd=repo.root, check=True, env=dict(os.environ))
    assert gitenv.blob_text(repo.root, ":only.txt") == "alternate only\n"
    assert gitenv.blob_bytes(repo.root, ":only.txt") == b"alternate only\n"
    assert gitenv.staged_paths(repo.root) == ["only.txt"]


def test_blob_bytes_returns_exact_bytes_including_invalid_utf8(repo: Repo) -> None:
    payload = b"\xff\xfe binary \x00 tail\n"
    (repo.root / "b.bin").write_bytes(payload)
    repo.git("add", "--", "b.bin")
    assert gitenv.blob_bytes(repo.root, ":b.bin") == payload
    assert isinstance(gitenv.blob_bytes(repo.root, ":b.bin"), bytes)
    assert gitenv.blob_bytes(repo.root, ":absent.bin") is None


def test_blob_bytes_of_an_empty_blob_is_empty_bytes(repo: Repo) -> None:
    repo.commit({"empty.txt": ""})
    assert gitenv.blob_bytes(repo.root, "HEAD:empty.txt") == b""


def test_blob_bytes_process_failure_cannot_run(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.commit({"a.txt": "a\n"})

    def explode(*_args: object, **_kwargs: object) -> None:
        raise subprocess.TimeoutExpired("git", 1)

    monkeypatch.setattr(gitenv.subprocess, "run", explode)
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: subprocess.CompletedProcess(["git"], 0, "", ""))
    with pytest.raises(CannotRun, match="could not execute git show HEAD:a.txt"):
        gitenv.blob_bytes(repo.root, "HEAD:a.txt")


def test_blob_bytes_failing_show_names_its_stderr_and_does_not_leak_a_process_error(
    repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    failed = subprocess.CompletedProcess(["git", "show"], 128, stdout=b"", stderr=b"fatal: bad object \xff\n")
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: subprocess.CompletedProcess(["git"], 0, "", ""))
    monkeypatch.setattr(gitenv.subprocess, "run", lambda *_a, **_k: failed)
    with pytest.raises(CannotRun) as caught:
        gitenv.blob_bytes(repo.root, "HEAD:a.txt")
    assert str(caught.value).startswith("git show HEAD:a.txt failed: fatal: bad object ")


def test_blob_bytes_failing_show_with_empty_stderr(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    failed = subprocess.CompletedProcess(["git", "show"], 128, stdout=b"", stderr=b"")
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: subprocess.CompletedProcess(["git"], 0, "", ""))
    monkeypatch.setattr(gitenv.subprocess, "run", lambda *_a, **_k: failed)
    with pytest.raises(CannotRun) as caught:
        gitenv.blob_bytes(repo.root, "HEAD:a.txt")
    assert str(caught.value) == "git show HEAD:a.txt failed: "


def test_blob_bytes_runs_show_with_captured_binary_output_and_a_preserved_index(
    repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        seen.update(kwargs, command=command)
        return subprocess.CompletedProcess(command, 0, stdout=b"data", stderr=b"")

    monkeypatch.setenv("GIT_INDEX_FILE", "/some/index")
    monkeypatch.setenv("GIT_DIR", "/ambient")
    monkeypatch.setattr(gitenv, "run_git", lambda *_a, **_k: subprocess.CompletedProcess(["git"], 0, "", ""))
    monkeypatch.setattr(gitenv.subprocess, "run", fake)
    assert gitenv.blob_bytes(repo.root, ":a.txt") == b"data"
    assert seen["command"] == ["git", "show", ":a.txt"]
    assert seen["capture_output"] is True
    assert seen["text"] is False
    assert seen["check"] is False
    assert seen["env"]["GIT_INDEX_FILE"] == "/some/index"  # type: ignore[index]
    assert "GIT_DIR" not in seen["env"]  # type: ignore[operator]


def test_run_git_runs_with_captured_text_and_no_check(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs, command=command)
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="")

    monkeypatch.setattr(gitenv.subprocess, "run", fake)
    result = gitenv.run_git(repo.root, ("status",))
    assert result.returncode == 1
    assert seen["capture_output"] is True
    assert seen["text"] is True
    assert seen["check"] is False
    assert seen["timeout"] == gitenv.GIT_TIMEOUT_SECONDS


def test_blob_text_failing_show_after_a_successful_probe_cannot_run(
    repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []

    def run(root: Path, args: tuple[str, ...], *, preserve_index: bool = False) -> subprocess.CompletedProcess[str]:
        calls.append((*args, f"idx={preserve_index}"))
        return subprocess.CompletedProcess(["git", *args], 0 if args[0] == "cat-file" else 1, stdout="", stderr="gone")

    monkeypatch.setattr(gitenv, "run_git", run)
    with pytest.raises(CannotRun, match="git show HEAD:a.txt failed: gone"):
        gitenv.blob_text(repo.root, "HEAD:a.txt")
    assert calls == [("cat-file", "-e", "HEAD:a.txt", "idx=True"), ("show", "HEAD:a.txt", "idx=True")]


# --- staged_paths -----------------------------------------------------------------------------


def test_staged_paths_are_the_sorted_added_copied_modified_and_renamed(repo: Repo) -> None:
    repo.commit({"keep.txt": "keep\n", "gone.txt": "gone\n", "old name.txt": "same content\nmore content\n"})
    repo.stage({"zeta.txt": "new\n", "alpha dir/new\nline.txt": "new\n", "keep.txt": "changed\n"})
    repo.git("rm", "-q", "--", "gone.txt")
    repo.git("mv", "old name.txt", "renamed.txt")
    assert gitenv.staged_paths(repo.root) == ["alpha dir/new\nline.txt", "keep.txt", "renamed.txt", "zeta.txt"]


def test_staged_paths_is_empty_with_nothing_staged(repo: Repo) -> None:
    repo.commit({"a.txt": "a\n"})
    assert gitenv.staged_paths(repo.root) == []


def test_git_text_drops_the_ambient_index_unless_asked_to_keep_it(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_INDEX_FILE", str(repo.root / "alternate-index"))
    assert gitenv.git_text(repo.root, ("rev-parse", "--git-path", "index")).strip() == ".git/index"
    kept = gitenv.git_text(repo.root, ("rev-parse", "--git-path", "index"), preserve_index=True)
    assert kept.strip().endswith("alternate-index")
