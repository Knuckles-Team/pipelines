"""The connector-pack-import gate: the engine's own verdict on a connector's whole pack.

The two scripts run in a connector's interpreter with the SDK and the engine. Here a
stand-in interpreter answers for them, so the tests cover what the gate itself
decides: which servers it judges, what counts as a violation and when there is no
verdict. The scripts' text is compiled, so a syntax fault in them fails here.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.cli import GATES
from pipelines_hooks.connector import pack_import, standard
from pipelines_hooks.core.errors import CannotRun

HOOK_REPOSITORY = Path(__file__).resolve().parents[2]

PYPROJECT = """[project]
name = "demo-mcp"
[project.entry-points."scion_sdk.connector"]
demo-mcp = "demo_mcp:connector"
"""
TWO_COMMANDS = (
    PYPROJECT
    + """[project.scripts]
demo-one = "demo_mcp.one:mcp_server"
demo-two = "demo_mcp.two:mcp_server"
"""
)
LOCK = """version = 1
[[package]]
name = "medulla"
version = "3.3.5"
"""

IMPORTED = {"result": "imported", "violations": [], "projection": {"projection": "applied", "graph": "main"}}

#: Answers like the two scripts: the version, the capture (which writes the pack files) or the import.
STAND_IN = """#!{python}
import json, os, sys
plan = json.load(open({plan!r}))
with open({calls!r}, "a") as calls:
    calls.write(json.dumps({{"argv": sys.argv[2:], "env": sorted(os.environ)}}) + "\\n")
if sys.argv[1] != "-c":
    raise SystemExit("unexpected call")
script, rest = sys.argv[2], sys.argv[3:]
if script.startswith("import sys; print(sys.executable)"):
    print({me!r})
    raise SystemExit(0)
step = "engine" if "--version" in rest else "capture" if "build_content_pack" in script else "import"
if step == "capture" and "entries" in (plan["capture"] or {{}}):
    for name in ("pack.bin", "pack.json"):
        open(os.path.join(rest[2], name), "w").write("{{}}")
if plan[step] is None:
    raise SystemExit("ValueError: DEMO_URL is not set")
print("PIPELINES-PACK-IMPORT:" + json.dumps(plan[step]))
"""


@pytest.fixture
def connector(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A connector root whose interpreter gives the planned answers."""

    def plant(*, pyproject: str = PYPROJECT, engine: str = "3.3.5", capture=None, answer=None) -> Path:
        root = tmp_path / "connector"
        root.mkdir()
        (root / "pyproject.toml").write_text(pyproject)
        (root / "uv.lock").write_text(LOCK)
        plan, calls, me = tmp_path / "plan.json", tmp_path / "calls.jsonl", tmp_path / "python"
        plan.write_text(json.dumps({"engine": {"engine": engine}, "capture": capture, "import": answer}))
        me.write_text(STAND_IN.format(python=sys.executable, plan=str(plan), calls=str(calls), me=str(me)))
        me.chmod(0o755)
        monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(me))
        return root

    return plant


def run(root: Path, *options: str) -> int:
    return pack_import.main(["--root", str(root), *options])


# spec: PIPE-GATES-R137
def test_an_accepted_pack_passes_and_names_the_engine(connector, capsys) -> None:
    root = connector(capture={"entries": 12}, answer=IMPORTED)
    assert run(root) == 0
    assert "12 entries accepted by engine 3.3.5 (pinned in uv.lock)" in capsys.readouterr().out


# spec: PIPE-GATES-R137
def test_a_refused_pack_prints_the_engines_own_reason(connector, capsys) -> None:
    refusals = [
        {"code": "MALFORMED_BODY", "uri": "skill://demo/SKILL.md", "detail": "front matter is unsafe"},
        {"code": "A_CODE_OF_A_LATER_ENGINE", "uri": None, "detail": "some new rule"},
    ]
    root = connector(capture={"entries": 12}, answer={"result": "rejected", "violations": refusals})
    assert run(root) == 1
    out = capsys.readouterr().out
    assert "MALFORMED_BODY: skill://demo/SKILL.md: front matter is unsafe" in out
    assert "A_CODE_OF_A_LATER_ENGINE: some new rule" in out
    assert run(root, "--json") == 1
    report = json.loads(capsys.readouterr().out)
    assert report["engine"] == "3.3.5"
    assert [item["code"] for item in report["verdicts"][0]["refusals"]] == [item["code"] for item in refusals]


# spec: PIPE-GATES-R137
def test_a_pack_the_sdk_cannot_build_is_a_violation(connector, capsys) -> None:
    assert run(connector(capture={"refused": "prompt 'demo_operator': task (must_be_slug)"})) == 1
    assert "PACK_NOT_BUILT: prompt 'demo_operator': task (must_be_slug)" in capsys.readouterr().out


# spec: PIPE-GATES-R137
def test_a_server_that_needs_settings_is_a_violation(connector, capsys) -> None:
    assert run(connector(capture=None, answer=IMPORTED)) == 1
    out = capsys.readouterr().out
    assert "START_COMMAND_NOT_READABLE" in out and "DEMO_URL is not set" in out


# spec: PIPE-GATES-R137.1
def test_another_engine_than_the_pinned_one_gives_no_verdict(connector) -> None:
    root = connector(engine="3.3.4", capture={"entries": 1}, answer=IMPORTED)
    with pytest.raises(CannotRun, match=r"ENGINE_NOT_PINNED.*3\.3\.4.*3\.3\.5"):
        run(root)
    (root / "uv.lock").unlink()
    with pytest.raises(CannotRun, match="no pinned engine version"):
        run(root)


# spec: PIPE-GATES-R137.1
def test_a_silent_engine_gives_no_verdict(connector) -> None:
    with pytest.raises(CannotRun, match="the engine gave no verdict"):
        run(connector(capture={"entries": 1}, answer=None))


# spec: PIPE-GATES-R137.1
def test_a_rejection_without_a_reason_gives_no_verdict(connector) -> None:
    with pytest.raises(CannotRun, match="without a reason"):
        run(connector(capture={"entries": 1}, answer={"result": "rejected", "violations": []}))


# spec: PIPE-GATES-R137.3
@pytest.mark.parametrize(
    "detail", ["unsatisfiable classes: Space", "ONTOLOGY_INCONSISTENT: unsatisfiable classes: Space"]
)
def test_an_imported_pack_that_cannot_be_projected_is_a_violation(connector, capsys, detail) -> None:
    failed = {"projection": "failed", "code": "ONTOLOGY_INCONSISTENT", "detail": detail}
    root = connector(capture={"entries": 12}, answer=IMPORTED | {"projection": failed})
    assert run(root) == 1
    out = capsys.readouterr().out
    assert "12 entries refused by engine 3.3.5" in out
    assert "PROJECTION_FAILED: ONTOLOGY_INCONSISTENT: unsatisfiable classes: Space" in out


# spec: PIPE-GATES-R137.3
@pytest.mark.parametrize("state", [None, {}, {"projection": "pending"}])
def test_a_projection_without_a_final_state_gives_no_verdict(connector, state) -> None:
    root = connector(capture={"entries": 12}, answer=IMPORTED | {"projection": state})
    with pytest.raises(CannotRun, match="no final state of the projection"):
        run(root)


# spec: PIPE-GATES-R137.3
def test_a_pack_with_nothing_to_project_is_accepted(connector, capsys) -> None:
    root = connector(capture={"entries": 7}, answer=IMPORTED | {"projection": {"projection": "none"}})
    assert run(root) == 0
    assert "7 entries accepted" in capsys.readouterr().out


# spec: PIPE-GATES-R137
def test_each_start_command_is_judged(connector, capsys, tmp_path) -> None:
    root = connector(pyproject=TWO_COMMANDS, capture={"entries": 3}, answer=IMPORTED)
    keep = tmp_path / "keep"
    assert run(root, "--keep", str(keep)) == 0
    out = capsys.readouterr().out
    assert "demo-one: 3 entries accepted" in out and "demo-two: 3 entries accepted" in out
    assert (keep / "demo-one" / "pack.json").is_file() and (keep / "demo-two" / "pack.bin").is_file()


# spec: PIPE-GATES-R137
def test_the_children_get_no_setting_of_the_caller(connector, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DEMO_LIVE_ENDPOINT", "https://live.example.com")
    run(connector(capture={"entries": 1}, answer=IMPORTED))
    calls = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text().splitlines()]
    steps = [call for call in calls if "sys.executable" not in call["argv"][0]]
    assert len(steps) == 3
    assert all("DEMO_LIVE_ENDPOINT" not in call["env"] for call in steps)


# spec: PIPE-GATES-R137
def test_the_scripts_compile_and_a_plain_repository_passes(tmp_path, capsys) -> None:
    compile(pack_import.CAPTURE, "capture", "exec")
    compile(pack_import.IMPORT, "import", "exec")
    assert run(tmp_path) == 0
    assert "not a connector" in capsys.readouterr().out


# spec: PIPE-GATES-R137.2
def test_the_hook_is_published_and_not_yet_a_member_of_the_standard() -> None:
    assert GATES["connector-pack-import"] == "pipelines_hooks.connector.pack_import"
    hooks = yaml.safe_load((HOOK_REPOSITORY / ".pre-commit-hooks.yaml").read_text(encoding="utf-8"))
    hook = next(hook for hook in hooks if hook["id"] == "connector-pack-import")
    assert hook["entry"] == "pipelines-hook connector-pack-import"
    assert hook["stages"] == ["pre-push"]
    assert pack_import not in standard.MEMBERS.values()
