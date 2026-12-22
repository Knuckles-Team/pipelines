"""A green version bump on main is planned, then tagged (PIPE-RELEASE-R018.3 to R018.6), over a fake HTTP layer."""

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
OTHER = "c" * 40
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
        tagged: str = OTHER,
    ) -> None:
        self.tags, self.published, self.ref_conflict = set(tags), published, ref_conflict
        #: The commit every standing tag names, through an annotated tag object.
        self.tagged = tagged
        self.checks = {"release-plan": "in_progress"} if checks is None else checks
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
            target = {"type": "tag", "sha": "b" * 40}
            return json.dumps([{"ref": f"refs/tags/{tag}", "object": target} for tag in sorted(self.tags)]).encode()
        if url.endswith(f"/git/tags/{'b' * 40}"):
            return json.dumps({"object": {"type": "commit", "sha": self.tagged}}).encode()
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
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api, create="v1.3.0") == "v1.3.0"
    (tag_url, tag), (ref_url, ref) = api.writes
    assert tag_url == f"https://api.github.com/repos/{REPO}/git/tags"
    assert tag == {"tag": "v1.3.0", "message": "Release v1.3.0", "object": SHA, "type": "commit"}
    assert ref_url == f"https://api.github.com/repos/{REPO}/git/refs"
    assert ref == {"ref": "refs/tags/v1.3.0", "sha": "b" * 40}
    # A first release of a project the index does not know yet is tagged too.
    first = FakeApi(set(), None)
    assert release_autotag.run(_project(tmp_path, "0.1.0"), REPO, SHA, "tok", first, create="v0.1.0") == "v0.1.0"


@pytest.mark.spec("PIPE-RELEASE-R018.6")
def test_the_plan_names_the_tag_and_creates_nothing(tmp_path: Path) -> None:
    api = FakeApi({"v1.2.4"}, {"1.2.4"})
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api) == "v1.3.0"
    assert api.writes == []


@pytest.mark.spec("PIPE-RELEASE-R018.6")
@pytest.mark.parametrize("create", ["", "v1.3.0"])
def test_a_tag_that_already_stands_on_the_commit_continues_its_release(tmp_path: Path, create: str) -> None:
    # The publish job failed after its tag: the next attempt needs no new version.
    api = FakeApi({"v1.3.0"}, {"1.2.4"}, tagged=SHA)
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api, create=create) == "v1.3.0"
    assert api.writes == []


@pytest.mark.spec("PIPE-RELEASE-R018.6")
def test_the_created_tag_carries_the_version_of_the_checked_files_not_of_the_checkout(tmp_path: Path) -> None:
    api = FakeApi({"v1.2.4"}, {"1.2.4"})
    root = _project(tmp_path, "1.2.4")
    assert release_autotag.run(root, REPO, SHA, "tok", api, create="v1.3.0") == "v1.3.0"
    assert api.writes[1][1]["ref"] == "refs/tags/v1.3.0"


@pytest.mark.spec("PIPE-RELEASE-R018.6")
def test_a_tag_on_another_commit_without_its_release_is_a_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    api = FakeApi({"v1.3.0"}, {"1.2.4"})
    assert release_autotag.run(_project(tmp_path, "1.3.0"), REPO, SHA, "tok", api) == ""
    assert "::warning::tag v1.3.0 already exists on another commit" in capsys.readouterr().out


@pytest.mark.spec("PIPE-RELEASE-R018.6")
@pytest.mark.parametrize(("version", "code"), [("1.3.0", 0), ("1.2.4", 1)])
def test_the_publish_job_stops_unless_the_planned_tag_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: str, code: int
) -> None:
    api = FakeApi({"v1.2.4"}, {"1.2.4"})
    monkeypatch.setenv("GH_TOKEN", "tok")
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.setattr(release_autotag, "PatientRequest", lambda: api)
    root = str(_project(tmp_path, version))
    argv = ["--root", root, "--repository", REPO, "--sha", SHA, "--create", f"v{version}"]
    assert release_autotag.main(argv) == code
    assert bool(api.writes) is (code == 0)


@pytest.mark.spec("PIPE-RELEASE-R018.3")
@pytest.mark.parametrize(
    ("version", "tags", "published", "reason"),
    [
        ("1.2.4", {"v1.2.4"}, {"1.2.3"}, "tag v1.2.4 already exists"),
        ("1.2.4", {"v1.2.3"}, {"1.2.3", "1.2.4"}, "already serves 1.2.4"),
        ("2.0.0rc1", set(), set(), "not MAJOR.MINOR.PATCH"),
    ],
)
def test_an_existing_tag_and_a_published_version_are_not_tagged(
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
    assert "(VERSION_BELOW_RELEASED)" in str(raised.value)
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
    monkeypatch.setattr(release_autotag, "run", lambda *args, **options: original(*args, api, **options))
    project = _project(tmp_path, "2.4.20")
    code = release_autotag.main(["--root", str(project), "--repository", REPO, "--sha", SHA])
    assert code == 1 and output.read_text() == "tag=\n"
    printed = capsys.readouterr().out
    assert "::error::refusing 2.4.20" in printed and "2.5.0" in printed
    assert api.writes == []


@pytest.mark.spec("PIPE-RELEASE-R018.3")
def test_a_concurrently_created_tag_is_a_no_op(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    api = FakeApi({"v1.0.0"}, {"1.0.0"}, ref_conflict=True)
    assert release_autotag.run(_project(tmp_path, "1.0.1"), REPO, SHA, "tok", api, create="v1.0.1") == ""
    assert "created concurrently" in capsys.readouterr().out


@pytest.mark.spec("PIPE-RELEASE-R018.5")
def test_a_yanked_version_counts_as_released_and_a_version_past_it_or_a_first_release_passes() -> None:
    document = {"releases": {"2.4.0": [{"yanked": False}], "2.5.0": [{"yanked": True}]}}
    published = release_autotag.index_versions("example-connector", lambda _url: json.dumps(document).encode())
    with pytest.raises(release_autotag.Refused):
        release_autotag.decide("2.4.1", {"v2.4.0"}, published)
    assert release_autotag.decide("2.5.0", {"v2.4.0"}, published)[0] is None
    assert release_autotag.decide("2.5.1", {"v2.4.0"}, published)[0] == "v2.5.1"
    assert release_autotag.decide("2.6.0", {"v2.4.0", "v2.5.0"}, published)[0] == "v2.6.0"
    assert release_autotag.decide("0.1.0", set(), set())[0] == "v0.1.0"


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


HEAD = "d" * 40
OWN = "pipeline / release-gates / gates / gates"
GREEN = {"pipeline / pr / gates / gates": "success", "pipeline / CI required": "success"}


class GateApi:
    """A pushed commit, the pull requests that brought it, their files, trees and check runs."""

    def __init__(self, own: dict[str, str], pull: dict[str, str], **facts) -> None:
        self.checks = {SHA: own, HEAD: pull}
        self.trees = {SHA: "tree", HEAD: facts.get("tree", "tree")}
        self.merged = facts.get("merged", "2026-12-21T10:00:00Z")
        self.files = facts.get("files", ["pyproject.toml"])
        self.pulls = facts.get("pulls", 1)

    def __call__(self, url: str, token: str | None = None, data: dict | None = None) -> bytes:
        assert token == "tok" and data is None
        path, _, query = url.removeprefix(f"https://api.github.com/repos/{REPO}/").partition("?")
        if path.endswith("/check-runs"):
            checks = self.checks[path.split("/")[1]]
            runs = [{"name": name, "status": "completed", "conclusion": end} for name, end in checks.items()]
            return json.dumps({"total_count": len(runs), "check_runs": runs}).encode()
        if path == f"commits/{SHA}/pulls":
            pull = {"number": 7, "merged_at": self.merged, "head": {"sha": HEAD}}
            return json.dumps([pull] * self.pulls).encode()
        if path == "pulls/7/files":
            start = (int(query.rpartition("page=")[2]) - 1) * 100
            return json.dumps([{"filename": name} for name in self.files[start : start + 100]]).encode()
        return json.dumps({"tree": {"sha": self.trees[path.removeprefix("git/commits/")]}}).encode()


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize(
    ("own", "pull", "facts", "expected"),
    [
        ({"x": "success"}, GREEN, {}, True),
        ({"x": "success"}, GREEN, {"files": [f"docs/{n}.md" for n in range(100)] + ["pyproject.toml"]}, True),
        ({OWN: "success"}, {}, {"pulls": 0}, True),
        # A push straight to main: its three checks of the main suite are not the gates.
        ({"pipeline / main / tests": "success"}, {}, {"pulls": 0}, False),
        ({OWN: "failure"}, {}, {"pulls": 0}, False),
        ({"x": "success"}, {"pipeline / pr / gates / gates": "failure"}, {}, False),
        ({"x": "success"}, {**GREEN, "other / gates / gates": "cancelled"}, {}, False),
        ({"x": "success"}, {"pipeline / pr / some-gates / gates": "success"}, {}, False),
        ({"x": "success"}, GREEN, {"tree": "other"}, False),
        ({"x": "success"}, GREEN, {"merged": None}, False),
        # The version was pushed past the gates before; this pull request only changed a page.
        ({"x": "success"}, GREEN, {"files": ["README.md"]}, False),
    ],
)
def test_the_full_gates_count_only_for_the_same_files_and_the_new_version(
    own: dict, pull: dict, facts: dict, expected: bool
) -> None:
    assert release_autotag.gated(REPO, SHA, "tok", GateApi(own, pull, **facts)) is expected


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize("unread", ["/check-runs", "/pulls?", "/git/commits/", "/files?"])
def test_an_unreadable_gate_answer_is_an_error_and_never_a_green_gate(unread: str) -> None:
    api = GateApi({"x": "success"}, GREEN)

    def request(url: str, token: str | None = None, data: dict | None = None) -> bytes:
        if unread in url:
            raise _http_error(url, 500)
        return api(url, token, data)

    with pytest.raises(urllib.error.HTTPError):
        release_autotag.gated(REPO, SHA, "tok", request)


@pytest.mark.spec("PIPE-RELEASE-R018.4")
@pytest.mark.parametrize(("own", "answer"), [({OWN: "success"}, "true"), ({"x": "success"}, "false")])
def test_the_gate_answer_is_written_for_the_pipeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, own: dict, answer: str
) -> None:
    monkeypatch.setenv("GH_TOKEN", "tok")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setattr(release_autotag, "PatientRequest", lambda: GateApi(own, {}, pulls=0))
    assert release_autotag.main(["--gated", "--repository", REPO, "--sha", SHA]) == 0
    assert (tmp_path / "out").read_text(encoding="utf-8") == f"gated={answer}\n"
