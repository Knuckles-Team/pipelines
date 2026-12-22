"""A release is built, checked, tagged and published in that order, from the same files (PIPE-RELEASE-R018.6)."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import subprocess
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
ACTIONS = ROOT / ".github/actions"
BUILD, FILES, ACTION = (
    ACTIONS / name for name in ("build-python-package", "verify-release-files", "publish-python-package")
)
pytestmark = pytest.mark.spec("PIPE-RELEASE-R018.6")


def _load(name: str, action: Path = ACTION):
    spec = importlib.util.spec_from_file_location(name, action / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pending_files, import_wheel, pace = _load("pending_files"), _load("import_wheel", FILES), _load("new_project_pace")
release_files = _load("release_files", FILES)


def _jobs() -> dict:
    return yaml.safe_load((ROOT / ".github/workflows/package_release.yml").read_text(encoding="utf-8"))["jobs"]


def _action_steps(action: Path) -> list[dict]:
    return yaml.safe_load((action / "action.yml").read_text(encoding="utf-8"))["runs"]["steps"]


def _steps() -> list[dict]:
    """The steps of a release in the order they run: build, import and publish job."""
    return _action_steps(BUILD) + _jobs()["import"]["steps"] + _action_steps(ACTION)


def _step(name: str) -> dict:
    return next(step for step in _steps() if step.get("name") == name)


def test_every_check_passes_before_the_tag_and_the_tag_stands_before_the_upload() -> None:
    names = [step.get("name") for step in _steps()]
    order = [
        "Restore the checked files of an earlier attempt",
        "Build package",
        "Prove wheel runtime readiness",
        "Prove opt-in packaging role closure",
        "Build source distribution",
        "Prove source distribution rebuild",
        "Verify the artifacts match the candidate digests",
        "Compute the release digests",
        "Record the digests of the checked files",
        "Upload Artifact",
        "Import the built wheel",
        "Check the pace of new projects",
        "Tag the checked commit",
        "Verify release tag before publication",
        "Publish package",
    ]
    places = [names.index(name) for name in order]
    assert places == sorted(places)
    # Nothing builds a file after the tag.
    assert not [s["name"] for s in _steps()[places[-3] :] if "uv build" in str(s.get("run"))]


def test_no_other_job_or_step_creates_a_release_tag() -> None:
    creators = [
        path.relative_to(ROOT).as_posix()
        for path in sorted((ROOT / ".github").rglob("*.yml"))
        if "--create" in path.read_text(encoding="utf-8") and "release_autotag.py" in path.read_text(encoding="utf-8")
    ]
    assert creators == [".github/actions/publish-python-package/action.yml"]
    tag = _step("Tag the checked commit")
    assert tag["if"] == "inputs.create-tag != ''"
    assert '--sha "$SOURCE_COMMIT" --create "$RELEASE_TAG"' in tag["run"]
    publish = next(s for s in _jobs()["publish"]["steps"] if s["name"] == "Publish and release")
    # Only the repository's own package is named by the tag, and a pushed tag is never created again.
    assert publish["with"]["create-tag"] == "${{ fromJSON(inputs.package).root && inputs.release-tag || '' }}"


def test_a_later_attempt_checks_and_publishes_the_stored_files_and_builds_nothing() -> None:
    restore, stored = _step("Restore the checked files of an earlier attempt"), _step("Upload Artifact")
    assert restore["if"] == "github.run_attempt != '1'"
    assert restore["with"]["pattern"] == stored["with"]["name"]
    for name in ("Build source distribution", "Upload Artifact"):
        assert _step(name)["if"] == "steps.restored.outputs.files != 'true'"
    assert 'if [ "$RESTORED" != true ]; then' in _step("Build package")["run"]
    # The stored files pass the checks again: no check depends on the attempt.
    for name in ("Prove wheel runtime readiness", "Import the built wheel", "Prove source distribution rebuild"):
        assert "if" not in _step(name), name
    readiness = yaml.safe_load((ROOT / ".github/actions/wheel-readiness/action.yml").read_text(encoding="utf-8"))
    assert readiness["runs"]["steps"][-1]["with"]["overwrite"] is True


@pytest.mark.parametrize(
    ("files", "code", "answer"),
    [
        ((), 0, "files=false\n"),
        (("dist/a.whl", "dist-sdist/a.tar.gz"), 0, "files=true\n"),
        (("dist/a.whl",), 1, ""),
    ],
)
def test_half_a_stored_release_is_refused(tmp_path: Path, files: tuple[str, ...], code: int, answer: str) -> None:
    for name in files:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b"x")
    output = tmp_path / "output"
    output.touch()
    script = ["bash", "-euo", "pipefail", "-c", _step("Read which files were restored")["run"]]
    result = subprocess.run(script, cwd=tmp_path, env={**os.environ, "GITHUB_OUTPUT": str(output)}, check=False)
    assert result.returncode == code
    assert output.read_text(encoding="utf-8") == answer


def test_only_files_the_index_lacks_are_uploaded_and_other_bytes_stop_the_release(tmp_path: Path) -> None:
    wheel, sdist = tmp_path / "a-1.whl", tmp_path / "a-1.tar.gz"
    wheel.write_bytes(b"wheel")
    sdist.write_bytes(b"sdist")
    digest = hashlib.sha256(b"wheel").hexdigest()
    assert pending_files.pending([wheel, sdist], {}) == [wheel, sdist]
    assert pending_files.pending([wheel, sdist], {wheel.name: digest}) == [sdist]
    with pytest.raises(ValueError, match="other bytes"):
        pending_files.pending([wheel, sdist], {wheel.name: "0" * 64})


def test_an_unreadable_index_uploads_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(_name: str, _version: str) -> dict[str, str]:
        raise OSError("no answer")

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "a"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pending_files, "served", fail)
    assert pending_files.main(["1", "a-1.whl"]) == 1
    assert capsys.readouterr().out == ""


def _wheel(path: Path, *names: str) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.writestr(name, "")
    return path


def test_the_import_covers_each_package_and_module_the_wheel_ships(tmp_path: Path) -> None:
    wheel = _wheel(
        tmp_path / "a.whl", "a/__init__.py", "a/b/__init__.py", "c.py", "data/x.txt", "a-1.dist-info/METADATA"
    )
    assert import_wheel.import_names(wheel) == ["a", "c"]


@pytest.mark.parametrize(("failing", "message"), [("install", "does not install"), ("-c", "`import a` fails")])
def test_a_wheel_that_does_not_install_or_import_stops_the_release(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failing: str,
    message: str,
) -> None:
    seen: list[dict[str, str]] = []

    def run(command: tuple[str, ...], *, env: dict[str, str], **_options: object) -> subprocess.CompletedProcess:
        seen.append(env)
        return subprocess.CompletedProcess(command, int(failing in command))

    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setattr(import_wheel.subprocess, "run", run)
    assert import_wheel.main([str(_wheel(tmp_path / "a.whl", "a/__init__.py"))]) == 1
    assert message in capsys.readouterr().err
    assert all("GITHUB_TOKEN" not in environment for environment in seen)


@pytest.mark.spec("PIPE-RELEASE-R018.9")
def test_foreign_code_runs_only_in_jobs_without_write_rights_and_secrets() -> None:
    jobs = _jobs()
    for name in ("build", "import"):
        assert jobs[name]["permissions"] == {"contents": "read"}, name
        assert "secrets." not in str(jobs[name]) and "github.token" not in str(jobs[name]), name
    assert "token" not in str(yaml.safe_load((BUILD / "action.yml").read_text(encoding="utf-8")))
    assert jobs["publish"]["permissions"] == {"contents": "write"}
    assert jobs["publish"]["needs"] == ["build", "import"] and jobs["import"]["needs"] == ["build"]
    commands = "\n".join(str(step.get("run", "")) for step in jobs["publish"]["steps"] + _action_steps(ACTION))
    for foreign in ("uvx", "uv ", "npm", "pnpm", "requirements.txt\n        ", "import_wheel", "scion-sdk"):
        assert foreign not in commands, foreign
    # No action it uses sets up a tool either: the runner keeps the tool cache that other jobs can write.
    queue, reached = [str(jobs["publish"]["steps"])], set()
    while queue:
        text = queue.pop()
        assert "setup-uv" not in text and "setup-python" not in text and "setup-node" not in text
        for name in set(re.findall(r"\./\.pipeline-contract/\.github/actions/([\w-]+)", text)) - reached:
            reached.add(name)
            queue.append((ACTIONS / name / "action.yml").read_text(encoding="utf-8"))
    assert {"publish-python-package", "verify-release-files", "create-version-release"} <= reached
    # The one install is the reviewed uploader: pinned by hash, wheels only, without a cache.
    [install] = [line for line in commands.splitlines() if re.search(r"\bpip\b.* install ", line)]
    for option in ("--isolated", "--no-cache-dir", "--only-binary :all:", "--require-hashes", "twine-requirements.txt"):
        assert option in install, option


@pytest.mark.spec("PIPE-RELEASE-R018.9")
def test_the_import_and_the_publish_job_take_only_the_files_the_build_recorded() -> None:
    jobs = _jobs()
    assert jobs["build"]["outputs"]["digests"] == "${{ steps.build.outputs.digests }}"
    imported = jobs["import"]["steps"]
    published = _action_steps(ACTION)
    compare = "Compare the files with the digests of the build"
    for steps, use in ((imported, "Import the built wheel"), (published, "Prepare the upload")):
        names = [step.get("name") for step in steps]
        assert names.index("Take the checked files") + 1 == names.index(compare) < names.index(use)
    assert imported[[s.get("name") for s in imported].index(compare)]["with"]["digests"] == (
        "${{ needs.build.outputs.digests }}"
    )
    assert jobs["publish"]["steps"][-1]["with"]["digests"] == "${{ needs.build.outputs.digests }}"


@pytest.mark.spec("PIPE-RELEASE-R018.9")
def test_a_changed_a_missing_and_an_extra_file_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    for directory, name in (("dist", "a-1.whl"), ("dist-sdist", "a-1.tar.gz")):
        (tmp_path / directory).mkdir()
        (tmp_path / directory / name).write_bytes(name.encode())
    assert release_files.main(["record"]) == 0
    monkeypatch.setenv("RELEASE_FILE_DIGESTS", capsys.readouterr().out)
    assert release_files.main(["check"]) == 0
    (tmp_path / "dist/b-1.whl").write_bytes(b"extra")
    assert release_files.main(["check"]) == 1
    (tmp_path / "dist/b-1.whl").unlink()
    (tmp_path / "dist/a-1.whl").write_bytes(b"changed")
    assert release_files.main(["check"]) == 1
    (tmp_path / "dist/a-1.whl").unlink()
    assert release_files.main(["check"]) == 1
    monkeypatch.delenv("RELEASE_FILE_DIGESTS")
    assert release_files.main(["check"]) == 1


NOW = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)


def _account(ages: dict[str, float]):
    """An index whose account created each named project so many hours ago; -1 is listed but not served yet."""

    def read(name: str) -> dict | None:
        if name == pace.REFERENCE_PROJECT:
            return {"ownership": {"roles": [{"role": "Owner", "user": "someone"}]}, "releases": {}}
        if ages.get(name, -1) < 0:
            return None
        first = NOW - timedelta(hours=ages[name])
        uploads = [first + timedelta(minutes=5), first]
        return {"releases": {"0.1.0": [{"upload_time_iso_8601": f"{t:%Y-%m-%dT%H:%M:%S.%fZ}"} for t in uploads]}}

    return read, lambda _user: set(ages)


@pytest.mark.spec("PIPE-RELEASE-R018.8")
@pytest.mark.parametrize(
    ("ages", "hours"),
    [
        ({"one": 1, "two": 2, "three": 3}, None),
        ({"one": 1, "two": 2, "three": 3, "four": 20}, 4),
        ({"one": 1, "two": 2, "three": 3, "four": 25}, None),
        ({"one": 1, "two": 2, "three": 3, "four": 20, "five": 23}, 4),
        ({"one": 1, "two": 2, "three": 3, "unserved": -1}, 21),
    ],
    ids=["below", "at-the-limit", "one-is-older", "above", "listed-but-not-served"],
)
def test_a_new_project_waits_for_the_limit_of_the_whole_account(ages: dict[str, float], hours: int | None) -> None:
    read, projects = _account(ages)
    expected = None if hours is None else NOW + timedelta(hours=hours)
    assert pace.check("brand-new", NOW, read, projects) == expected
    # A new version of a project the index serves is not counted.
    assert pace.check("one", NOW, read, projects) is None


@pytest.mark.spec("PIPE-RELEASE-R018.8")
def test_the_refusal_names_the_next_time_and_an_unreadable_index_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "brand-new"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pace, "check", lambda _name, _now: NOW)
    assert pace.main() == 1
    assert "after 2026-01-10 12:00 UTC" in capsys.readouterr().err
    monkeypatch.setattr(pace, "check", lambda _name, _now: None)
    assert pace.main() == 0

    def unreadable(_name: str, _now: datetime) -> None:
        raise OSError("no route")

    monkeypatch.setattr(pace, "check", unreadable)
    assert pace.main() == 1
    with pytest.raises(ValueError, match="no owner"):
        pace_check = _load("new_project_pace").check
        pace_check("brand-new", NOW, lambda _name: None, lambda _user: set())


@pytest.mark.spec("PIPE-RELEASE-R018.8")
def test_an_unknown_answer_refuses_and_no_message_names_the_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Index:
        answer: object = None

        def __init__(self, _url: str) -> None: ...

        def __enter__(self) -> Index:
            return self

        def __exit__(self, *_error: object) -> None: ...

        def user_packages(self, user: str) -> object:
            if self.answer is None:
                raise pace.xmlrpc.client.Fault(1, f"no such user {user}")
            return self.answer

    monkeypatch.setattr(pace.xmlrpc.client, "ServerProxy", Index)
    Index.answer = [["Owner", "one"], ["Owner", "two"]]
    assert pace.owned("someone") == {"one", "two"}
    for unknown in ("text", {"a": 1}, [["Owner"]], [["Owner", 3]], ["ab"]):
        Index.answer = unknown
        with pytest.raises(ValueError, match="answered"):
            pace.owned("someone")

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "brand-new"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    reference = {"ownership": {"roles": [{"role": "Owner", "user": "someone"}]}, "releases": {}}
    monkeypatch.setattr(
        pace.pypi_index, "read", lambda name, **_options: reference if name == pace.REFERENCE_PROJECT else None
    )
    Index.answer = None
    assert pace.main() == 1
    printed = capsys.readouterr()
    assert "Fault" in printed.err and "someone" not in printed.err + printed.out


@pytest.mark.spec("PIPE-RELEASE-R018.6")
def test_the_index_reader_follows_no_redirect_and_bounds_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    from io import BytesIO
    from urllib.error import HTTPError

    reader = pending_files.pypi_index

    class Opener:
        answer: object = b"{}"

        def open(self, request, *, timeout: int) -> BytesIO:
            assert request.full_url == "https://pypi.org/pypi/a-b/1.0/json" and timeout > 0
            if isinstance(self.answer, int):
                raise HTTPError(request.full_url, self.answer, "fixture", {}, None)
            return BytesIO(self.answer)

    monkeypatch.setattr(reader, "build_opener", lambda *_handlers: Opener())
    assert reader.read("A_b", "1.0") == {}
    Opener.answer = 404
    assert reader.read("A_b", "1.0") is None
    Opener.answer = 503
    with pytest.raises(HTTPError):
        reader.read("A_b", "1.0")
    Opener.answer = b"[]"
    with pytest.raises(ValueError, match="no JSON object"):
        reader.read("A_b", "1.0")
    monkeypatch.setattr(reader, "MAXIMUM", 1)
    Opener.answer = b"{ }"
    with pytest.raises(ValueError, match="size limit"):
        reader.read("A_b", "1.0")
    with pytest.raises(ValueError, match="redirect"):
        reader.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid")
