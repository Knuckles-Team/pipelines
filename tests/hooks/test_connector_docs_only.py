"""When the effects check may pass without a server start: only documentation changed, and that is certain."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.connector import docs_only, effects

PYPROJECT = """[project]
name = "demo-mcp"
version = "0.1.0"
[project.entry-points."scion_sdk.connector"]
demo-mcp = "demo_mcp:connector"
"""


def git(root: Path, *args: str) -> str:
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    return subprocess.run(
        ["git", *identity, *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


def write(root: Path, path: str, text: str = "changed\n") -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text, encoding="utf-8")


def commit(root: Path) -> str:
    git(root, "add", "--all")
    git(root, "commit", "-qm", "change")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def connector(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A committed connector; a start of its server is a failure that names itself."""
    for name in ("GITHUB_EVENT_NAME", "GITHUB_EVENT_PATH", "PRE_COMMIT_FROM_REF"):
        monkeypatch.delenv(name, raising=False)
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "pyproject.toml", PYPROJECT)
    write(tmp_path, "README.md", "first\n")
    write(tmp_path, "docs/guide.md", "first\n")
    commit(tmp_path)

    def started(*_: object) -> None:
        raise RuntimeError("the server starts")

    monkeypatch.setattr(effects, "served_effects", started)
    return tmp_path


def starts(root: Path, *options: str) -> bool:
    """Whether the gate starts the server; without a start it must pass."""
    try:
        assert effects.main(["--root", str(root), *options]) == 0
    except RuntimeError as started:
        assert str(started) == "the server starts"
        return True
    return False


CHANGES = [
    (["README.md"], False),
    (["CHANGELOG.md", "docs/deep/page.md", "docs/shot.png"], False),
    (["README.md", "demo_mcp/api.py"], True),
    (["demo_mcp/ontology/pack.ttl"], True),
    (["connector_manifest.yml"], True),
    (["demo_mcp/prompts/operator.md"], True),
    (["demo_mcp/skills/demo/SKILL.md"], True),
    (["demo_mcp/README.md"], True),
    (["demo_mcp/docs/page.md"], True),
    (["docs/conf.py"], True),
    (["docs/unknown"], True),
    (["pyproject.toml"], True),
]


# spec: PIPE-GATES-R133.10
@pytest.mark.parametrize(("paths", "expected"), CHANGES, ids=lambda value: str(value))
@pytest.mark.parametrize("stage", ["commit", "push", "pull_request"])
def test_only_the_closed_list_skips_the_server(
    connector: Path, monkeypatch: pytest.MonkeyPatch, paths: list[str], expected: bool, stage: str
) -> None:
    base = git(connector, "rev-parse", "HEAD")
    for path in paths:
        write(connector, path, PYPROJECT + "# more\n" if path == "pyproject.toml" else "changed\n")
    if stage == "commit":
        git(connector, "add", "--all")
    else:
        commit(connector)
    if stage == "push":
        monkeypatch.setenv("PRE_COMMIT_FROM_REF", base)
    if stage == "pull_request":
        pull_request(connector, monkeypatch, base)
    assert starts(connector) is expected


def pull_request(root: Path, monkeypatch: pytest.MonkeyPatch, base: str) -> None:
    event = root.parent / f"{root.name}-event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"sha": base}}}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))


# spec: PIPE-GATES-R133.10
def test_a_deleted_code_file_is_a_code_change(connector: Path) -> None:
    write(connector, "demo_mcp/tool.py")
    commit(connector)
    git(connector, "mv", "demo_mcp/tool.py", "docs/tool.md")
    assert starts(connector)


# spec: PIPE-GATES-R133.10
@pytest.mark.parametrize("case", ["empty", "moved base", "unknown base", "push event", "symlink", "docs in the build"])
def test_an_uncertain_change_is_checked_in_full(connector: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    if case == "docs in the build":
        write(
            connector, "pyproject.toml", PYPROJECT + '[tool.hatch.build]\nforce-include = {"docs" = "demo_mcp/docs"}\n'
        )
        commit(connector)
    if case == "symlink":
        (connector / "demo_mcp").mkdir()
        (connector / "demo_mcp/prompts").symlink_to("../docs")
        commit(connector)
    if case != "empty":
        write(connector, "docs/guide.md")
        git(connector, "add", "--all")
    if case in {"moved base", "unknown base", "push event"}:
        base = git(connector, "rev-parse", "HEAD")
        commit(connector)
        if case == "moved base":
            git(connector, "checkout", "-q", "-b", "elsewhere", base)
            write(connector, "docs/other.md")
            base = commit(connector)
            git(connector, "checkout", "-q", "main")
        monkeypatch.setenv("PRE_COMMIT_FROM_REF", "1" * 40 if case == "unknown base" else base)
        if case == "push event":
            monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert not docs_only.documentation_only(connector)
    assert starts(connector)


# spec: PIPE-GATES-R133.10
def test_the_full_option_ignores_the_shortcut(connector: Path) -> None:
    write(connector, "README.md")
    git(connector, "add", "--all")
    assert not starts(connector)
    assert starts(connector, "--full")
