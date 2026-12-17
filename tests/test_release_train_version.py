"""PIPE-RELEASE-R034: the train's version planning is pure, deterministic and refuses bad input."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import release_train_version as version

FEAT = "aaa111\x1ffeat(engine): add the train\n"
FIX = "bbb222\x1ffix(ci): stamp dev versions\n"
PERF = "ccc333\x1fperf(wheels): faster folds\n"
CHORE = "ddd444\x1fchore: tidy\n"
BREAKING = "eee555\x1frefactor: move the CLI\n\nBREAKING CHANGE: the flags moved.\n"
BANG = "fff666\x1ffeat!:\n\nremoved the legacy alias\n"
DASH_BREAKING = "ggg777\x1ffeat:\n\nBREAKING-CHANGE: gone\n"
SCOPED_BANG = "hhh888\x1ffeat(api)!: new shape\n"


def _records(*messages: str) -> str:
    return "\x00".join(messages) + "\x00"


# spec: PIPE-RELEASE-R034.1
def test_the_kind_is_the_highest_bump_in_the_range() -> None:
    # spec: PIPE-RELEASE-R034.1
    assert version.classify(_records(FEAT)) == "minor"
    assert version.classify(_records(FIX)) == "patch"
    assert version.classify(_records(PERF)) == "patch"
    assert version.classify(_records(CHORE)) == "none"
    assert version.classify(_records(FEAT, FIX)) == "minor"
    assert version.classify(_records(FIX, PERF)) == "patch"
    assert version.classify(_records(BREAKING)) == "major"
    assert version.classify(_records(BANG)) == "major"
    assert version.classify(_records(DASH_BREAKING)) == "major"
    assert version.classify(_records(SCOPED_BANG)) == "major"
    assert version.classify(_records(FEAT, BREAKING)) == "major"
    assert version.classify("") == "none"


# spec: PIPE-RELEASE-R034.1
def test_records_split_on_nul_and_keep_the_sha() -> None:
    # spec: PIPE-RELEASE-R034.1
    parsed = version.records(_records(FEAT, FIX))
    assert [sha for sha, _ in parsed] == ["aaa111", "bbb222"]
    assert parsed[0][1].startswith("feat(engine)")


# spec: PIPE-RELEASE-R034.2
def test_the_next_version_follows_bumpversion_arithmetic() -> None:
    # spec: PIPE-RELEASE-R034.2
    assert version.next_version("3.3.5", "major") == "4.0.0"
    assert version.next_version("3.3.5", "minor") == "3.4.0"
    assert version.next_version("3.3.5", "patch") == "3.3.6"
    assert version.next_version("0.0.1", "major") == "1.0.0"


# spec: PIPE-RELEASE-R034.2
def test_a_bad_current_version_or_a_none_kind_is_refused() -> None:
    # spec: PIPE-RELEASE-R034.2
    with pytest.raises(ValueError, match="not MAJOR.MINOR.PATCH"):
        version.next_version("3.3", "patch")
    with pytest.raises(ValueError, match="does not bump"):
        version.next_version("3.3.5", "none")


# spec: PIPE-RELEASE-R034.1
def test_the_dev_version_is_the_next_stable_base_plus_dev_n() -> None:
    # spec: PIPE-RELEASE-R034.1
    assert version.dev_version("3.3.5", "minor", 17) == "3.4.0.dev17"
    assert version.dev_version("3.3.5", "patch", 0) == "3.3.6.dev0"
    # A range without a bumping kind still flows: the base falls back to the patch bump.
    assert version.dev_version("3.3.5", "none", 4) == "3.3.6.dev4"
    with pytest.raises(ValueError, match="negative"):
        version.dev_version("3.3.5", "patch", -1)


# spec: PIPE-RELEASE-R034.2
def test_the_cli_prints_one_verdict_and_refuses_with_two(capsys: pytest.CaptureFixture[str]) -> None:
    # spec: PIPE-RELEASE-R034.2
    assert version.main(["next", "--current-version", "3.3.5", "--kind", "minor"]) == 0
    assert capsys.readouterr().out.strip() == "3.4.0"
    assert version.main(["next", "--current-version", "3.3", "--kind", "patch"]) == 2
    assert "::error::" in capsys.readouterr().err
    assert version.main(["dev", "--current-version", "3.3.5", "--kind", "none", "--count", "2"]) == 0
    assert capsys.readouterr().out.strip() == "3.3.6.dev2"
