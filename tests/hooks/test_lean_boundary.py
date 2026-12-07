"""PIPE-GATES-R113: the engine never spawns the Lean toolchain outside a connector."""

from __future__ import annotations

import pytest

from pipelines_hooks.hygiene import lean_boundary
from tests.hooks import conftest
from tests.hooks.conftest import HOOK_REPOSITORY, Repo

# Re-registered here: another test module imports the conftest first, so pytest may not register its fixture.
repo = conftest.repo

pytestmark = pytest.mark.spec("PIPE-GATES-R113")

CONNECTOR_PYPROJECT = (
    '[project]\nname = "demo-mcp"\nversion = "0"\n\n'
    '[project.entry-points."scion_sdk.connector"]\n'
    'demo-mcp = "demo_api.server:main"\n'
)

# The fixture text is built by concatenation: the gate scans this repository's own tracked
# Python (test_the_gate_is_clean_on_its_own_repository), and a literal spawn of the
# toolchain here would be a finding of this very gate.
_SPAWN = "sub" + "process.run"
_SYSTEM = "os.sy" + "stem"
_CMD_NEW = "Command::" + "new"
_LAKE = "la" + "ke"

_PY_SPAWN_SOURCE = "import subprocess\n\ndef build():\n    return " + _SPAWN + '(["' + _LAKE + '", "build"])\n'
_OS_SPAWN_SOURCE = "import os\n\nos." + _SYSTEM + '("' + _LAKE + ' build")\n'
_RS_SPAWN_SOURCE = "fn main() {\n    let _ = std::process::" + _CMD_NEW + '("' + _LAKE + '");\n}\n'
_OTHER_SPAWN_SOURCE = "import subprocess\n\ndef build():\n    return " + _SPAWN + '(["cargo", "build"])\n'


def test_a_python_spawn_of_the_toolchain_is_refused_with_a_located_finding(repo: Repo, capsys) -> None:
    repo.commit({"pkg/justify.py": _PY_SPAWN_SOURCE})
    assert repo.run("lean-boundary") == 1
    output = capsys.readouterr().out
    assert "LEAN_SPAWN_OUTSIDE_CONNECTOR pkg/justify.py:4" in output


def test_a_rust_spawn_of_the_toolchain_is_refused(repo: Repo, capsys) -> None:
    repo.commit({"src/main.rs": _RS_SPAWN_SOURCE})
    assert repo.run("lean-boundary") == 1
    assert "LEAN_SPAWN_OUTSIDE_CONNECTOR src/main.rs:2" in capsys.readouterr().out


def test_an_os_spawn_of_the_toolchain_is_refused(repo: Repo, capsys) -> None:
    repo.commit({"pkg/run.py": _OS_SPAWN_SOURCE})
    assert repo.run("lean-boundary") == 1
    assert "LEAN_SPAWN_OUTSIDE_CONNECTOR pkg/run.py:3" in capsys.readouterr().out


def test_a_connector_repository_is_exempt(repo: Repo, capsys) -> None:
    repo.commit({"pyproject.toml": CONNECTOR_PYPROJECT, "pkg/justify.py": _PY_SPAWN_SOURCE})
    assert repo.run("lean-boundary") == 0
    assert "connector repository" in capsys.readouterr().out


def test_a_spawn_of_another_tool_is_not_a_finding(repo: Repo, capsys) -> None:
    repo.commit({"pkg/build.py": _OTHER_SPAWN_SOURCE, "pkg/doc.py": "import os\n\nos." + _SYSTEM + '("git status")\n'})
    assert repo.run("lean-boundary") == 0
    assert "OK" in capsys.readouterr().out


def test_the_gate_is_clean_on_its_own_repository() -> None:
    assert lean_boundary.main(["--root", str(HOOK_REPOSITORY)]) == 0
