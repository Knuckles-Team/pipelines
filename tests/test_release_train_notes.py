"""PIPE-RELEASE-R034: the cut's release notes group every conventional commit once."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import release_train_notes as notes

FEAT = "aaa111111111\x1ffeat(engine): add the train\n"
FIX = "bbb222222222\x1ffix(ci): stamp dev versions\n"
PERF = "ccc333333333\x1fperf(wheels): faster folds\n"
OTHER = "ddd444444444\x1fchore: tidy\n"
BREAKING = "eee555555555\x1frefactor: move the CLI\n\nBREAKING CHANGE: the flags moved.\n"
BANG = "fff666666666\x1ffeat!: remove the legacy alias\n\nthe alias is gone\n"
MERGE = "ggg777777777\x1fMerge pull request #1 from a/lane\n"
EMPTY = "hhh888888888\x1f\n"


def _records(*messages: str) -> str:
    return "\x00".join(messages) + "\x00"


# spec: PIPE-RELEASE-R034.3
def test_every_commit_lands_in_exactly_one_group() -> None:
    # spec: PIPE-RELEASE-R034.3
    grouped = notes.group(_records(FEAT, FIX, PERF, OTHER, BREAKING, BANG, MERGE, EMPTY))
    assert [subject for _, subject in grouped["breaking"]] == [
        "refactor: move the CLI",
        "feat!: remove the legacy alias",
    ]
    assert [subject for _, subject in grouped["feat"]] == ["feat(engine): add the train"]
    assert [subject for _, subject in grouped["fix"]] == ["fix(ci): stamp dev versions", "perf(wheels): faster folds"]
    assert [subject for _, subject in grouped["other"]] == ["chore: tidy"]


# spec: PIPE-RELEASE-R034.3
def test_the_render_announces_the_version_and_the_range() -> None:
    # spec: PIPE-RELEASE-R034.3
    text = notes.render("3.4.0", "v3.3.5", _records(FEAT, FIX))
    assert text.startswith("## Release 3.4.0\n")
    assert "since `v3.3.5`" in text
    assert "### Features" in text and "### Bug Fixes" in text
    assert "- feat(engine): add the train (aaa111111111)" in text
    # A body-level BREAKING CHANGE outranks the subject's own type.
    breaking = notes.render("4.0.0", "", _records(BREAKING))
    assert "### Breaking Changes" in breaking
    assert "### Features" not in breaking


# spec: PIPE-RELEASE-R034.3
def test_an_empty_range_still_renders_valid_notes() -> None:
    # spec: PIPE-RELEASE-R034.3
    text = notes.render("3.4.0", "v3.3.5", "")
    assert "## Release 3.4.0" in text
    assert "_No conventional commits in this range._" in text


# spec: PIPE-RELEASE-R034.3
def test_the_cli_writes_the_notes_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-RELEASE-R034.3
    out = tmp_path / "notes.md"
    monkeypatch.setattr(sys, "stdin", io.StringIO(_records(FEAT)))
    assert notes.main(["--version", "3.4.0", "--output", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("## Release 3.4.0")
    assert capsys.readouterr().out == ""
