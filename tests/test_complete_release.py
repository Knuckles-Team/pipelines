"""PIPE-RELEASE-R018.10: a published version always gets its GitHub release."""

from __future__ import annotations

import importlib.util
import json
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError

import pytest
import yaml

ROOT = Path(__file__).parents[1]
ACTION = ROOT / ".github/actions/complete-version-release"
COMMIT, OTHER = "a" * 40, "b" * 40
REPO = "/repos/Example/package"
RELEASE = REPO + "/releases/tags/v1.2.3"
pytestmark = pytest.mark.spec("PIPE-RELEASE-R018.10")


class GitHub:
    """An in-memory GitHub: one tag, its releases, and the answer to a create."""

    def __init__(self, *, tag: str | None = COMMIT, released: bool = False, answer: int = 201) -> None:
        self.tag, self.released, self.answer = tag, released, answer
        self.created: list[dict] = []
        self.release_status = 404

    def open(self, request, *, timeout):
        assert timeout == 15 and request.headers["Authorization"] == "Bearer fixture-token"
        path = request.full_url.removeprefix("https://api.github.com")
        if request.get_method() == "POST":
            assert path == REPO + "/releases"
            self.created.append(json.loads(request.data))
            if self.answer != 201:
                self.released = self.released or self.answer == 422
                raise HTTPError(request.full_url, self.answer, "fixture", {}, None)
            return BytesIO(b"{}")
        if path == RELEASE and not self.released:
            raise HTTPError(path, self.release_status, "fixture", {}, None)
        if path == REPO + "/git/ref/tags/v1.2.3" and self.tag is None:
            raise HTTPError(path, 404, "fixture", {}, None)
        target = {"ref": "refs/tags/v1.2.3", "object": {"type": "commit", "sha": self.tag}}
        return BytesIO(json.dumps({REPO: {}, RELEASE: {}}.get(path, target)).encode())


@pytest.fixture
def run(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("complete_release", ACTION / "complete_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "example-package"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    for key, value in {
        "RELEASE_TOKEN": "fixture-token",
        "RELEASE_API_URL": "https://api.github.com",
        "RELEASE_REPOSITORY": "Example/package",
        "RELEASE_TAG": "v1.2.3",
        "EXPECTED_COMMIT": COMMIT,
    }.items():
        monkeypatch.setenv(key, value)

    def start(github: GitHub) -> int:
        for owner in (module, module.api):
            monkeypatch.setattr(owner, "build_opener", lambda *_args: github)
        return module.main()

    return start


def test_a_missing_release_is_created_for_the_tag_without_a_commit(run):
    github = GitHub()
    assert run(github) == 0
    [document] = github.created
    assert document["tag_name"] == "v1.2.3" and "target_commitish" not in document
    assert "https://pypi.org/project/example-package/1.2.3/" in document["body"] and COMMIT in document["body"]


def test_an_existing_release_stays_unchanged(run):
    github = GitHub(released=True)
    assert run(github) == 0 and github.created == []


def test_a_release_created_by_another_run_at_the_same_moment_is_accepted(run):
    assert run(GitHub(answer=422)) == 0


@pytest.mark.parametrize(
    ("github", "message"),
    [
        (GitHub(tag=None), "does not exist"),
        (GitHub(tag=OTHER), "another commit"),
        (GitHub(answer=403), "HTTP 403"),
    ],
)
def test_an_absent_or_foreign_tag_and_a_refusal_stop_the_step(run, capsys, github, message):
    assert run(github) == 1
    error = capsys.readouterr().err
    assert message in error and "fixture-token" not in error


def test_an_unreadable_release_is_no_absent_release(run):
    github = GitHub()
    github.release_status = 500
    assert run(github) == 1 and github.created == []


def test_a_tag_that_is_no_version_is_refused(run, monkeypatch):
    monkeypatch.setenv("RELEASE_TAG", "main")
    github = GitHub()
    assert run(github) == 1 and github.created == []


def test_a_run_that_finds_the_version_published_completes_the_release():
    release = yaml.safe_load((ROOT / ".github/workflows/package_release.yml").read_text(encoding="utf-8"))
    jobs = release["jobs"]
    step = jobs["complete"]["steps"][-1]
    assert step["name"] == "Complete the GitHub release"
    assert jobs["complete"]["needs"] == ["build"]
    assert jobs["complete"]["if"] == "needs.build.outputs.published == 'true' && fromJSON(inputs.package).root"
    assert jobs["publish"]["if"] == "needs.build.outputs.published != 'true'"
    assert step["with"]["tag"] == "${{ inputs.release-tag || github.ref_name }}"
