"""connector-standard `provided`: a connector declares what it provides, in typed code (PIPE-CONNSPEC-R192)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.connector import provided, standard
from pipelines_hooks.core.errors import Unavailable

pytestmark = pytest.mark.spec("PIPE-CONNSPEC-R192")

PYPROJECT = """[project]
name = "demo-mcp"
[project.entry-points."scion_sdk.connector"]
demo-mcp = "demo_mcp:connector"
"""


def _connector(root: Path, *, declaration: bool) -> Path:
    (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    package = root / "demo_mcp"
    package.mkdir()
    (package / "__init__.py").write_text("connector = None\n", encoding="utf-8")
    if declaration:
        (package / "connector_declaration.py").write_text("DECLARATION = None\n", encoding="utf-8")
    return root


def test_a_connector_without_a_declaration_is_refused(tmp_path: Path) -> None:
    refusals = provided.check(_connector(tmp_path, declaration=False))
    assert len(refusals) == 1 and refusals[0].startswith("DECLARATION_MISSING: demo_mcp/connector_declaration.py")


def test_a_declaration_that_is_not_typed_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(provided, "_run", lambda root, package: {"invalid": "NoneType"})
    refusals = provided.check(_connector(tmp_path, declaration=True))
    assert refusals == [
        "DECLARATION_INVALID: demo_mcp.connector_declaration.DECLARATION is a NoneType, not a ConnectorDeclaration"
    ]


def test_a_declaration_naming_a_tool_the_server_does_not_serve_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = {"problems": [["web.search", "tool 'demo_search' is not served"]]}
    monkeypatch.setattr(provided, "_run", lambda root, package: answer)
    assert provided.check(_connector(tmp_path, declaration=True)) == [
        "DECLARATION_DEFECT: web.search: tool 'demo_search' is not served"
    ]


def test_a_connector_that_declares_what_it_provides_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(provided, "_run", lambda root, package: {"problems": []})
    root = _connector(tmp_path, declaration=True)
    monkeypatch.chdir(root)
    assert provided.main([]) == 0


def test_a_repository_that_is_not_a_connector_passes(tmp_path: Path) -> None:
    assert provided.check(tmp_path) == []


def test_the_probe_is_the_one_the_connector_interpreter_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The child reads the module and prints one marked JSON line; a child that fails is CANNOT RUN."""
    assert "declaration_problems" in provided.PROBE and provided.MARKER in provided.PROBE
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", "/nonexistent/python")
    with pytest.raises(Unavailable):
        provided._run(_connector(tmp_path, declaration=True), "demo_mcp")


def test_the_member_is_part_of_connector_standard() -> None:
    assert standard.MEMBERS["provided"] is provided
