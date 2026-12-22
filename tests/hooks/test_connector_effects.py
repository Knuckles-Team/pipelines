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
    lookalike_verb: str | None = None,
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
        "lookalike_verb": lookalike_verb,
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


#: A stand-in SDK without an ``EFFECTS`` reader, as every version below 0.18, served by one client class.
SDK_STUB = {
    "scion_sdk/__init__.py": "",
    "scion_sdk/mcp/__init__.py": "from scion_sdk.mcp.method_tools import register_method_tools\n",
    "scion_sdk/mcp/destructive.py": """
def destructive_operation(fn):
    fn.declared = True
    return fn
def is_declared_destructive(fn):
    return getattr(fn, "declared", False)
""",
    "scion_sdk/mcp/method_tools.py": """
def operation_verb(fn, operation=None):
    return (operation or {}).get("http") or getattr(fn, "verb", None)
def operation_tool_names(client_cls, *, prefix, manifest=None):
    names = {entry["method"]: entry.get("name") for entry in manifest or ()}
    return {m: prefix + "_" + (names.get(m) or m) for m in vars(client_cls) if not m.startswith("_")}
def register_method_tools(mcp, client_cls, get_client, *, prefix, manifest=None):
    names = list(operation_tool_names(client_cls, prefix=prefix, manifest=manifest).values())
    for name in names:
        mcp.add(name)
    return names
""",
    "scion_sdk/connector.py": """
import importlib
def build_server(package, command_args):
    return None, importlib.import_module(package + ".server").build()
""",
    "demo_mcp/__init__.py": "",
    "demo_mcp/api/__init__.py": "",
}


def probe_surface(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    client: str,
    tools: dict[str, tuple[bool, bool]],
    manifest: str = "None",
    table: dict[str, str] | None = None,
) -> tuple[int, str]:
    """Run the real probe script on a connector built from ``client``; the exit status and the report.

    ``tools`` maps a served tool to its two hints; the ones the client does not
    register are hand-written tools.
    """
    server = f"""
from types import SimpleNamespace
from scion_sdk.mcp import register_method_tools
from demo_mcp.api.client import Client
SERVED = {tools!r}
class Server(dict):
    def add(self, name):
        read_only, destructive = SERVED[name]
        hints = SimpleNamespace(read_only_hint=read_only, destructive_hint=destructive)
        self[name] = SimpleNamespace(name=name, description="", tags=(), annotations=hints, output_schema=None)
    async def list_tools(self):
        return list(self.values())
def build():
    server = Server()
    register_method_tools(server, Client, None, prefix="demo", manifest={manifest})
    for name in SERVED:
        name in server or server.add(name)
    return server
"""
    files = SDK_STUB | {
        "demo_mcp/api/client.py": "from scion_sdk.mcp.destructive import destructive_operation\n"
        "def http(verb):\n    def mark(fn):\n        fn.verb = verb\n        return fn\n    return mark\n" + client,
        "demo_mcp/server.py": server,
        "demo_mcp/connector_contracts.py": f"EFFECTS = {table or {}!r}\n",
    }
    library = tmp_path / "library"
    for name, text in files.items():
        (library / name).parent.mkdir(parents=True, exist_ok=True)
        (library / name).write_text(text, encoding="utf-8")
    interpreter = tmp_path / "stub-python"
    interpreter.write_text(f'#!/bin/sh\nPYTHONPATH={library} exec {sys.executable} "$@"\n', encoding="utf-8")
    interpreter.chmod(0o755)
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(interpreter))
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        status = effects.main(["--root", str(connector_root(tmp_path))])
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


# --- PIPE-GATES-R133.7: a tool takes the effect of its own method --------------------------------------------------

READ, DESTRUCTIVE, NEITHER = (True, False), (False, True), (False, False)


# spec: PIPE-GATES-R133.7
def test_a_misleading_suffix_no_longer_matches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``demo_get_log`` ends with the POST method ``log`` and is still the GET it is registered from."""
    client = """
class Client:
    @destructive_operation
    @http("POST")
    def log(self): ...
    @http("GET")
    def get_log(self): ...
"""
    tools = {"demo_log": DESTRUCTIVE, "demo_get_log": READ}
    assert probe_surface(tmp_path, monkeypatch, client=client, tools=tools)[0] == 0


# spec: PIPE-GATES-R133.7
def test_a_suffix_never_lends_its_declaration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = """
class Client:
    @destructive_operation
    @http("POST")
    def request(self): ...
    @http("POST")
    def merge_request(self): ...
"""
    tools = {"demo_request": DESTRUCTIVE, "demo_merge_request": DESTRUCTIVE, "demo_by_hand_request": DESTRUCTIVE}
    status, out = probe_surface(tmp_path, monkeypatch, client=client, tools=tools)
    assert status == 1
    assert "demo_merge_request: WRITE_UNDECLARED:" in out
    assert "demo_by_hand_request: WRITE_UNDECLARED:" in out
    assert codes(out) == ["WRITE_UNDECLARED", "WRITE_UNDECLARED"]


# spec: PIPE-GATES-R133.7
def test_a_suffix_keeps_an_unresolved_tool_a_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A hand-written tool, and a method without a known verb, stay writes when the name ends like one."""
    client = """
class Client:
    @http("POST")
    def probe(self): ...
    @destructive_operation
    def refresh(self): ...
    def quick_probe(self): ...
"""
    tools = {
        "demo_probe": DESTRUCTIVE,
        "demo_refresh": DESTRUCTIVE,
        "demo_quick_probe": READ,
        "demo_by_hand_probe": READ,
        "demo_by_hand_refresh": READ,
    }
    status, out = probe_surface(tmp_path, monkeypatch, client=client, tools=tools)
    assert status == 1
    assert "demo_quick_probe: POST_READ_UNDECLARED:" in out
    assert "demo_by_hand_probe: POST_READ_UNDECLARED:" in out
    assert "demo_by_hand_refresh: WRITE_NOT_SERVED_DESTRUCTIVE:" in out


# spec: PIPE-GATES-R133.7
def test_a_renamed_operation_takes_the_effect_of_its_method(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The manifest renames the method and states its verb; the undeclared write is still found."""
    client = """
class Client:
    def m1(self): ...
"""
    status, out = probe_surface(
        tmp_path,
        monkeypatch,
        client=client,
        tools={"demo_overview": READ},
        manifest='[{"method": "m1", "name": "overview", "http": "PUT"}]',
    )
    assert status == 1
    assert "demo_overview: POST_READ_UNDECLARED:" in out


# spec: PIPE-GATES-R133.7
@pytest.mark.parametrize("verb", ["POST", "PUT", "PATCH", "DELETE"])
def test_an_undeclared_write_verb_still_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verb: str) -> None:
    client = f"""
class Client:
    @http("{verb}")
    def thing(self): ...
"""
    status, out = probe_surface(tmp_path, monkeypatch, client=client, tools={"demo_thing": NEITHER})
    assert status == 1
    assert codes(out) == ["WRITE_NOT_SERVED_DESTRUCTIVE", "WRITE_UNDECLARED"]


# --- PIPE-GATES-R133.8: a declared graph write needs no confirmation ----------------------------------------------


# spec: PIPE-GATES-R133.8
def test_a_declared_graph_write_passes_without_confirmation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = """
class Client:
    @http("GET")
    def items(self): ...
"""
    tools = {"demo_items": READ, "demo_ingest_items": NEITHER}
    status, out = probe_surface(tmp_path, monkeypatch, client=client, tools=tools, table={"demo_ingest_items": "write"})
    assert status == 0
    assert "declared graph write: demo_ingest_items" in out


# spec: PIPE-GATES-R133.8
def test_an_ingest_name_is_not_a_declaration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = "class Client: ...\n"
    status, out = probe_surface(tmp_path, monkeypatch, client=client, tools={"demo_ingest_items": NEITHER})
    assert status == 1
    assert codes(out) == ["READ_NOT_SERVED_READONLY"]


# spec: PIPE-GATES-R133.8
@pytest.mark.parametrize(
    ("facts", "secrets"),
    [
        ({"verb": "POST"}, False),
        ({"verb": "DELETE"}, False),
        ({"api_declared": True}, False),
        ({"fn_declared": True}, False),
        ({}, True),
    ],
)
def test_the_graph_write_declaration_never_covers_an_external_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, facts: dict, secrets: bool
) -> None:
    """A write verb, a destructive declaration or a secret value stays a write that needs confirmation."""
    root = connector_root(tmp_path, secrets=secrets)
    tool = served_tool("demo_get_secret", read_only=False, destructive=False, schema=CLOSED, **facts)
    status, out = run_gate_on(tmp_path, monkeypatch, root, payload([tool], {"demo_get_secret": "write"}))
    assert status == 1
    assert "demo_get_secret: WRITE_NOT_SERVED_DESTRUCTIVE:" in out
    assert "declared graph write" not in out


# spec: PIPE-GATES-R133.8
@pytest.mark.parametrize(("read_only", "destructive"), [(True, False), (False, True), (None, False), (False, None)])
def test_a_graph_write_served_otherwise_is_a_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, read_only: bool | None, destructive: bool | None
) -> None:
    root = connector_root(tmp_path)
    tool = served_tool("demo_ingest_items", read_only=read_only, destructive=destructive, schema=CLOSED)
    status, out = run_gate_on(tmp_path, monkeypatch, root, payload([tool], {"demo_ingest_items": "write"}))
    assert status == 1
    assert codes(out) == ["GRAPH_WRITE_NOT_SERVED_AS_DECLARED"]


# spec: PIPE-GATES-R133.8
def test_a_graph_write_does_not_escape_the_closed_schema_rule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = connector_root(tmp_path)
    tool = served_tool("demo_ingest_sso", read_only=False, destructive=False, schema=OPEN)
    status, out = run_gate_on(tmp_path, monkeypatch, root, payload([tool], {"demo_ingest_sso": "write"}))
    assert status == 1
    assert codes(out) == ["OPEN_OUTPUT_SCHEMA"]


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


def listed(item: dict, **extra: object) -> dict:
    """A reply wrapped into one ``result`` list of ``item``."""
    return {"properties": {"result": {"type": "array", "items": item}}, "x-fastmcp-wrap-result": True, **extra}


# spec: PIPE-GATES-R133.3
@pytest.mark.parametrize(
    "schema",
    [
        {"properties": {"ready": {"type": "boolean"}}},
        listed({"type": "string"}),
        listed({"type": "object", "additionalProperties": True}),
        listed({"$ref": "#/$defs/Row"}, **{"$defs": {"Row": {"type": "object", **CLOSED}}}),
    ],
)
def test_a_complete_single_field_model_passes(schema: dict) -> None:
    assert not effects.is_hollow_model(schema)


# spec: PIPE-GATES-R133.3
@pytest.mark.parametrize(
    "schema",
    [
        {"properties": {"name": {"type": "string"}}},
        {"properties": {"result": {}}},
        listed({"type": "object", **HOLLOW}),
        {"properties": {"row": {"anyOf": [{"$ref": "#/$defs/Row"}, {"type": "null"}]}}, "$defs": {"Row": HOLLOW}},
        {"properties": {"node": {"$ref": "#/$defs/Node"}}, "$defs": {"Node": {"$ref": "#/$defs/Node"}}},
    ],
)
def test_a_single_field_that_says_nothing_is_hollow(schema: dict) -> None:
    assert effects.is_hollow_model(schema)


# spec: PIPE-GATES-R133.2
@pytest.mark.parametrize(
    ("schema", "closed"),
    [
        (listed({"type": "object", "additionalProperties": True}), False),
        (listed({"type": "object"}), False),
        (listed({"type": "string"}), False),
        ({"properties": {"rows": {"type": "array", "items": {"type": "object"}}}}, False),
        (listed({"type": "object", **CLOSED}), True),
        ({"properties": {"ready": {"type": "boolean"}}}, True),
    ],
)
def test_the_closed_schema_rule_reads_the_only_field(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, schema: dict, closed: bool
) -> None:
    """An open list inside one field is as open as an open reply."""
    tool = served_tool("demo_get_sso", read_only=True, destructive=False, schema=schema)
    status, out = run_gate_on(tmp_path, monkeypatch, connector_root(tmp_path), payload([tool]))
    assert (status == 0) is closed
    assert codes(out) == ([] if closed else ["OPEN_OUTPUT_SCHEMA"])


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


CLIENT_WITH_WRITE_WORDS = """
class Client:
    @http("GET")
    def get_project_map(self): ...
    @http("POST")
    def merge(self): ...
    def merge_queue_state(self): ...
"""


# spec: PIPE-GATES-R133.4
def test_a_declared_read_with_a_write_word_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The declaration beats the word ``map``; the admitted read is listed."""
    tools = {"demo_get_project_map": READ, "demo_merge": DESTRUCTIVE, "demo_merge_queue_state": DESTRUCTIVE}
    _, out = probe_surface(
        tmp_path, monkeypatch, client=CLIENT_WITH_WRITE_WORDS, tools=tools, table={"demo_get_project_map": "read"}
    )
    assert "demo_get_project_map: " not in out
    assert "declared read: demo_get_project_map" in out


# spec: PIPE-GATES-R133.4
def test_an_explicit_get_without_a_declaration_still_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A verb is not an effect: GET never beats the word ``map``."""
    client = 'class Client:\n    @http("GET")\n    def get_project_map(self): ...\n'
    status, out = probe_surface(tmp_path, monkeypatch, client=client, tools={"demo_get_project_map": READ})
    assert status == 1
    assert codes(out) == ["WRITE_NOT_SERVED_DESTRUCTIVE", "WRITE_UNDECLARED"]


# spec: PIPE-GATES-R133.4
@pytest.mark.parametrize("mark", ['@http("POST")', '@http("DELETE")', "@destructive_operation"])
def test_a_declared_read_that_writes_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mark: str) -> None:
    client = f"class Client:\n    {mark}\n    def items(self): ...\n"
    status, out = probe_surface(
        tmp_path, monkeypatch, client=client, tools={"demo_items": READ}, table={"demo_items": "read"}
    )
    assert status == 1
    assert "demo_items: DECLARED_READ_WRITES: declared read, but writes" in out
    assert "declared read: demo_items" not in out


# spec: PIPE-GATES-R133.4
def test_a_declared_read_without_a_known_method_is_listed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Neither a hand-written tool nor a method without a verb passes silently."""
    client = "class Client:\n    def merge_queue_state(self): ...\n"
    names = ("demo_merge_queue_state", "demo_by_hand_map")
    status, out = probe_surface(
        tmp_path, monkeypatch, client=client, tools=dict.fromkeys(names, READ), table=dict.fromkeys(names, "read")
    )
    assert status == 0
    for name in names:
        assert f"declared read, not verified: {name}" in out


# spec: PIPE-GATES-R133.4
def test_a_declared_read_is_still_served_read_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = 'class Client:\n    @http("GET")\n    def items(self): ...\n'
    status, out = probe_surface(
        tmp_path, monkeypatch, client=client, tools={"demo_items": NEITHER}, table={"demo_items": "read"}
    )
    assert status == 1
    assert codes(out) == ["READ_NOT_SERVED_READONLY"]


# spec: PIPE-GATES-R133.4
def test_an_unknown_effect_value_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = 'class Client:\n    @http("GET")\n    def items(self): ...\n'
    status, out = probe_surface(
        tmp_path, monkeypatch, client=client, tools={"demo_items": READ}, table={"demo_items": "harmless"}
    )
    assert status == 1
    assert "EFFECT_DECLARATION_INVALID: EFFECTS holds values outside" in out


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
    assert report["unverified_reads"] == ["demo_list_users"]
