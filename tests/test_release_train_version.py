"""PIPE-RELEASE-R034: the train's version planning is pure, deterministic and refuses bad input."""

from __future__ import annotations

import configparser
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


# spec: PIPE-RELEASE-R034.1
def test_the_overlay_stamps_pep440_dev_versions_and_never_commits(tmp_path: Path) -> None:
    # spec: PIPE-RELEASE-R034.1
    repo = tmp_path / "repo.cfg"
    repo.write_text(
        "[bumpversion]\n"
        "current_version = 3.3.5\n"
        "commit = True\n"
        "tag = True\n"
        "parse = (?P<major>\\d+)\\.(?P<minor>\\d+)\\.(?P<patch>\\d+)(?:-(?P<release>dev))?\n"
        "serialize =\n"
        "\t{major}.{minor}.{patch}-{release}\n"
        "\t{major}.{minor}.{patch}\n"
        "\n"
        "[bumpversion:part:release]\n"
        "optional_value = final\n"
        "values =\n"
        "\tdev\n"
        "\tfinal\n"
        "\n"
        "[bumpversion:file:Cargo.toml]\n"
        'search = version = "{current_version}"\n'
        'replace = version = "{new_version}"\n',
        encoding="utf-8",
    )
    out = tmp_path / "overlay.cfg"
    version.overlay(str(repo), str(out))
    parsed = configparser.ConfigParser()
    parsed.read(out, encoding="utf-8")
    base = parsed["bumpversion"]
    assert base["current_version"] == "3.3.5"
    assert base["commit"] == "False" and base["tag"] == "False"
    # The dev-aware parse keeps the dev suffix in either spelling; the serialize pair writes
    # the semver spelling the package manifests require and keeps a plain version plain.
    assert re.compile(base["parse"]).match("3.4.0.dev17")
    assert re.compile(base["parse"]).match("3.4.0-dev17")
    assert re.compile(base["parse"]).match("3.4.0")
    serialize = [line.strip() for line in base["serialize"].splitlines() if line.strip()]
    assert serialize == ["{major}.{minor}.{patch}-dev{dev}", "{major}.{minor}.{patch}"]
    # Adversarial: the dev line must not write the PEP 440 dot form (a manifest refuses it),
    # and the plain line must stay last so a plain version never serializes with a dev suffix.
    assert ".dev" not in serialize[0]
    assert serialize[-1] == "{major}.{minor}.{patch}"
    # The part sections a dev stamp does not need are dropped; the file sections are verbatim.
    assert not [name for name in parsed.sections() if name.startswith("bumpversion:part")]
    assert parsed["bumpversion:file:Cargo.toml"]["search"] == 'version = "{current_version}"'
    assert parsed["bumpversion:file:Cargo.toml"]["replace"] == 'version = "{new_version}"'


# spec: PIPE-RELEASE-R034.1
def test_the_overlay_refuses_a_config_without_a_version_section(tmp_path: Path) -> None:
    # spec: PIPE-RELEASE-R034.1
    empty = tmp_path / "empty.cfg"
    empty.write_text("[other]\nx = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no \\[bumpversion\\] section"):
        version.overlay(str(empty), str(tmp_path / "out.cfg"))


# spec: PIPE-RELEASE-R034.2
def test_the_cli_prints_one_verdict_and_refuses_with_two(capsys: pytest.CaptureFixture[str]) -> None:
    # spec: PIPE-RELEASE-R034.2
    assert version.main(["next", "--current-version", "3.3.5", "--kind", "minor"]) == 0
    assert capsys.readouterr().out.strip() == "3.4.0"
    assert version.main(["next", "--current-version", "3.3", "--kind", "patch"]) == 2
    assert "::error::" in capsys.readouterr().err
    assert version.main(["dev", "--current-version", "3.3.5", "--kind", "none", "--count", "2"]) == 0
    assert capsys.readouterr().out.strip() == "3.3.6.dev2"
