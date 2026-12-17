"""release-candidate: an upload is refused unless a passing evidence file vouches for every file's bytes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pipelines_hooks.release import candidate

COMMIT = "a" * 40


def _evidence(files: dict[str, bytes], *, commit: str = COMMIT, failed: str | None = None, passed: bool = True) -> dict:
    return {
        "schema": 1,
        "passed": passed,
        "manifest": [
            {
                "name": name.split("-")[0],
                "version": "1.0.0",
                "sha256": hashlib.sha256(data).hexdigest(),
                "commit": commit,
            }
            for name, data in files.items()
        ],
        "image": {"digest": "sha256:" + "b" * 64},
        "checks": [{"name": "restart-read", "passed": True}, {"name": "withdrawal", "passed": failed != "withdrawal"}],
    }


@pytest.fixture
def release(tmp_path: Path) -> tuple[Path, list[Path], dict[str, bytes]]:
    data = {"arbora-1.0.0-py3-none-any.whl": b"arbora bytes", "medulla-1.0.0-py3-none-any.whl": b"medulla bytes"}
    files = []
    for name, content in data.items():
        (tmp_path / name).write_bytes(content)
        files.append(tmp_path / name)
    return tmp_path, files, data


def _write(directory: Path, evidence: object) -> Path:
    path = directory / "evidence.json"
    path.write_text(json.dumps(evidence), encoding="utf-8")
    return path


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_the_tested_bytes_of_the_commit_are_allowed(release) -> None:
    directory, files, data = release
    assert candidate.check(_write(directory, _evidence(data)), COMMIT, files) == []


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_one_changed_byte_refuses_the_file(release) -> None:
    directory, files, data = release
    evidence = _write(directory, _evidence(data))
    files[0].write_bytes(b"arbora bytes!")
    problems = candidate.check(evidence, COMMIT, files)
    assert len(problems) == 1 and "arbora-1.0.0" in problems[0] and "not the tested bytes" in problems[0]


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_a_file_the_evidence_does_not_list_is_refused(release) -> None:
    directory, files, data = release
    extra = directory / "overstory-1.0.0-py3-none-any.whl"
    extra.write_bytes(b"never tested")
    problems = candidate.check(_write(directory, _evidence(data)), COMMIT, [*files, extra])
    assert [p for p in problems if "overstory" in p]


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_evidence_for_another_commit_is_refused(release) -> None:
    directory, files, data = release
    problems = candidate.check(_write(directory, _evidence(data, commit="c" * 40)), COMMIT, files)
    assert len(problems) == 2 and all("not " + COMMIT[:12] in p for p in problems)


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_a_failing_check_refuses_everything_even_when_the_flag_says_passed(release) -> None:
    directory, files, data = release
    problems = candidate.check(_write(directory, _evidence(data, failed="withdrawal")), COMMIT, files)
    assert problems == ["checks that did not pass: withdrawal"]


@pytest.mark.spec("PIPE-RELEASE-R029.4")
@pytest.mark.parametrize(
    "evidence",
    [
        {"schema": 2},
        {"schema": 1, "manifest": [], "checks": [{"name": "x", "passed": True}], "passed": True},
        {"schema": 1, "manifest": [{"name": "a"}], "checks": [{"name": "x", "passed": True}], "passed": True},
        {
            "schema": 1,
            "manifest": [{"name": "a", "version": "1", "sha256": "0" * 64, "commit": COMMIT}],
            "checks": [],
            "passed": True,
        },
    ],
)
def test_an_unusable_evidence_file_refuses(release, evidence: object) -> None:
    directory, files, _ = release
    assert candidate.check(_write(directory, evidence), COMMIT, files)


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_a_missing_or_unreadable_evidence_file_refuses(release) -> None:
    directory, files, _ = release
    assert candidate.check(directory / "absent.json", COMMIT, files)
    (directory / "bad.json").write_text("{", encoding="utf-8")
    assert candidate.check(directory / "bad.json", COMMIT, files)
    assert candidate.check(directory / "bad.json", "", files) == ["no commit given"]


@pytest.mark.spec("PIPE-RELEASE-R029.4")
def test_the_command_exits_one_on_a_refusal_and_zero_on_success(release, capsys: pytest.CaptureFixture[str]) -> None:
    directory, files, data = release
    evidence = _write(directory, _evidence(data))
    args = ["check", "--evidence", str(evidence), "--commit", COMMIT, *map(str, files)]
    assert candidate.main(args) == 0
    files[1].write_bytes(b"other")
    assert candidate.main(args) == 1
    assert "REFUSED" in capsys.readouterr().out
