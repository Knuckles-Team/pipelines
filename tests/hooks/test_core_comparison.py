"""Index versus committed-range comparison for staged gates: pipelines_hooks/core/comparison.py."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.core import comparison as cmp
from pipelines_hooks.core.baseref import ZERO_SHA
from pipelines_hooks.core.errors import CannotRun
from tests.hooks.conftest import Repo

SHA_A = "a" * 40
SHA_64 = "b" * 64


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in [k for k in os.environ if k.startswith("GIT_") and k not in {"GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH"}]:
        monkeypatch.delenv(key)
    for key in ("GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH", "PRE_COMMIT_FROM_REF"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    fixture = Repo(tmp_path / "work")
    fixture.root.mkdir()
    fixture.git("init", "-q", "-b", "main")
    return fixture


def _event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, payload: object | None = None, raw: bytes | None = None
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", name)
    path = tmp_path / "event.json"
    path.write_bytes(raw if raw is not None else json.dumps(payload).encode())
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(path))


# --- _event_value / _event_base ---------------------------------------------------------------


def test_event_value_walks_the_pull_request_base_and_the_push_before() -> None:
    assert cmp._event_value({"pull_request": {"base": {"sha": "x"}}}, "pull_request") == "x"
    assert cmp._event_value({"before": "y", "pull_request": {"base": {"sha": "x"}}}, "push") == "y"


@pytest.mark.parametrize(
    ("payload", "event"),
    [
        ([], "push"),
        ({}, "push"),
        ("text", "pull_request"),
        ({"pull_request": {"base": "x"}}, "pull_request"),
        ({"pull_request": []}, "pull_request"),
    ],
)
def test_event_value_raises_key_error_for_a_malformed_payload(payload: object, event: str) -> None:
    with pytest.raises(KeyError):
        cmp._event_value(payload, event)


def test_a_manual_run_has_no_incoming_range() -> None:
    os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"
    try:
        assert cmp._event_base() == ZERO_SHA
    finally:
        del os.environ["GITHUB_EVENT_NAME"]


@pytest.mark.parametrize("name", ["schedule", "issues", "Push", "pull_request_target"])
def test_an_unsupported_event_cannot_run(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", name)
    with pytest.raises(CannotRun, match="needs a PR/push/manual event or --base-ref"):
        cmp._event_base()


def test_a_missing_event_path_cannot_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    with pytest.raises(CannotRun, match="needs GITHUB_EVENT_PATH or --base-ref"):
        cmp._event_base()


def test_an_unreadable_event_payload_cannot_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "absent.json"))
    with pytest.raises(CannotRun, match="needs a readable PR/push base or --base-ref") as caught:
        cmp._event_base()
    assert isinstance(caught.value.__cause__, OSError)


@pytest.mark.parametrize(
    ("event", "payload"), [("push", {}), ("push", []), ("pull_request", {"pull_request": {}}), ("push", "text")]
)
def test_a_payload_without_the_base_cannot_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, event: str, payload: object
) -> None:
    _event(tmp_path, monkeypatch, event, payload)
    with pytest.raises(CannotRun, match="needs a readable PR/push base or --base-ref"):
        cmp._event_base()


def test_an_undecodable_payload_is_refused_as_not_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _event(tmp_path, monkeypatch, "push", raw=b"{nope")
    with pytest.raises(CannotRun, match="GitHub event payload is not valid JSON"):
        cmp._event_base()


def test_an_oversized_payload_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _event(tmp_path, monkeypatch, "push", raw=b" " * (2 * 1024 * 1024 + 1))
    with pytest.raises(CannotRun, match="GitHub event payload exceeds the size limit"):
        cmp._event_base()


@pytest.mark.parametrize(
    "value", [123, None, "", "abc", "A" * 40, "a" * 39, "a" * 41, "a" * 63, "g" * 40, [SHA_A], " " + SHA_A]
)
def test_a_base_that_is_not_a_sha_cannot_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: object) -> None:
    _event(tmp_path, monkeypatch, "push", {"before": value})
    with pytest.raises(CannotRun, match="needs a PR/push base SHA or --base-ref"):
        cmp._event_base()


@pytest.mark.parametrize("sha", [SHA_A, SHA_64, "0123456789abcdef" * 2 + "01234567"])
def test_a_push_before_sha_is_returned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sha: str) -> None:
    _event(tmp_path, monkeypatch, "push", {"before": sha})
    assert cmp._event_base() == sha


def test_a_pull_request_base_sha_is_returned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _event(tmp_path, monkeypatch, "pull_request", {"pull_request": {"base": {"sha": SHA_64}}})
    assert cmp._event_base() == SHA_64


def test_a_push_to_a_new_ref_reports_the_zero_sha(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _event(tmp_path, monkeypatch, "push", {"before": ZERO_SHA})
    assert cmp._event_base() == ZERO_SHA


def test_a_pull_request_with_the_zero_base_cannot_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _event(tmp_path, monkeypatch, "pull_request", {"pull_request": {"base": {"sha": ZERO_SHA}}})
    with pytest.raises(CannotRun, match="CI pull-request comparison needs a nonzero base SHA"):
        cmp._event_base()


# --- _required_commit / _ci_base --------------------------------------------------------------


def test_required_commit_resolves_or_names_the_ref(repo: Repo) -> None:
    head = repo.commit({"a.txt": "a\n"})
    assert cmp._required_commit(repo.root, "HEAD") == head
    with pytest.raises(CannotRun, match="base ref 'ghost' does not resolve; fetch the base commit before this gate"):
        cmp._required_commit(repo.root, "ghost")


def test_ci_base_resolves_a_real_base_and_refuses_a_missing_one(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = repo.commit({"a.txt": "1\n"})
    repo.commit({"a.txt": "2\n"})
    _event(tmp_path, monkeypatch, "push", {"before": first})
    assert cmp._ci_base(repo.root) == first
    _event(tmp_path, monkeypatch, "push", {"before": "c" * 40})
    with pytest.raises(CannotRun, match="does not resolve; fetch the base commit"):
        cmp._ci_base(repo.root)


def test_a_new_ref_checks_the_last_commit(repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = repo.commit({"a.txt": "1\n"})
    repo.commit({"a.txt": "2\n"})
    _event(tmp_path, monkeypatch, "push", {"before": ZERO_SHA})
    assert cmp._ci_base(repo.root) == first


def test_a_new_ref_in_a_single_commit_repository_has_no_parent(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo.commit({"a.txt": "1\n"})
    _event(tmp_path, monkeypatch, "workflow_dispatch", {})
    assert cmp._ci_base(repo.root) is None


def test_a_new_ref_in_a_shallow_clone_needs_full_history(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo.commit({"a.txt": "1\n"})
    repo.commit({"a.txt": "2\n"})
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{repo.root}", str(shallow)], check=True, env=dict(os.environ)
    )
    _event(tmp_path, monkeypatch, "push", {"before": ZERO_SHA})
    with pytest.raises(CannotRun, match="CI last-commit comparison needs full history; fetch before this gate"):
        cmp._ci_base(shallow)


# --- comparison -------------------------------------------------------------------------------


def test_comparison_without_head_reports_the_staged_set_and_no_base(repo: Repo) -> None:
    repo.stage({"b.txt": "b\n", "a.txt": "a\n"})
    assert cmp.comparison(repo.root) == (["a.txt", "b.txt"], None, "")


def test_comparison_of_the_index_compares_against_head(repo: Repo) -> None:
    repo.commit({"a.txt": "a\n"})
    repo.stage({"b.txt": "b\n"})
    assert cmp.comparison(repo.root) == (["b.txt"], "HEAD", "")


def test_comparison_with_nothing_staged_and_no_push_range_is_empty_against_head(repo: Repo) -> None:
    repo.commit({"a.txt": "a\n"})
    assert cmp.comparison(repo.root) == ([], "HEAD", "")


def test_staged_work_wins_over_a_pre_commit_push_range(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    first = repo.commit({"a.txt": "1\n"})
    repo.commit({"b.txt": "1\n"})
    repo.stage({"c.txt": "1\n"})
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", first)
    assert cmp.comparison(repo.root) == (["c.txt"], "HEAD", "")


def test_a_push_range_compares_the_committed_range(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    first = repo.commit({"a.txt": "1\n", "keep.txt": "k\n"})
    repo.commit({"b.txt": "1\n", "a.txt": "2\n", "odd\nname.txt": "n\n"})
    repo.git("rm", "-q", "--", "keep.txt")
    repo.git("commit", "-q", "-m", "drop")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", first)
    assert cmp.comparison(repo.root) == (["a.txt", "b.txt", "odd\nname.txt"], first, "HEAD")


def test_an_unresolvable_push_range_cannot_run(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.commit({"a.txt": "1\n"})
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "d" * 40)
    with pytest.raises(CannotRun, match="does not resolve"):
        cmp.comparison(repo.root)


def test_an_explicit_base_compares_the_committed_range_even_with_staged_work(repo: Repo) -> None:
    first = repo.commit({"a.txt": "1\n"})
    repo.commit({"b.txt": "1\n"})
    repo.stage({"c.txt": "1\n"})
    assert cmp.comparison(repo.root, first) == (["b.txt"], first, "HEAD")


def test_an_unresolvable_explicit_base_cannot_run(repo: Repo) -> None:
    repo.commit({"a.txt": "1\n"})
    with pytest.raises(CannotRun, match="base ref 'ghost' does not resolve"):
        cmp.comparison(repo.root, "ghost")


def test_a_ci_event_compares_against_its_base_and_beats_staged_work(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = repo.commit({"a.txt": "1\n"})
    repo.commit({"b.txt": "1\n"})
    repo.stage({"c.txt": "1\n"})
    _event(tmp_path, monkeypatch, "pull_request", {"pull_request": {"base": {"sha": first}}})
    assert cmp.comparison(repo.root) == (["b.txt"], first, "HEAD")


def test_the_explicit_base_wins_over_the_ci_event(repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = repo.commit({"a.txt": "1\n"})
    second = repo.commit({"b.txt": "1\n"})
    repo.commit({"c.txt": "1\n"})
    _event(tmp_path, monkeypatch, "push", {"before": first})
    assert cmp.comparison(repo.root, second) == (["c.txt"], second, "HEAD")


def test_a_new_ref_lists_the_last_commit_only(repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = repo.commit({"a.txt": "1\n"})
    repo.commit({"b.txt": "1\n"})
    _event(tmp_path, monkeypatch, "workflow_dispatch", {})
    assert cmp.comparison(repo.root) == (["b.txt"], first, "HEAD")


def test_a_new_ref_in_a_single_commit_repository_lists_every_file(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo.commit({"b.txt": "1\n", "a/c.txt": "1\n"})
    _event(tmp_path, monkeypatch, "workflow_dispatch", {})
    assert cmp.comparison(repo.root) == (["a/c.txt", "b.txt"], None, "HEAD")


# --- rename_sources ---------------------------------------------------------------------------


def test_rename_sources_without_a_before_is_empty(repo: Repo) -> None:
    assert cmp.rename_sources(repo.root, None, "HEAD") == {}
    assert cmp.rename_sources(repo.root, None, "") == {}


BODY = "".join(f"line {i} of the moved file\n" for i in range(30))


def test_a_pure_rename_maps_the_new_path_to_the_old_one_in_the_index(repo: Repo) -> None:
    repo.commit({"old name.txt": BODY, "stay.txt": "s\n"})
    repo.git("mv", "old name.txt", "new name.txt")
    assert cmp.rename_sources(repo.root, "HEAD", "") == {"new name.txt": "old name.txt"}


def test_a_rename_between_commits_maps_the_new_path_to_the_old_one(repo: Repo) -> None:
    before = repo.commit({"old.txt": BODY, "stay.txt": "s\n"})
    repo.git("mv", "old.txt", "new.txt")
    repo.git("commit", "-q", "-m", "move")
    assert cmp.rename_sources(repo.root, before, "HEAD") == {"new.txt": "old.txt"}


def test_a_small_edit_to_a_moved_file_is_still_a_rename(repo: Repo) -> None:
    before = repo.commit({"old.txt": BODY})
    repo.git("mv", "old.txt", "new.txt")
    repo.write("new.txt", BODY + "one more\n")
    repo.git("add", "--", "new.txt")
    repo.git("commit", "-q", "-m", "move and edit")
    assert cmp.rename_sources(repo.root, before, "HEAD") == {"new.txt": "old.txt"}


def test_a_plain_add_or_delete_is_not_a_rename(repo: Repo) -> None:
    before = repo.commit({"gone.txt": "g\n", "other/x.txt": "x\n"})
    repo.git("rm", "-q", "--", "gone.txt")
    repo.commit({"fresh.txt": "f\n", "elsewhere/y.txt": "y\n"})
    assert cmp.rename_sources(repo.root, before, "HEAD") == {}


def test_a_file_rewritten_inside_a_renamed_directory_is_paired_by_name(repo: Repo) -> None:
    before = repo.commit(
        {"old/moved.txt": BODY, "old/rewritten.txt": "completely original\n" * 20, "old/lonely.txt": "l\n" * 20}
    )
    repo.git("mv", "old", "new")
    repo.write("new/rewritten.txt", "".join(f"nothing alike {n * 7}\n" for n in range(25)))
    repo.git("rm", "-q", "-f", "--", "new/lonely.txt")
    repo.write("new/brand-new.txt", "b\n" * 10)
    repo.git("add", "--", "new")
    repo.git("commit", "-q", "-m", "move directory")
    sources = cmp.rename_sources(repo.root, before, "HEAD")
    assert sources["new/moved.txt"] == "old/moved.txt"
    assert sources["new/rewritten.txt"] == "old/rewritten.txt"
    assert "new/brand-new.txt" not in sources
    assert "new/lonely.txt" not in sources


def test_the_directory_pairing_works_against_the_index_too(repo: Repo) -> None:
    repo.commit({"old/moved.txt": BODY, "old/rewritten.txt": "completely original\n" * 20})
    repo.git("mv", "old", "new")
    repo.write("new/rewritten.txt", "".join(f"nothing alike {n * 7}\n" for n in range(25)))
    repo.git("add", "--", "new")
    sources = cmp.rename_sources(repo.root, "HEAD", "")
    assert sources == {"new/moved.txt": "old/moved.txt", "new/rewritten.txt": "old/rewritten.txt"}


def test_an_added_file_in_an_unrelated_directory_is_never_paired(repo: Repo) -> None:
    before = repo.commit({"old/moved.txt": BODY, "other/same.txt": "x\n" * 20})
    repo.git("mv", "old", "new")
    repo.git("rm", "-q", "--", "other/same.txt")
    repo.commit({"third/same.txt": "".join(f"nothing alike {n * 7}\n" for n in range(25))})
    assert cmp.rename_sources(repo.root, before, "HEAD") == {"new/moved.txt": "old/moved.txt"}


def _fields(monkeypatch: pytest.MonkeyPatch, *items: str) -> None:
    monkeypatch.setattr(cmp, "git_text", lambda *_a, **_k: "\x00".join(items) + "\x00")


def test_a_rename_record_cut_short_is_ignored(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    _fields(monkeypatch, "R100", "old.txt")
    assert cmp.rename_sources(repo.root, "HEAD", "HEAD") == {}


def test_a_status_without_its_path_is_ignored(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    _fields(monkeypatch, "A")
    assert cmp.rename_sources(repo.root, "HEAD", "HEAD") == {}


def test_rename_records_and_pairs_are_read_in_sequence(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    _fields(
        monkeypatch, "R090", "a/old.txt", "b/new.txt", "A", "b/x.txt", "D", "a/x.txt", "A", "c/y.txt", "D", "z/y.txt"
    )
    assert cmp.rename_sources(repo.root, "HEAD", "HEAD") == {"b/new.txt": "a/old.txt", "b/x.txt": "a/x.txt"}


def test_rename_sources_asks_for_the_index_or_the_committed_range(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[tuple[str, ...], bool]] = []

    def record(_root: Path, args: tuple[str, ...], *, preserve_index: bool = False) -> str:
        calls.append((args, preserve_index))
        return ""

    monkeypatch.setattr(cmp, "git_text", record)
    cmp.rename_sources(repo.root, "base", "")
    cmp.rename_sources(repo.root, "base", "after")
    assert calls == [
        (("diff", "--cached", "-M", "--name-status", "-z", "--diff-filter=ADR", "base", "--"), True),
        (("diff", "-M", "--name-status", "-z", "--diff-filter=ADR", "base", "after", "--"), False),
    ]
