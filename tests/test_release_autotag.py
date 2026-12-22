"""A green version bump on main tags itself (PIPE-RELEASE-R018.3) with a fake HTTP layer."""

from __future__ import annotations

import io
import json
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import release_autotag  # noqa: E402

SHA = "a" * 40
REPO = "Org/demo-mcp"


def _http_error(
    url: str, code: int, headers: dict[str, str] | None = None, body: bytes = b"{}"
) -> urllib.error.HTTPError:
    message = Message()
    for name, value in (headers or {}).items():
        message[name] = value
    return urllib.error.HTTPError(url, code, "error", message, io.BytesIO(body))


class FakeApi:
    """Tags, index releases and the writes the script makes."""

    def __init__(
        self,
        tags: set[str],
        published: set[str] | None,
        ref_conflict: bool = False,
        checks: dict[str, str] | None = None,
    ) -> None:
        self.tags, self.published, self.ref_conflict = set(tags), published, ref_conflict
        self.checks = {"auto-tag": "in_progress"} if checks is None else checks
        self.writes: list[tuple[str, dict]] = []

    def __call__(self, url: str, token: str | None = None, data: dict | None = None) -> bytes:
        if data is not None:
            assert token == "tok"
            self.writes.append((url, data))
            if url.endswith("/git/tags"):
                return json.dumps({"sha": "b" * 40}).encode()
            if self.ref_conflict:
                raise _http_error(url, 422)
            self.tags.add(data["ref"].removeprefix("refs/tags/"))
            return b"{}"
        if "/git/matching-refs/tags/v" in url:
            return json.dumps([{"ref": f"refs/tags/{tag}"} for tag in sorted(self.tags)]).encode()
        if f"/commits/{SHA}/check-runs" in url:
            assert token == "tok", "an anonymous read shares the rate limit of the runner's address"
            runs = [{"name": name, "status": "completed", "conclusion": end} for name, end in self.checks.items()]
            return json.dumps({"total_count": len(runs), "check_runs": runs}).encode()
        if url.startswith("https://pypi.org/pypi/demo-mcp/json"):
            if self.published is None:
                raise _http_error(url, 404)
            return json.dumps({"releases": {version: [] for version in self.published}}).encode()
        raise AssertionError(f"unexpected request {url}")


def _project(tmp_path: Path, version: str) -> Path:
    (tmp_path / "pyproject.toml").write_text(f'[project]\nname = "demo_mcp"\nversion = "{version}"\n', encoding="utf-8")
    return tmp_path


@pytest.mark.spec("PIPE-RELEASE-R018.3")
def test_a_new_green_version_is_tagged_on_the_pushed_commit(tmp_path: Path) -> None:
    api = FakeApi({"v1.2.3", "v1.2.4"}, {"1.2.3", "1.2.4"})
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api) == "v1.3.0"
    (tag_url, tag), (ref_url, ref) = api.writes
    assert tag_url == f"https://api.github.com/repos/{REPO}/git/tags"
    assert tag == {"tag": "v1.3.0", "message": "Release v1.3.0", "object": SHA, "type": "commit"}
    assert ref_url == f"https://api.github.com/repos/{REPO}/git/refs"
    assert ref == {"ref": "refs/tags/v1.3.0", "sha": "b" * 40}
    # A first release of a project the index does not know yet is tagged too.
    first = FakeApi(set(), None)
    assert release_autotag.run(_project(tmp_path, "0.1.0"), REPO, SHA, "tok", first) == "v0.1.0"


@pytest.mark.spec("PIPE-RELEASE-R018.3")
@pytest.mark.parametrize(
    ("version", "tags", "published", "reason"),
    [
        ("1.2.4", {"v1.2.4"}, {"1.2.3"}, "tag v1.2.4 already exists"),
        ("1.2.4", {"v1.2.3"}, {"1.2.3", "1.2.4"}, "already serves 1.2.4"),
        ("2.0.0rc1", set(), set(), "not MAJOR.MINOR.PATCH"),
    ],
)
def test_an_existing_tag_a_published_version_or_a_lagging_main_is_not_tagged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], version: str, tags: set[str], published: set[str], reason: str
) -> None:
    api = FakeApi(tags, published)
    assert release_autotag.run(_project(tmp_path, version), REPO, SHA, "tok", api) == ""
    assert api.writes == []
    assert reason in capsys.readouterr().out


@pytest.mark.spec("PIPE-RELEASE-R018.5")
@pytest.mark.parametrize(
    ("version", "tags", "published", "highest"),
    [
        # Main lags a tag that carried a newer version: tagging would move latest back.
        ("0.3.9", {"v0.3.8", "v0.4.0"}, {"0.3.8", "0.4.0"}, "0.4.0"),
        # The index serves a release the tags do not know (published from elsewhere).
        ("2.4.20", {"v2.4.19"}, {"2.4.19", "2.5.0"}, "2.5.0"),
    ],
)
def test_a_version_below_the_highest_released_is_refused_with_both_numbers(
    tmp_path: Path, version: str, tags: set[str], published: set[str], highest: str
) -> None:
    api = FakeApi(tags, published)
    with pytest.raises(release_autotag.Refused) as raised:
        release_autotag.run(_project(tmp_path, version), REPO, SHA, "tok", api)
    assert f"refusing {version}" in str(raised.value) and highest in str(raised.value)
    assert api.writes == []


@pytest.mark.spec("PIPE-RELEASE-R018.5")
def test_a_refused_main_exits_non_zero_with_an_empty_tag_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GH_TOKEN", "tok")
    api = FakeApi({"v2.4.19"}, {"2.4.19", "2.5.0"})
    original = release_autotag.run
    monkeypatch.setattr(release_autotag, "run", lambda *args: original(*args, api))
    project = _project(tmp_path, "2.4.20")
    code = release_autotag.main(["--root", str(project), "--repository", REPO, "--sha", SHA])
    assert code == 1 and output.read_text() == "tag=\n"
    printed = capsys.readouterr().out
    assert "::error::refusing 2.4.20" in printed and "2.5.0" in printed
    assert api.writes == []


@pytest.mark.spec("PIPE-RELEASE-R018.3")
def test_a_concurrently_created_tag_is_a_no_op(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    api = FakeApi({"v1.0.0"}, {"1.0.0"}, ref_conflict=True)
    assert release_autotag.run(_project(tmp_path, "1.0.1"), REPO, SHA, "tok", api) == ""
    assert "created concurrently" in capsys.readouterr().out


@pytest.mark.spec("PIPE-RELEASE-R018.3")
def test_the_newest_release_compares_numerically_and_ignores_other_tags() -> None:
    assert release_autotag.newest_release({"v1.9.0", "v1.10.0", "vnext", "legacy-2.0"}, {"1.2.0rc1"}) == "1.10.0"
    assert release_autotag.newest_release(set(), set()) is None


@pytest.mark.spec("PIPE-RELEASE-R018.3")
def test_main_writes_the_tag_output_and_refuses_without_a_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert release_autotag.main(["--root", str(tmp_path), "--repository", REPO, "--sha", SHA]) == 1
    monkeypatch.setenv("GH_TOKEN", "tok")
    assert release_autotag.main(["--root", str(tmp_path), "--repository", REPO, "--sha", "short"]) == 1
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\ndynamic = ["version"]\n', encoding="utf-8")
    assert release_autotag.main(["--root", str(tmp_path), "--repository", REPO, "--sha", SHA]) == 0
    assert output.read_text(encoding="utf-8") == "tag=\n"


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize("end", ["failure", "cancelled", "timed_out"])
def test_a_commit_with_a_failed_or_cancelled_check_is_never_tagged(tmp_path: Path, end: str) -> None:
    api = FakeApi({"v1.2.3"}, {"1.2.3"}, checks={"lint": "success", "other / suite": end})
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api) == ""
    assert api.writes == []


@pytest.mark.spec("PIPE-RELEASE-R018.4")
def test_a_commit_whose_other_checks_all_succeeded_is_tagged(tmp_path: Path) -> None:
    api = FakeApi({"v1.2.3"}, {"1.2.3"}, checks={"lint": "success", "docs": "skipped", "x": "neutral"})
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api) == "v1.3.0"


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize(
    "answer",
    [
        {"message": "Not Found"},
        {"total_count": 0, "check_runs": []},
        {"total_count": 2, "check_runs": [{"name": "lint", "status": "completed", "conclusion": "success"}]},
    ],
)
def test_an_incomplete_check_read_is_an_error_and_never_no_failed_checks(tmp_path: Path, answer: dict) -> None:
    api = FakeApi({"v1.2.3"}, {"1.2.3"})

    def request(url: str, token: str | None = None, data: dict | None = None) -> bytes:
        return json.dumps(answer).encode() if "/check-runs" in url else api(url, token, data)

    with pytest.raises((KeyError, ValueError)):
        release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", request)
    assert api.writes == []


class Limited:
    """A server that refuses the first requests and then answers."""

    def __init__(self, *errors: urllib.error.HTTPError) -> None:
        self.errors, self.waits = list(errors), []

    def __call__(self, url: str, token: str | None = None, data: dict | None = None) -> bytes:
        if self.errors:
            raise self.errors.pop(0)
        return b"answer"

    def patient(self, budget: int = release_autotag.RETRY_BUDGET) -> release_autotag.PatientRequest:
        return release_autotag.PatientRequest(self, self.waits.append, lambda: 1000.0, budget)


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize(
    ("code", "headers", "body", "wait"),
    [
        (429, {"Retry-After": "7"}, b"{}", 7),
        (403, {"Retry-After": "9"}, b"{}", 9),
        (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1030"}, b"{}", 31),
        (403, {}, b'{"message": "API rate limit exceeded"}', release_autotag.DEFAULT_WAIT),
    ],
)
def test_a_rate_limited_request_is_repeated_after_the_wait_the_answer_names(
    code: int, headers: dict[str, str], body: bytes, wait: int
) -> None:
    server = Limited(_http_error("u", code, headers, body))
    assert server.patient()("u", "tok") == b"answer"
    assert server.waits == [wait]


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize(
    "error",
    [
        _http_error("u", 403, {"X-RateLimit-Remaining": "4999"}, b'{"message": "Resource not accessible"}'),
        _http_error("u", 404),
        _http_error("u", 500, {"Retry-After": "1"}),
    ],
)
def test_any_other_error_stops_the_job_at_once(error: urllib.error.HTTPError) -> None:
    server = Limited(error)
    with pytest.raises(urllib.error.HTTPError):
        server.patient()("u", "tok")
    assert server.waits == []


@pytest.mark.spec("PIPE-RELEASE-R018.4")
def test_the_waits_of_one_run_stay_inside_the_budget() -> None:
    limits = [_http_error("u", 429, {"Retry-After": "40"}) for _ in range(3)]
    server = Limited(*limits)
    with pytest.raises(urllib.error.HTTPError):
        server.patient(budget=100)("u", "tok")
    assert server.waits == [40, 40]
    # The whole budget and the job's other steps fit in the job's 10 minutes.
    assert release_autotag.RETRY_BUDGET <= 5 * 60
