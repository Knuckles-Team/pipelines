"""The connector-effects gate: the served effect of every tool and the closed schema rule.

Every rule is planted on a tiny served-server fixture — the payload the probe reads
from a built FastMCP server — and the gate must fire on it (exit 1, one line per
violation) and pass on the clean surface (exit 0). The classifier tables are the
module data of ``pipelines_hooks.connector.effects``: every class carries a
positive and a negative fixture here.
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.cli import GATES
from pipelines_hooks.connector import effects, standard
from pipelines_hooks.core.errors import Unavailable

HOOK_REPOSITORY = Path(__file__).resolve().parents[2]

DEMO_PYPROJECT = """[project]
name = "demo-mcp"
[project.entry-points."scion_sdk.connector"]
demo-mcp = "demo_mcp:connector"
"""

SECRETS_PYPROJECT = """[project]
name = "vaultwarden-mcp"
[project.entry-points."scion_sdk.connector"]
vaultwarden-mcp = "vaultwarden_mcp:connector"
"""

CLOSED = {"properties": {"status": {"type": "string"}, "owner": {"type": "string"}, "updated_at": {"type": "string"}}}
OPEN = {"properties": {"anything": {}}, "additionalProperties": True}
HOLLOW = {"properties": {"id": {"type": "string"}, "name": {"type": "string"}}}


def served_tool(
    name: str,
    *,
    description: str = "",
    tags: tuple[str, ...] = (),
    read_only: bool | None = None,
    destructive: bool | None = None,
    schema: dict | None = None,
    api_declared: bool | None = None,
    fn_declared: bool | None = None,
    verb: str | None = None,
    annotated: bool = True,
) -> dict:
    """One served tool as the probe reads it from a built server."""
    annotations = None
    if annotated:
        annotations = {"read_only_hint": read_only, "destructive_hint": destructive}
    return {
        "name": name,
        "description": description,
        "tags": list(tags),
        "annotations": annotations,
        "output_schema": schema,
        "api_declared": api_declared,
        "fn_declared": fn_declared,
        "verb": verb,
    }


def payload(tools: list[dict], table: dict[str, str] | None = None, *, error: str | None = None) -> dict:
    """The probe payload: the served tools, the EFFECTS table and its error."""
    return {"effects": table or {}, "effects_error": error, "tools": tools}


def connector_root(tmp_path: Path, *, secrets: bool = False) -> Path:
    """A connector repository: the pyproject that names the one entry point."""
    root = tmp_path / ("vaultwarden-mcp" if secrets else "demo-mcp")
    root.mkdir()
    (root / "pyproject.toml").write_text(SECRETS_PYPROJECT if secrets else DEMO_PYPROJECT, encoding="utf-8")
    return root


def fake_interpreter(tmp_path: Path, data: dict) -> Path:
    """An interpreter stand-in that answers the effects probe with ``data``."""
    script = tmp_path / "fake-effects-python"
    script.write_text(
        f"#!{sys.executable}\nprint({effects.MARKER!r} + {json.dumps(json.dumps(data))})\n", encoding="utf-8"
    )
    script.chmod(0o755)
    return script


def broken_interpreter(tmp_path: Path) -> Path:
    """An interpreter stand-in whose server does not build."""
    script = tmp_path / "broken-python"
    script.write_text("#!/bin/sh\necho 'ImportError: no scion_sdk' >&2\nexit 1\n", encoding="utf-8")
    script.chmod(0o755)
    return script


def run_gate_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, root: Path, data: dict) -> tuple[int, str]:
    """Run the gate on one fixture surface; the exit status and the printed lines."""
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(fake_interpreter(tmp_path, data)))
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        status = effects.main(["--root", str(root)])
    return status, buffer.getvalue()


def codes(output: str) -> list[str]:
    """The violation codes of one printed report, in order."""
    found = []
    for line in output.splitlines():
        parts = line.split(": ", 2)
        if len(parts) == 3 and parts[1].isupper():
            found.append(parts[1])
    return found


# spec: PIPE-GATES-R133.1
def test_the_probe_source_is_valid_python() -> None:
    """The probe the child process runs is valid Python source."""
    compile(effects.PROBE, "<probe>", "exec")


# --- PIPE-GATES-R133.6: the classifier tables are data in one place -------------------------------------------


# spec: PIPE-GATES-R133.6
def test_the_write_token_table_fires_and_a_read_hint_token_does_not() -> None:
    assert effects.is_write_name(frozenset({"delete", "user"}))
    assert effects.is_write_name(frozenset({"create", "thing"}))
    assert effects.is_write_name(frozenset({"rotate", "key"}))
    assert not effects.is_write_name(frozenset({"list", "users"}))
    assert not effects.is_write_name(frozenset({"get", "status"}))
    assert not effects.is_write_name(frozenset({"health", "check"}))


# spec: PIPE-GATES-R133.6
def test_the_value_word_table_fires_on_value_contexts_only() -> None:
    assert effects.is_value(frozenset({"get", "secret"}))
    assert effects.is_value(frozenset({"read", "kv"}))
    assert effects.is_value(frozenset({"unwrap", "anything"}))
    assert not effects.is_value(frozenset({"list", "metadata"}))
    assert not effects.is_value(frozenset({"get", "config"}))
    assert not effects.is_value(frozenset({"status", "health"}))


# spec: PIPE-GATES-R133.6
def test_the_credential_and_secrets_tables_fire_on_their_words() -> None:
    assert effects.is_credential_worded("get_sso_status", ())
    assert effects.is_credential_worded("get_thing", ("oauth",))
    assert effects.is_credential_worded("read_provider_config", ())
    assert not effects.is_credential_worded("list_users", ())
    assert not effects.is_credential_worded("get_items", ("granular",))
    assert effects.is_secrets_package("vaultwarden_mcp")
    assert effects.is_secrets_package("secret_store")
    assert not effects.is_secrets_package("keycloak_agent")
    assert not effects.is_secrets_package("demo_mcp")


# spec: PIPE-GATES-R133.6
def test_the_hollow_field_table_fires_on_identifier_fields_only() -> None:
    assert effects.is_hollow_model({"properties": {"id": {}, "name": {}}})
    assert effects.is_hollow_model({"properties": {"count": {}}})
    assert not effects.is_hollow_model({"properties": {"status": {}, "count": {}}})
    assert not effects.is_hollow_model({"properties": {}})
    assert not effects.is_hollow_model(None)


# --- PIPE-GATES-R133.1: the served effect follows the Api declaration -------------------------------------------------


# spec: PIPE-GATES-R133.1
def test_a_write_without_the_explicit_declaration_is_a_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_delete_user", read_only=False, destructive=True, schema=CLOSED)]),
    )
    assert status == 1
    assert "demo_delete_user: WRITE_UNDECLARED:" in out
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_delete_user", read_only=False, destructive=None, schema=CLOSED)]),
    )
    assert status == 1
    assert "demo_delete_user: WRITE_NOT_SERVED_DESTRUCTIVE:" in out
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_delete_user", read_only=False, destructive=True, schema=CLOSED, fn_declared=True)]),
    )
    assert status == 0
    assert "0 violation(s)" in out
    assert "WRITE" not in out


# spec: PIPE-GATES-R133.1
def test_a_read_served_without_read_only_is_a_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path, monkeypatch, root, payload([served_tool("demo_list_users", read_only=False, destructive=False)])
    )
    assert status == 1
    assert "demo_list_users: READ_NOT_SERVED_READONLY:" in out


# spec: PIPE-GATES-R133.1
def test_a_tool_without_annotations_is_a_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(tmp_path, monkeypatch, root, payload([served_tool("demo_list_users", annotated=False)]))
    assert status == 1
    assert "demo_list_users: NO_EFFECT_ANNOTATIONS:" in out
    assert codes(out) == ["NO_EFFECT_ANNOTATIONS"]


# spec: PIPE-GATES-R133.1
def test_both_effect_hints_true_is_a_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_get_item", read_only=True, destructive=True, schema=CLOSED)]),
    )
    assert status == 1
    assert "demo_get_item: CONTRADICTORY_EFFECT_HINTS:" in out


# spec: PIPE-GATES-R133.1
def test_a_clean_server_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload(
            [
                served_tool("demo_list_users", read_only=True, destructive=False, schema=CLOSED),
                served_tool("demo_get_item", read_only=True, destructive=False, schema=CLOSED),
                served_tool("demo_delete_user", read_only=False, destructive=True, schema=CLOSED, fn_declared=True),
            ]
        ),
    )
    assert status == 0
    assert "3 served tool(s)" in out
    assert "0 violation(s)" in out


# --- PIPE-GATES-R133.2: credential-capable reads serve a closed named model -----------------------------------------


# spec: PIPE-GATES-R133.2
def test_a_credential_worded_read_with_an_open_schema_is_a_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_get_oauth_config", read_only=True, destructive=False, schema=OPEN)]),
    )
    assert status == 1
    assert "demo_get_oauth_config: OPEN_OUTPUT_SCHEMA:" in out
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_get_oauth_config", read_only=True, destructive=False, schema=None)]),
    )
    assert status == 1
    assert "demo_get_oauth_config: OPEN_OUTPUT_SCHEMA:" in out


# spec: PIPE-GATES-R133.2
def test_a_secrets_connector_read_with_an_open_schema_is_a_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = connector_root(tmp_path, secrets=True)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("vaultwarden_list_items", read_only=True, destructive=False, schema=OPEN)]),
    )
    assert status == 1
    assert "vaultwarden_list_items: OPEN_OUTPUT_SCHEMA:" in out


# spec: PIPE-GATES-R133.2
def test_a_closed_model_read_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_get_oauth_config", read_only=True, destructive=False, schema=CLOSED)]),
    )
    assert status == 0
    assert "0 violation(s)" in out


# spec: PIPE-GATES-R133.2
def test_a_value_bearing_tool_on_a_secrets_connector_is_destructive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = connector_root(tmp_path, secrets=True)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("vaultwarden_get_credential", read_only=True, destructive=False, schema=CLOSED)]),
    )
    assert status == 1
    assert "vaultwarden_get_credential: WRITE_NOT_SERVED_DESTRUCTIVE:" in out
    assert "vaultwarden_get_credential: WRITE_UNDECLARED:" in out


# --- PIPE-GATES-R133.3: a hollow read model is a defect --------------------------------------------------------------


# spec: PIPE-GATES-R133.3
def test_a_hollow_read_model_is_a_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_get_item", read_only=True, destructive=False, schema=HOLLOW)]),
    )
    assert status == 1
    assert "demo_get_item: HOLLOW_READ_MODEL:" in out
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload(
            [served_tool("demo_get_item", read_only=True, destructive=False, schema={"properties": {"count": {}}})]
        ),
    )
    assert status == 1
    assert "demo_get_item: HOLLOW_READ_MODEL:" in out


# spec: PIPE-GATES-R133.3
def test_a_model_with_real_fields_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_get_item", read_only=True, destructive=False, schema=CLOSED)]),
    )
    assert status == 0
    assert "0 violation(s)" in out


# spec: PIPE-GATES-R133.3
def test_a_destructive_tool_with_real_content_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload(
            [
                served_tool(
                    "demo_reveal_config",
                    read_only=False,
                    destructive=True,
                    schema=CLOSED,
                    fn_declared=True,
                    description="Method: POST /config/reveal",
                )
            ]
        ),
    )
    assert status == 0
    assert "0 violation(s)" in out


# --- PIPE-GATES-R133.4: the served effect follows the declared verb --------------------------------------------------


# spec: PIPE-GATES-R133.4
def test_a_post_read_without_an_explicit_declaration_is_a_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload([served_tool("demo_search_items", read_only=True, destructive=False, schema=CLOSED, verb="POST")]),
    )
    assert status == 1
    assert "demo_search_items: POST_READ_UNDECLARED:" in out


# spec: PIPE-GATES-R133.4
def test_a_declared_post_read_passes_and_is_listed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload(
            [served_tool("demo_search_items", read_only=True, destructive=False, schema=CLOSED, verb="POST")],
            {"demo_search_items": "read"},
        ),
    )
    assert status == 0
    assert "0 violation(s)" in out
    assert "POST read declared: demo_search_items" in out


# spec: PIPE-GATES-R133.4
def test_an_invalid_effects_table_is_a_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload(
            [served_tool("demo_list_users", read_only=True, destructive=False, schema=CLOSED)],
            error="EFFECTS value 'maybe' is not read, write or destructive",
        ),
    )
    assert status == 1
    assert "EFFECT_DECLARATION_INVALID:" in out


# spec: PIPE-GATES-R133.4
def test_a_declared_destructive_get_is_served_destructive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    status, out = run_gate_on(
        tmp_path,
        monkeypatch,
        root,
        payload(
            [
                served_tool(
                    "demo_get_thing",
                    read_only=False,
                    destructive=True,
                    schema=CLOSED,
                    fn_declared=True,
                    description="Method: GET /things",
                )
            ]
        ),
    )
    assert status == 0
    assert "0 violation(s)" in out


# --- PIPE-GATES-R133.5: the gate is a fleet-enforced member of connector-standard ------------------------------------


# spec: PIPE-GATES-R133.5
def test_the_gate_is_registered_published_and_a_connector_standard_member() -> None:
    assert GATES["connector-effects"] == "pipelines_hooks.connector.effects"
    assert standard.MEMBERS["effects"] is effects
    hooks = yaml.safe_load((HOOK_REPOSITORY / ".pre-commit-hooks.yaml").read_text(encoding="utf-8"))
    hook = next(hook for hook in hooks if hook["id"] == "connector-effects")
    assert hook["entry"] == "pipelines-hook connector-effects"
    assert "pre-commit" in hook["stages"] and "pre-push" in hook["stages"]


# spec: PIPE-GATES-R133.5
def test_connector_standard_runs_the_effects_member(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    monkeypatch.setenv(
        "PIPELINES_CONNECTOR_PYTHON",
        str(fake_interpreter(tmp_path, payload([served_tool("demo_list_users", read_only=False, destructive=False)]))),
    )
    monkeypatch.chdir(root)
    assert standard._run("effects", effects, []) == 1
    monkeypatch.setenv(
        "PIPELINES_CONNECTOR_PYTHON",
        str(
            fake_interpreter(
                tmp_path, payload([served_tool("demo_list_users", read_only=True, destructive=False, schema=CLOSED)])
            )
        ),
    )
    assert standard._run("effects", effects, []) == 0


# spec: PIPE-GATES-R133.5
def test_a_server_that_does_not_build_refuses_with_a_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(broken_interpreter(tmp_path)))
    with pytest.raises(Unavailable, match="SERVER_UNBUILDABLE: the server of demo_mcp did not build"):
        effects.main(["--root", str(root)])
    monkeypatch.chdir(root)
    assert standard._run("effects", effects, []) == 2
    monkeypatch.delenv("CI", raising=False)
    assert standard._run("effects", effects, []) == 0


# spec: PIPE-GATES-R133.5
def test_a_non_connector_root_passes_with_one_line(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    root = tmp_path / "plain"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nname = "plain"\n', encoding="utf-8")
    assert effects.main(["--root", str(root)]) == 0
    assert "not a connector" in capsys.readouterr().out


# spec: PIPE-GATES-R133.5
def test_the_json_report_carries_the_violations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    root = connector_root(tmp_path)
    monkeypatch.setenv(
        "PIPELINES_CONNECTOR_PYTHON",
        str(
            fake_interpreter(
                tmp_path,
                payload(
                    [
                        served_tool("demo_search_items", read_only=True, destructive=False, schema=CLOSED, verb="POST"),
                        served_tool("demo_list_users", read_only=True, destructive=False, schema=CLOSED),
                    ],
                    {"demo_list_users": "read"},
                ),
            )
        ),
    )
    assert effects.main(["--root", str(root), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["connector"] == "demo_mcp"
    assert report["checked"] == 2
    assert any(v["tool"] == "demo_search_items" and v["code"] == "POST_READ_UNDECLARED" for v in report["violations"])
    assert report["post_reads"] == []
