"""The install-names gate: which names it reads from a page, and which of them it refuses."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.cli import GATES
from pipelines_hooks.connector import standard
from pipelines_hooks.core.errors import Unavailable
from pipelines_hooks.docs import install_names as gate

PYPROJECT = """[project]
name = "feeds-agent"
version = "{version}"
[project.scripts]
feeds-mcp = "feeds_agent.mcp_server:mcp_server"
"""
OURS = {"ownership": {"roles": [{"role": "Owner", "user": "Us"}]}}
FOREIGN = {"ownership": {"roles": [{"role": "Owner", "user": "stranger"}]}}


def git(root: Path, *args: str) -> None:
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    subprocess.run(["git", *identity, *args], cwd=root, check=True, capture_output=True)


def repository(root: Path, files: dict[str, str], *, version: str = "0.1.0") -> Path:
    git(root, "init", "-q", "-b", "main")
    git(root, "remote", "add", "origin", "https://github.com/Knuckles-Team/feeds-repo.git")
    for path, text in {"pyproject.toml": PYPROJECT.format(version=version), **files}.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    git(root, "add", "--all")
    git(root, "commit", "-qm", "first")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return root


def codes(root: Path, index: dict[str, dict | None]) -> list[tuple[str, int, str, str]]:
    answers = {"scion-sdk": OURS, **index}
    _, refused = gate.refusals(root, lambda _, name: answers[name])
    return [(item.named.path, item.named.line, item.code, item.named.name) for item in refused]


FORMS = [
    ("pip install feeds-agent", ["feeds-agent"]),
    ("python -m pip install -U 'feeds-agent[mcp]>=1.0' other", ["feeds-agent", "other"]),
    ("| install | `uv add feeds-agent[mcp]` | text |", ["feeds-agent"]),
    ("uv tool install feeds-agent==0.2", ["feeds-agent"]),
    ("pipx run feeds-agent --help", ["feeds-agent"]),
    ("uvx feeds-mcp@latest --transport stdio", ["feeds-mcp"]),
    ('uvx --from "feeds-agent[mcp]" feeds-mcp', ["feeds-agent"]),
    ("uvx --python 3.14 --with extra-one feeds-mcp", ["extra-one", "feeds-mcp"]),
    ("uv run --with feeds-agent feeds-mcp", ["feeds-agent"]),
    ("uv pip install \\\n  feeds-agent", ["feeds-agent"]),
    ("pip install -r requirements.txt -e ./feeds-agent", []),
    ("pip install git+https://github.com/Knuckles-Team/feeds-repo", []),
    ("npx -y @scope/feeds-embed --out x", ["@scope/feeds-embed"]),
    ("npx -p @scope/feeds feeds-embed", ["@scope/feeds"]),
    ("npm install feeds-embed", ["feeds-embed"]),
    ('{"command": "uvx", "args": ["--from", "feeds-agent[mcp]", "feeds-mcp"]}', ["feeds-agent"]),
    ('{"args": ["feeds-mcp"], "env": 1, "command": "uvx"}', ["feeds-mcp"]),
    ('{"command": ["npx", "-y", "feeds-embed"]}', ["feeds-embed"]),
    ('command = "uvx"\nargs = ["feeds-mcp"]', ["feeds-mcp"]),
    ("command: uvx\nargs:\n  - --from\n  - feeds-agent\n  - feeds-mcp\n", ["feeds-agent"]),
    ("feeds-mcp --transport stdio", []),
    ("docker run pipx-like/feeds-mcp", []),
]


# spec: PIPE-GATES-R138
@pytest.mark.parametrize(("text", "names"), FORMS, ids=lambda value: str(value)[:40])
def test_every_written_form_is_read(text: str, names: list[str]) -> None:
    assert sorted(named.name for named in gate.named_packages("README.md", text)) == sorted(names)


# spec: PIPE-GATES-R138
def test_a_command_that_is_no_package_is_refused(tmp_path: Path) -> None:
    page = 'Start:\n\n```bash\nuvx feeds-mcp\nuvx --from "feeds-agent[mcp]" feeds-mcp\n```\n'
    root = repository(tmp_path, {"README.md": page, "docs/a.md": "`pip install feeds-repo pre-commit`\n"})
    assert codes(root, {"feeds-agent": OURS}) == [
        ("README.md", 4, gate.COMMAND_IS_NOT_A_PACKAGE, "feeds-mcp"),
        ("docs/a.md", 1, gate.COMMAND_IS_NOT_A_PACKAGE, "feeds-repo"),
    ]


# spec: PIPE-GATES-R138
def test_a_package_of_a_stranger_is_refused(tmp_path: Path) -> None:
    root = repository(tmp_path, {"examples/mcp.json": '{"command": "uvx", "args": ["Feeds_Agent"]}\n'})
    assert codes(root, {"feeds-agent": FOREIGN}) == [("examples/mcp.json", 1, gate.PACKAGE_NOT_OURS, "Feeds_Agent")]
    assert codes(root, {"feeds-agent": OURS}) == []


# spec: PIPE-GATES-R138
def test_an_unpublished_package_is_refused_until_its_release(tmp_path: Path) -> None:
    root = repository(tmp_path, {"README.md": "pip install feeds-agent\n"})
    assert codes(root, {"feeds-agent": None}) == [("README.md", 1, gate.PACKAGE_NOT_PUBLISHED, "feeds-agent")]
    (root / "pyproject.toml").write_text(PYPROJECT.format(version="0.1.1"), encoding="utf-8")
    assert codes(root, {"feeds-agent": None}) == []
    assert codes(root, {"feeds-agent": FOREIGN}) == [("README.md", 1, gate.PACKAGE_NOT_OURS, "feeds-agent")]


# spec: PIPE-GATES-R138
def test_a_repository_before_its_first_push_may_name_its_package(tmp_path: Path) -> None:
    root = repository(tmp_path, {"README.md": "pip install feeds-agent\n"})
    refused = [("README.md", 1, gate.PACKAGE_NOT_PUBLISHED, "feeds-agent")]
    git(root, "update-ref", "-d", "refs/remotes/origin/main")
    assert codes(root, {"feeds-agent": None}) == []
    assert codes(root, {"feeds-agent": FOREIGN}) == [("README.md", 1, gate.PACKAGE_NOT_OURS, "feeds-agent")]
    git(root, "update-ref", "refs/remotes/pull/7/merge", "HEAD")
    assert codes(root, {"feeds-agent": None}) == refused, "a checkout without the base does not show the change"


# spec: PIPE-GATES-R138
def test_an_npm_package_must_link_to_the_repository(tmp_path: Path) -> None:
    package = json.dumps({"name": "@us/feeds", "version": "1.0.0", "bin": {"feeds-embed": "cli.js"}})
    root = repository(tmp_path, {"package.json": package, "README.md": "npx feeds-embed\nnpx @us/feeds\n"})
    link = {"repository": {"url": "git+https://github.com/Knuckles-Team/feeds-repo.git"}}
    refused = ("README.md", 1, gate.COMMAND_IS_NOT_A_PACKAGE, "feeds-embed")
    assert codes(root, {"@us/feeds": link}) == [refused]
    assert codes(root, {"@us/feeds": {}}) == [refused, ("README.md", 2, gate.PACKAGE_NOT_OURS, "@us/feeds")]


# spec: PIPE-GATES-R138
def test_history_and_foreign_packages_are_not_judged(tmp_path: Path) -> None:
    files = {"CHANGELOG.md": "uvx feeds-mcp\n", "tests/a.md": "uvx feeds-mcp\n", "README.md": "uvx ruff check\n"}
    assert codes(repository(tmp_path, files), {}) == []


# spec: PIPE-GATES-R138
def test_an_index_without_an_owner_gives_no_verdict(tmp_path: Path) -> None:
    root = repository(tmp_path, {"README.md": "pip install feeds-agent\n"})
    with pytest.raises(Unavailable, match="names no owner"):
        codes(root, {"feeds-agent": {"info": {}}})


# spec: PIPE-GATES-R138
def test_the_gate_reports_and_belongs_to_the_connector_standard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    root = repository(tmp_path, {"README.md": "uvx feeds-mcp\n"})
    assert GATES[gate.GATE] == gate.__name__
    assert standard.MEMBERS[gate.GATE] is gate
    assert gate.main(["--root", str(root)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("install-names: README.md:1: COMMAND_IS_NOT_A_PACKAGE: feeds-mcp:")
    assert "--from feeds-agent" in lines[0]
    assert "1 refused" in lines[1]
    (root / "README.md").write_text("uvx ruff check\n", encoding="utf-8")
    assert gate.main(["--root", str(root)]) == 0
