"""A connector release names its exact source commit in the wheel's own metadata (PIPE-RELEASE-R019.1, R019.2, R019.3)."""

from __future__ import annotations

import email.parser
import importlib.util
import re
import subprocess
import zipfile
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.connector import cli
from pipelines_hooks.connector import source_stamp as stamp
from pipelines_hooks.core.errors import CannotRun

ROOT = Path(__file__).parents[1]
READINESS = ROOT / ".github/actions/wheel-readiness"
_spec = importlib.util.spec_from_file_location("wheel_readiness_stamp", READINESS / "readiness.py")
assert _spec and _spec.loader
readiness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(readiness)

REMOTE = "https://github.com/acme/demo-mcp.git"
PYPROJECT = (
    '[build-system]\nrequires = ["setuptools>=84"]\nbuild-backend = "setuptools.build_meta"\n\n'
    '[project]\nname = "demo-mcp"\nversion = "1.2.3"\nrequires-python = ">=3.12"\n\n'
    '[tool.setuptools]\npackages = ["demo_mcp"]\n'
)
#: The consumer's contract (arbora release_record.source_commit): label, then one 40 or 64 hex digest.
CONSUMER = re.compile(r"^Project-URL:[ \t]*([^,]+),[ \t]*(.+)$", re.MULTILINE)


def git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "demo-mcp"
    (root / "demo_mcp").mkdir(parents=True)
    (root / "demo_mcp" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    git(root.parent, "init", "-q", str(root))
    git(root, "remote", "add", "origin", REMOTE)
    git(root, "add", "--", "pyproject.toml", "demo_mcp/__init__.py")
    git(root, "commit", "-q", "-m", "init")
    return root


def run(root: Path, **kwargs):
    kwargs.setdefault("is_public", lambda url: True)
    return stamp.stamp_source(root, **kwargs)


def urls(root: Path) -> dict[str, str]:
    import tomllib

    return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"].get("urls", {})


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_stamp_names_the_head_commit_the_public_remote_and_the_tag(repo: Path) -> None:
    head = git(repo, "rev-parse", "HEAD")
    entries = run(repo, expect=head)
    assert entries == {
        "Commit": f"https://github.com/acme/demo-mcp/commit/{head}",
        "Source": "https://github.com/acme/demo-mcp",
        "Tag": "https://github.com/acme/demo-mcp/releases/tag/v1.2.3",
    }
    assert urls(repo) == entries
    # the stamp is a build-tree change only: HEAD does not move and nothing is staged
    assert git(repo, "rev-parse", "HEAD") == head and git(repo, "diff", "--cached", "--name-only") == ""


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_a_second_stamp_changes_nothing_and_keeps_declared_urls(repo: Path) -> None:
    (repo / "pyproject.toml").write_text(
        PYPROJECT + '\n[project.urls]\nHomepage = "https://example.invalid/"\ncommit = "old"\n', encoding="utf-8"
    )
    git(repo, "add", "--", "pyproject.toml")
    git(repo, "commit", "-q", "-m", "urls")
    first = run(repo)
    text = (repo / "pyproject.toml").read_text(encoding="utf-8")
    assert run(repo) == first and (repo / "pyproject.toml").read_text(encoding="utf-8") == text
    assert urls(repo) == {"Homepage": "https://example.invalid/", **first}


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_releases_own_stamps_are_not_a_dirty_tree(repo: Path) -> None:
    pyproject = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text(encoding="utf-8").replace('"1.2.3"', '"1.2.4"'), encoding="utf-8")
    generated = repo / "demo_mcp" / "ontology" / "shapes"
    generated.mkdir(parents=True)
    (generated / "connector.shacl.ttl").write_text("@prefix : <x> .\n", encoding="utf-8")
    (repo / ".pipeline-contract").mkdir()
    (repo / ".pipeline-contract" / "marker").write_text("x", encoding="utf-8")
    assert run(repo, tag="v1.2.4")["Tag"] == "https://github.com/acme/demo-mcp/releases/tag/v1.2.4"


@pytest.mark.spec("PIPE-RELEASE-R019.1")
@pytest.mark.parametrize("change", ["tracked", "untracked", "pyproject-other-key", "staged"])
def test_a_dirty_tree_is_refused(repo: Path, change: str) -> None:
    if change == "tracked":
        (repo / "demo_mcp" / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    elif change == "untracked":
        (repo / "demo_mcp" / "stray.py").write_text("x = 1\n", encoding="utf-8")
    elif change == "pyproject-other-key":
        (repo / "pyproject.toml").write_text(PYPROJECT.replace('"demo-mcp"', '"other-mcp"'), encoding="utf-8")
    else:
        (repo / "demo_mcp" / "__init__.py").write_text("x = 1\n", encoding="utf-8")
        git(repo, "add", "--", "demo_mcp/__init__.py")
    before = (repo / "pyproject.toml").read_text(encoding="utf-8")
    with pytest.raises(CannotRun, match="differs from HEAD"):
        run(repo)
    assert (repo / "pyproject.toml").read_text(encoding="utf-8") == before or change == "pyproject-other-key"
    assert "Commit" not in urls(repo)


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_an_unknown_or_unexpected_commit_is_refused(tmp_path: Path, repo: Path) -> None:
    with pytest.raises(CannotRun, match="not the commit being built"):
        run(repo, expect="0" * 40)
    unborn = tmp_path / "unborn"
    unborn.mkdir()
    git(unborn.parent, "init", "-q", str(unborn))
    with pytest.raises(CannotRun, match="unknown"):
        run(unborn)
    not_git = tmp_path / "plain"
    not_git.mkdir()
    (not_git / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    with pytest.raises(CannotRun, match="unknown"):
        run(not_git)


@pytest.mark.spec("PIPE-RELEASE-R019.1")
@pytest.mark.parametrize(
    "remote",
    [
        "https://{}@github.com/acme/demo-mcp.git",
        "https://x-access-token@github.com/acme/demo-mcp",
        "http://github.com/acme/demo-mcp.git",
        "https://gitlab.internal.example/acme/demo-mcp.git",
        "git@gitlab.internal.example:acme/demo-mcp.git",
        "ssh://deploy@github.com/acme/demo-mcp.git",
        "https://github.com/acme",
        "/var/tmp/mirror/demo-mcp.git",
    ],
)
def test_a_credentialed_or_non_public_remote_is_refused(repo: Path, remote: str) -> None:
    remote = remote.format("user:pw") if "{}" in remote else remote
    git(repo, "remote", "set-url", "origin", remote)
    with pytest.raises(CannotRun):
        run(repo)
    assert "Source" not in urls(repo)


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_ssh_forms_of_a_public_remote_stamp_the_https_url(repo: Path) -> None:
    for remote in ("git@github.com:acme/demo-mcp.git", "ssh://git@github.com/acme/demo-mcp.git"):
        assert stamp.public_source_url(remote) == "https://github.com/acme/demo-mcp"


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_a_private_repository_a_missing_remote_and_a_wrong_tag_are_refused(repo: Path) -> None:
    with pytest.raises(CannotRun, match="not a public repository"):
        run(repo, is_public=lambda url: False)
    with pytest.raises(CannotRun, match="does not name the project version"):
        run(repo, tag="v9.9.9")
    git(repo, "remote", "remove", "origin")
    with pytest.raises(CannotRun, match="no remote"):
        run(repo)


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_public_probe_fails_closed_without_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.error

    def refuse(request, timeout):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(stamp.urllib.request, "urlopen", refuse)
    with pytest.raises(CannotRun, match="could not tell"):
        stamp.probe_public("https://github.com/acme/demo-mcp")


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_command_is_registered_and_refuses_with_a_cannot_run_exit(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.COMMANDS["stamp-source"] == "pipelines_hooks.connector.source_stamp"
    (repo / "demo_mcp" / "stray.py").write_text("", encoding="utf-8")
    assert cli.main(["stamp-source", "--root", str(repo)]) == 2
    assert "CANNOT RUN" in capsys.readouterr().err


def build_wheel(root: Path, monkeypatch: pytest.MonkeyPatch, out: Path) -> Path:
    from setuptools import build_meta

    out.mkdir()
    monkeypatch.chdir(root)
    return out / build_meta.build_wheel(str(out))


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_built_wheel_carries_the_three_entries_the_consumer_reads(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    head = git(repo, "rev-parse", "HEAD")
    run(repo, expect=head)
    wheel = build_wheel(repo, monkeypatch, tmp_path / "dist")
    with zipfile.ZipFile(wheel) as archive:
        metadata = archive.read("demo_mcp-1.2.3.dist-info/METADATA").decode()
    found = {label.strip().lower(): value.strip() for label, value in CONSUMER.findall(metadata)}
    assert found == {
        "commit": f"https://github.com/acme/demo-mcp/commit/{head}",
        "source": "https://github.com/acme/demo-mcp",
        "tag": "https://github.com/acme/demo-mcp/releases/tag/v1.2.3",
    }
    readiness.validate_project_urls(email.parser.Parser().parsestr(metadata))
    assert readiness.source_commit(email.parser.Parser().parsestr(metadata)) == head


def message(*urls: str):
    return email.parser.Parser().parsestr("Name: demo\nVersion: 1\n" + "".join(f"Project-URL: {u}\n" for u in urls))


@pytest.mark.spec("PIPE-RELEASE-R019.2")
def test_a_wheel_with_the_bare_digest_stamp_is_refused_by_the_index_rules(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first stamp wrote the bare digest and tag; the index answered "is not a valid url" for all releases."""
    head = git(repo, "rev-parse", "HEAD")
    pyproject = repo / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text(encoding="utf-8")
        + f'\n[project.urls]\nCommit = "{head}"\nSource = "https://github.com/acme/demo-mcp"\nTag = "v1.2.3"\n',
        encoding="utf-8",
    )
    wheel = build_wheel(repo, monkeypatch, tmp_path / "dist")
    with zipfile.ZipFile(wheel) as archive:
        metadata = archive.read("demo_mcp-1.2.3.dist-info/METADATA").decode()
    with pytest.raises(ValueError, match="not a valid http"):
        readiness.validate_project_urls(email.parser.Parser().parsestr(metadata))


SRC = "https://github.com/acme/x"


def wheel_stamp(digest: str) -> tuple[str, str]:
    return f"Commit, {SRC}/commit/{digest}", f"Source, {SRC}"


@pytest.mark.spec("PIPE-RELEASE-R019.2")
def test_readiness_accepts_a_wheel_with_one_valid_commit() -> None:
    assert readiness.source_commit(message(*wheel_stamp("a" * 40))) == "a" * 40
    assert readiness.source_commit(message(f"commit, {SRC}/commit/{'b' * 64}", f"source, {SRC}")) == "b" * 64
    assert readiness.source_commit(message(*wheel_stamp("c" * 40), f"Tag, {SRC}/releases/tag/v1.0.0")) == "c" * 40


@pytest.mark.spec("PIPE-RELEASE-R019.2")
@pytest.mark.parametrize(
    "entries",
    [
        (),
        (f"Source, {SRC}",),
        (f"Commit, {SRC}/commit/{'a' * 40}",),
        (f"Commit, {'a' * 40}", f"Source, {SRC}"),
        (f"Commit, {SRC}/commit/{'A' * 40}", f"Source, {SRC}"),
        (f"Commit, {SRC}/commit/{'a' * 39}", f"Source, {SRC}"),
        (f"Commit, {SRC}/commit/{'a' * 41}", f"Source, {SRC}"),
        (f"Commit, {SRC}/commit/main", f"Source, {SRC}"),
        (f"Commit, https://github.com/acme/other/commit/{'a' * 40}", f"Source, {SRC}"),
        (*wheel_stamp("a" * 40), f"Commit, {SRC}/commit/{'b' * 40}"),
        (*wheel_stamp("a" * 40), "Tag, v1.0.0"),
    ],
)
def test_readiness_refuses_a_wheel_without_one_valid_commit(entries: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        readiness.source_commit(message(*entries))


@pytest.mark.spec("PIPE-RELEASE-R019.2")
def test_every_project_url_follows_the_rules_the_index_applies() -> None:
    readiness.validate_project_urls(message(*wheel_stamp("a" * 40), "Homepage, https://example.org/x"))
    bad = [
        f"Commit, {'a' * 40}",  # the bare digest the first stamp wrote: the index answers "is not a valid url"
        "Tag, v1.2.3",
        "Source, ftp://example.org/x",
        "Source, https://",
        "Source, not a url",
        f"{'L' * 33}, https://example.org/x",
        f"Docs, https://example.org/{'p' * 2100}",
    ]
    for entry in bad:
        with pytest.raises(ValueError):
            readiness.validate_project_urls(message(entry))


def wheel_without_commit(tmp_path: Path) -> Path:
    path = tmp_path / "fixture-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "fixture-1.0.dist-info/METADATA",
            "Metadata-Version: 2.3\nName: fixture\nVersion: 1.0\nRequires-Python: >=3.11\n",
        )
    return path


@pytest.mark.spec("PIPE-RELEASE-R019.2")
def test_the_readiness_check_enforces_the_commit_only_when_required(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = wheel_without_commit(tmp_path)
    monkeypatch.delenv(readiness.SOURCE_COMMIT_ENV, raising=False)
    assert readiness.metadata(path)["name"] == "fixture"
    monkeypatch.setenv(readiness.SOURCE_COMMIT_ENV, "1")
    with pytest.raises(ValueError):
        readiness.metadata(path)


@pytest.mark.spec("PIPE-RELEASE-R019.2")
def test_every_connector_release_step_requires_the_commit_and_stamps_before_the_build() -> None:
    pipeline = yaml.safe_load((ROOT / ".github/workflows/python_pipeline.yml").read_text(encoding="utf-8"))
    steps = pipeline["jobs"]["publish-pypi"]["steps"]
    names = [step.get("name") for step in steps]
    stamp_step = steps[names.index("Stamp the source commit")]
    assert stamp_step["if"] == "inputs.connector" and "pipelines-connector stamp-source" in stamp_step["run"]
    assert names.index("Stamp the source commit") < names.index("Verify release version")
    assert names.index("Stamp the source commit") < names.index("Build, publish and release")
    publish = steps[names.index("Build, publish and release")]
    assert publish["with"]["require-source-commit"] == "${{ inputs.connector && matrix.package.root }}"
    action = yaml.safe_load((ROOT / ".github/actions/publish-python-package/action.yml").read_text(encoding="utf-8"))
    readiness_steps = [s for s in action["runs"]["steps"] if str(s.get("uses", "")).endswith("wheel-readiness")]
    assert len(readiness_steps) == 2
    for step in readiness_steps:
        assert step["with"]["require-source-commit"] == "${{ inputs.require-source-commit }}"
    verify = next(s for s in action["runs"]["steps"] if s.get("name") == "Publish package")
    assert verify["env"]["READINESS_REQUIRE_SOURCE_COMMIT"]
    shared = yaml.safe_load((READINESS / "action.yml").read_text(encoding="utf-8"))
    assert "READINESS_REQUIRE_SOURCE_COMMIT" in shared["runs"]["steps"][1]["env"]


@pytest.mark.spec("PIPE-RELEASE-R019.3")
def test_one_script_writes_the_stamp_and_the_hosted_release_calls_it_once() -> None:
    """Every caller (the hosted workflow, the maintainer's local release) runs the one command; no second writer exists."""
    writers = [
        path.relative_to(ROOT).as_posix()
        for path in [
            *ROOT.glob(".github/**/*.yml"),
            *ROOT.glob("scripts/**/*.py"),
            *ROOT.glob("pipelines_hooks/**/*.py"),
        ]
        if "[project.urls]" in path.read_text(encoding="utf-8")
    ]
    assert writers == ["pipelines_hooks/connector/source_stamp.py"]
    workflow = (ROOT / ".github/workflows/python_pipeline.yml").read_text(encoding="utf-8")
    assert workflow.count("pipelines-connector stamp-source") == 1


@pytest.mark.spec("PIPE-RELEASE-R019.3")
def test_a_new_connector_repository_needs_no_list_or_setting() -> None:
    """The connector caller defaults to a connector release, and neither the stamp nor the check names a repository."""
    caller = yaml.safe_load((ROOT / ".github/workflows/connector_pipeline.yml").read_text(encoding="utf-8"))
    assert caller[True]["workflow_call"]["inputs"]["python-connector"]["default"] is True
    for path in (ROOT / "pipelines_hooks/connector/source_stamp.py", READINESS / "readiness.py"):
        text = path.read_text(encoding="utf-8")
        assert "-mcp" not in text and "-agent" not in text and "-api" not in text


CONNECTOR_PYPROJECT = PYPROJECT.replace(
    '[tool.setuptools]\npackages = ["demo_mcp"]\n',
    '[project.entry-points."scion_sdk.connector"]\ndemo-mcp = "demo_mcp:connector"\n\n'
    '[tool.setuptools.packages.find]\nwhere = ["."]\n{include}',
)


def connector_tree(tmp_path: Path, include: str) -> Path:
    root = tmp_path / "tree"
    (root / "demo_mcp").mkdir(parents=True)
    (root / "demo_mcp" / "__init__.py").write_text("connector = None\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_x.py").write_text("", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / "scripts" / "run.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(CONNECTOR_PYPROJECT.replace("{include}", include), encoding="utf-8")
    git(tmp_path, "init", "-q", str(root))
    git(root, "remote", "add", "origin", REMOTE)
    git(root, "add", "--", "pyproject.toml", "demo_mcp", "tests", "scripts")
    git(root, "commit", "-q", "-m", "init")
    run(root)
    return root


@pytest.mark.spec("PIPE-RELEASE-R019.4")
def test_a_wheel_that_installs_tests_and_scripts_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Discovery without an include list ships every directory: the cause in 60 deployed connectors."""
    wheel = build_wheel(connector_tree(tmp_path, ""), monkeypatch, tmp_path / "bad")
    with zipfile.ZipFile(wheel) as archive:
        assert {n.split("/")[0] for n in archive.namelist()} >= {"tests", "scripts", "demo_mcp"}
    monkeypatch.setenv(readiness.SOURCE_COMMIT_ENV, "1")
    with pytest.raises(ValueError, match="stray top-level: scripts, tests"):
        readiness.metadata(wheel)
    monkeypatch.delenv(readiness.SOURCE_COMMIT_ENV)
    assert readiness.metadata(wheel)["name"] == "demo-mcp"


@pytest.mark.spec("PIPE-RELEASE-R019.4")
def test_a_wheel_with_only_its_own_package_passes_and_names_come_from_its_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = build_wheel(connector_tree(tmp_path, 'include = ["demo_mcp*"]\n'), monkeypatch, tmp_path / "good")
    monkeypatch.setenv(readiness.SOURCE_COMMIT_ENV, "1")
    assert readiness.metadata(wheel)["name"] == "demo-mcp"
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        points = archive.read("demo_mcp-1.2.3.dist-info/entry_points.txt").decode()
    assert readiness.own_packages(points) == {"demo_mcp"}
    readiness.require_own_top_level(names, "demo_mcp-1.2.3.dist-info", points)


@pytest.mark.spec("PIPE-RELEASE-R019.4")
def test_a_single_module_or_a_wheel_without_its_declared_package_is_refused() -> None:
    points = "[scion_sdk.connector]\nx = demo_mcp:connector\n"
    readiness.require_own_top_level(["demo_mcp.py", "demo_mcp-1.dist-info/METADATA"], "demo_mcp-1.dist-info", points)
    with pytest.raises(ValueError, match="stray top-level: other.py"):
        readiness.require_own_top_level(
            ["demo_mcp/__init__.py", "other.py", "demo_mcp-1.dist-info/METADATA"], "demo_mcp-1.dist-info", points
        )
    with pytest.raises(ValueError, match="not in the wheel"):
        readiness.require_own_top_level(["demo_mcp-1.dist-info/METADATA"], "demo_mcp-1.dist-info", points)
    with pytest.raises(ValueError, match="declares a scion_sdk.connector entry point"):
        readiness.require_own_top_level(["demo_mcp/__init__.py"], "demo_mcp-1.dist-info", "")


UV_LOCK = (
    'version = 1\n\n[[package]]\nname = "demo-mcp"\nversion = "1.2.3"\nsource = { editable = "." }\n\n'
    '[[package]]\nname = "other"\nversion = "1.2.3"\nsource = { registry = "https://pypi.org/simple" }\n'
)
CHANGELOG = "# Changelog\n\n## [Unreleased]\n\n- thing\n\n## [1.2.3] - 2026-01-01\n"
DOCKERFILE = "FROM python:3.14-slim\nRUN pip install --only-binary :all: demo-mcp==1.2.3\n"


@pytest.fixture
def lagging_repo(repo: Path) -> Path:
    """HEAD is at 1.2.3 with a lock, a changelog and an image pin; the tag being built is newer (main lags the tag)."""
    (repo / "uv.lock").write_text(UV_LOCK, encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    (repo / "docker").mkdir()
    (repo / "docker" / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    git(repo, "add", "--", "uv.lock", "CHANGELOG.md", "docker/Dockerfile")
    git(repo, "commit", "-q", "-m", "places")
    return repo


def _set_version(root: Path, version: str) -> None:
    """The workflow's own step: ``pipelines-connector version set`` in the build tree."""
    assert cli.main(["version", "--root", str(root), "set", version]) == 0


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_version_set_of_the_tag_is_not_a_dirty_tree(lagging_repo: Path) -> None:
    _set_version(lagging_repo, "1.3.0")
    changed = set(git(lagging_repo, "diff", "--name-only").splitlines())
    assert changed == {"pyproject.toml", "uv.lock", "CHANGELOG.md", "docker/Dockerfile"}
    assert run(lagging_repo, tag="v1.3.0")["Tag"].endswith("/releases/tag/v1.3.0")
    assert run(lagging_repo, tag="v1.3.0")["Tag"].endswith("/releases/tag/v1.3.0")  # a second run changes nothing


@pytest.mark.spec("PIPE-RELEASE-R019.1")
@pytest.mark.parametrize("path", ["uv.lock", "CHANGELOG.md", "docker/Dockerfile"])
def test_a_stray_change_in_a_version_file_is_still_refused(lagging_repo: Path, path: str) -> None:
    _set_version(lagging_repo, "1.3.0")
    target = lagging_repo / path
    target.write_text(target.read_text(encoding="utf-8") + "x", encoding="utf-8")
    with pytest.raises(CannotRun, match="differs from HEAD"):
        run(lagging_repo, tag="v1.3.0")


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_a_version_file_changed_by_hand_without_the_version_set_is_refused(lagging_repo: Path) -> None:
    (lagging_repo / "uv.lock").write_text(UV_LOCK.replace("1.2.3", "1.3.0"), encoding="utf-8")
    with pytest.raises(CannotRun, match="differs from HEAD"):
        run(lagging_repo)


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_the_release_guard_renders_a_version_with_the_standard_library_alone() -> None:
    """``public_wheel.py`` runs under ``python3 -I`` with nothing installed; it must not import the version tool."""
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "from pipelines_hooks.connector.project import with_project_version;"
        "print(with_project_version('[project]\\nname = \"x\"\\nversion = \"1.0.0\"  # v\\n', '1.0.1'), end='')"
    )
    done = subprocess.run(["python3", "-I", "-c", code, str(ROOT)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    assert done.stdout == '[project]\nname = "x"\nversion = "1.0.1"  # v\n'
    guard = (ROOT / ".github/actions/verify-release-version/public_wheel.py").read_text(encoding="utf-8")
    assert "connector.version" not in guard


@pytest.fixture
def package_in_subdirectory(tmp_path: Path) -> Path:
    """A repository whose package lives below the top (a second package built from a subdirectory)."""
    top = tmp_path / "monorepo"
    package = top / "pkgs" / "demo"
    (package / "demo_mcp").mkdir(parents=True)
    (package / "demo_mcp" / "__init__.py").write_text("", encoding="utf-8")
    (package / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (package / "uv.lock").write_text(UV_LOCK, encoding="utf-8")
    (top / "README.md").write_text("top\n", encoding="utf-8")
    git(tmp_path, "init", "-q", str(top))
    git(top, "remote", "add", "origin", REMOTE)
    git(top, "add", "--", "pkgs", "README.md")
    git(top, "commit", "-q", "-m", "init")
    return package


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_a_package_in_a_subdirectory_stamps_twice_and_after_version_set(package_in_subdirectory: Path) -> None:
    root = package_in_subdirectory
    _set_version(root, "1.3.0")
    first = run(root, tag="v1.3.0")
    assert run(root, tag="v1.3.0") == first  # the second run in the same tree changes nothing
    assert urls(root)["Tag"].endswith("/releases/tag/v1.3.0")
    assert {"pyproject.toml", "uv.lock"} <= {Path(p).name for p in git(root, "diff", "--name-only").splitlines()}


@pytest.mark.spec("PIPE-RELEASE-R019.1")
def test_a_stray_change_below_the_subdirectory_is_refused_and_one_elsewhere_is_not_this_package(package_in_subdirectory: Path) -> None:
    root = package_in_subdirectory
    (root.parent.parent / "README.md").write_text("another package changed\n", encoding="utf-8")
    run(root)  # a change outside this package is not part of this build
    (root / "demo_mcp" / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(CannotRun, match="differs from HEAD"):
        run(root)
