"""The post-publish wait polls both PyPI indexes for the exact version and names the lagging one (PIPE-RELEASE-R012.3)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import wait_for_pypi_version as wait  # noqa: E402


def _index(json_ready: bool, simple_files: list[str]):
    def get(url: str, headers: dict[str, str]) -> str:
        if url.endswith("/json"):
            return "{}" if json_ready else ""
        return json.dumps({"files": [{"filename": name} for name in simple_files]}) if simple_files else ""

    return get


FILES = ["meristem-6.1.0-py3-none-any.whl", "meristem-6.1.1-py3-none-any.whl", "meristem-6.1.1.tar.gz"]


@pytest.mark.spec("PIPE-RELEASE-R012.3")
def test_both_indexes_must_list_the_exact_version() -> None:
    assert wait.missing_from("meristem", "6.1.1", _index(True, FILES)) == []
    assert wait.missing_from("meristem", "6.1.1", _index(True, FILES[:1])) == ["simple"]
    assert wait.missing_from("meristem", "6.1.1", _index(False, FILES)) == ["json"]
    assert wait.missing_from("meristem", "6.1", _index(True, FILES)) == ["simple"]


@pytest.mark.spec("PIPE-RELEASE-R012.3")
def test_the_wait_succeeds_once_the_simple_index_catches_up_and_fails_naming_the_lagging_index() -> None:
    calls = {"n": 0}

    def lagging(url: str, headers: dict[str, str]) -> str:
        calls["n"] += 1
        return _index(True, FILES if calls["n"] > 6 else FILES[:1])(url, headers)

    now = {"t": 0.0}
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now["t"] += seconds

    assert wait.wait("meristem", "6.1.1", 600, 15, lagging, sleep, lambda: now["t"]) == []
    assert sleeps
    now["t"] = 0.0
    assert wait.wait("meristem", "6.1.1", 60, 15, _index(True, FILES[:1]), sleep, lambda: now["t"]) == ["simple"]


@pytest.mark.spec("PIPE-RELEASE-R012.3")
def test_the_action_calls_the_script_and_the_failure_says_index_not_updated(capsys: pytest.CaptureFixture[str]) -> None:
    action = (ROOT / ".github/actions/wait-for-pypi-version/action.yml").read_text(encoding="utf-8")
    assert "scripts/wait_for_pypi_version.py" in action
    assert wait.main.__module__ == "wait_for_pypi_version"
    assert "index not updated" in (ROOT / "scripts/wait_for_pypi_version.py").read_text(encoding="utf-8")
