"""connector-effects: the served effect of every tool and the closed output schema rule.

A connector's served surface carries one effect machine: the SDK serves each tool
with its ``read_only_hint`` and ``destructive_hint`` annotations, derived from the
tool's Api declaration, and a hand-written tool states its effect through the
connector's ``EFFECTS`` table. This gate builds the connector's MCP server offline
in the connector's own interpreter, lists the tools it serves, and checks every
one of them:

* a tool without annotations is a violation;
* a tool served with both ``read_only_hint`` True and ``destructive_hint`` True is
  a violation: clients treat the pair as a plain read;
* a write is served ``destructive_hint`` True and carries an explicit declaration
  (``scion_sdk.mcp.destructive.is_declared_destructive`` on its Api method or on
  its served tool function); the name-token rule never counts as a declaration;
* a read is served ``read_only_hint`` True;
* every read whose name or tags mention a credential word, and every read of a
  secrets connector, serves a closed named output schema (``output_schema`` with
  ``properties`` and no ``additionalProperties: true``);
* a read model with only id or name fields is hollow: ``HOLLOW_READ_MODEL``; a
  single field is judged by what it holds;
* the served effect follows the declared HTTP verb: a write verb is never served
  as a read;
* an ``EFFECTS`` entry naming the tool ``read`` beats a write word in its name. It
  never beats the code: a declared read whose own method sends a write verb or is
  declared destructive is ``DECLARED_READ_WRITES``, and one whose method or verb
  is unknown is listed as not verified;
* a tool that writes only to the ecosystem's own graph is declared ``write`` in
  ``EFFECTS`` and served as neither hint. The declaration never covers a tool
  whose method sends a write verb or is declared destructive.

``EFFECTS`` is the plain mapping ``<package>.connector_contracts.EFFECTS``. The gate
reads it itself, so a connector declares the same way on every SDK version.

A tool takes the verb and the declaration of its own Api method only: the method
the SDK registered it from, or the method its name equals after the connector's
prefix. A method name the tool name merely ends with is never the tool's own: it
keeps a tool without a known method or verb a write, and it never declares one.

The classifier tables (write tokens, value words, credential words, hollow field
names, secrets tokens, write verbs) are module data in this file: one table per
class, and the rule engine reads only those tables.

Exit 0 clean, 1 with one line per violation, 2 when the gate cannot produce a
trustworthy verdict: a server that does not build refuses ``SERVER_UNBUILDABLE``
through :class:`~pipelines_hooks.core.errors.Unavailable` (the CI exit is 2 and a
local run skips the member with the reason, the fleet convention). ``--json``
prints the report as JSON. There is no exemption list, no baseline and no grace.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pipelines_hooks.connector.served_tools import TIMEOUT_SECONDS, connector_package, interpreter
from pipelines_hooks.core.errors import CannotRun, Unavailable

MARKER = "PIPELINES-CONNECTOR-EFFECTS:"

#: The child-process probe: it builds the server, lists the served tools and reads
#: each tool's served effect data. It runs in the connector's own interpreter, so
#: pipelines imports no ecosystem package.
PROBE = (
    r'''
import asyncio, importlib, inspect, json, pkgutil, re, sys
from scion_sdk.mcp import method_tools
from scion_sdk.mcp.destructive import is_declared_destructive

package = sys.argv[1]
WRITE_VERBS = ("POST", "PUT", "PATCH", "DELETE")
registered, prefixes = {}, set()
sdk_register = method_tools.register_method_tools

def recording_register(mcp, client_cls, get_client, *, prefix, manifest=None, **options):
    """The SDK's registration, recording the client method behind each tool."""
    names = sdk_register(mcp, client_cls, get_client, prefix=prefix, manifest=manifest, **options)
    operations = {str(entry.get("method")): entry for entry in manifest or ()}
    owners = method_tools.operation_tool_names(client_cls, prefix=prefix, manifest=manifest)
    for method_name, tool_name in owners.items():
        if tool_name in names:
            registered[tool_name] = (method_name, getattr(client_cls, method_name), operations.get(method_name))
    prefixes.add(prefix)
    return names

for module in list(sys.modules.values()):
    if getattr(module, "register_method_tools", None) is sdk_register:
        module.register_method_tools = recording_register

from scion_sdk.connector import build_server

args, mcp = build_server(package, command_args=["--transport", "stdio", "--auth-type", "none"])
served = {tool.name: tool for tool in asyncio.run(mcp.list_tools())}

def served_fns(server):
    """The served tool functions keyed by tool name: a hand-written connector's
    tools carry their SDK declaration on the served function itself."""
    fns = {}
    try:
        provider = getattr(server, "local_provider", None) or getattr(server, "_local_provider", None)
        for component in getattr(provider, "_components", {}).values():
            fn = getattr(component, "fn", None)
            name = getattr(component, "name", None)
            if fn is not None and name:
                fns[str(name)] = fn
    except Exception:
        pass
    return fns

fns = served_fns(mcp)
methods = {}
try:
    api_pkg = importlib.import_module(package + ".api")
    for module in pkgutil.iter_modules(api_pkg.__path__):
        try:
            mod = importlib.import_module(package + ".api." + module.name)
        except Exception:
            continue
        for cls_name, cls in inspect.getmembers(mod, inspect.isclass):
            if cls.__module__ != mod.__name__:
                continue
            for mname, fn in vars(cls).items():
                if callable(fn) and not mname.startswith("__"):
                    methods.setdefault(mname.removeprefix("_"), []).append(fn)
except Exception:
    pass

def effect_table():
    """``<package>.connector_contracts.EFFECTS`` and its error: plain data, read the same on every SDK version."""
    name = package + ".connector_contracts"
    try:
        table = dict(getattr(importlib.import_module(name), "EFFECTS", {}))
    except ModuleNotFoundError as exc:
        return {}, None if exc.name == name else str(exc)[:200]
    except Exception as exc:
        return {}, str(exc)[:200]
    unknown = {tool: value for tool, value in table.items() if value not in ("read", "write", "destructive")}
    if unknown:
        return {}, "EFFECTS holds values outside read, write and destructive: %%s" %% str(unknown)[:200]
    return table, None

effects, effects_error = effect_table()

prefixes.add(package)
prefixes.add(re.sub(r"_(mcp|agent|api|connector)$", "", package))

def own_methods(name):
    """The method name and the methods a tool is served from; none when unresolved."""
    if name in registered:
        method_name, fn, operation = registered[name]
        return method_name, [(fn, operation)]
    stems = [name, *(name.removeprefix(prefix + "_") for prefix in prefixes)]
    exact = max((stem for stem in stems if stem in methods), key=len, default=None)
    return exact, [(fn, None) for fn in methods.get(exact, ())]

def suffix_methods(name):
    """Every method whose name the tool name merely ends with: never the tool's own."""
    return [(fn, None) for candidate, found in methods.items() if name.endswith("_" + candidate) for fn in found]

def declared(fn):
    try:
        return bool(is_declared_destructive(fn)) if fn is not None else None
    except Exception:
        return None

def verb_of(tool, owners):
    """The declared verb; a write verb wins over a read verb wherever it stands."""
    found = re.search(r"Method:\s*(GET|POST|PUT|PATCH|DELETE)\b", str(tool.description or ""))
    verbs = [found.group(1)] if found else []
    for fn, operation in owners:
        try:
            verbs.append(method_tools.operation_verb(fn, operation))
        except Exception:
            continue
    verbs = [verb for verb in verbs if verb]
    return next((verb for verb in verbs if verb in WRITE_VERBS), verbs[0] if verbs else None)

tools = []
for name, tool in sorted(served.items()):
    ann = getattr(tool, "annotations", None)
    annotations = None
    if ann is not None:
        annotations = {
            "read_only_hint": getattr(ann, "read_only_hint", None),
            "destructive_hint": getattr(ann, "destructive_hint", None),
        }
    method, owners = own_methods(name)
    verb = verb_of(tool, owners)
    lookalikes = [] if owners and verb else suffix_methods(name)
    tools.append({
        "name": str(name),
        "description": str(tool.description or ""),
        "tags": sorted(str(tag) for tag in (getattr(tool, "tags", None) or [])),
        "annotations": annotations,
        "output_schema": getattr(tool, "output_schema", None),
        "api_method": method,
        "api_declared": all(declared(fn) for fn, _ in owners) if owners else None,
        "lookalike_declared": any(declared(fn) for fn, _ in lookalikes),
        "fn_declared": declared(fns.get(name)),
        "verb": verb,
        "lookalike_verb": None if verb else verb_of(tool, lookalikes),
    })
print("%s" + json.dumps({"effects": effects, "effects_error": effects_error, "tools": tools}))
'''
    % MARKER
)

# --- the classifier tables: one table per class, the one place the rule reads ---

#: Tool-name tokens that make a tool a write; a read-hint token overrides them.
WRITE_TOKENS = frozenset(
    {
        "reconcile",
        "link",
        "unlink",
        "login",
        "init",
        "seal",
        "unseal",
        "join",
        "sign",
        "create",
        "update",
        "delete",
        "remove",
        "set",
        "add",
        "ensure",
        "grant",
        "revoke",
        "send",
        "map",
        "unmap",
        "request",
        "enable",
        "disable",
        "logout",
        "reset",
        "write",
        "put",
        "post",
        "patch",
        "invite",
        "assign",
        "unassign",
        "rotate",
        "reveal",
        "approve",
        "merge",
        "block",
        "unblock",
        "activate",
        "deactivate",
        "sync",
        "import",
        "run",
        "trigger",
        "start",
        "stop",
        "restart",
        "kill",
        "cancel",
        "upload",
        "move",
        "rename",
        "archive",
        "unarchive",
    }
)
#: Tool-name tokens that hold a read even when a write token is present.
READ_HINT_TOKENS = frozenset({"status", "lookup", "list", "health", "metadata"})
#: Words that always make a tool value-bearing.
VALUE_ALWAYS = frozenset({"unwrap", "token", "reveal", "decrypt", "password", "credential"})
#: Value-bearing only with a value context word.
VALUE_WITH = frozenset({"get", "read", "export"})
VALUE_CONTEXT = frozenset({"secret", "secrets", "kv", "kv1", "kv2", "logical", "credential"})
#: Words that hold a read even when a value word is present.
NOT_VALUE = frozenset({"list", "metadata", "status", "health", "config", "help", "mounts", "spec", "openapi", "lookup"})
#: Words whose mention in a tool name or tags makes its read serve a closed model.
CREDENTIAL_WORDS = ("sso", "oauth", "idp", "credential", "config", "provider")
#: Field names that carry no content: a model of only these is hollow.
HOLLOW_FIELDS = frozenset({"id", "name", "uid", "uuid", "title", "label"})
#: The schema key that marks a reply wrapped into one ``result`` field.
WRAPPED_RESULT = "x-fastmcp-wrap-result"
#: Package-name substrings that make a connector a secrets connector.
SECRETS_TOKENS = ("openbao", "vault", "secret", "bitwarden", "infisical", "keepass", "credential")
#: The declared verbs that make a tool a write whatever its name says.
WRITE_VERBS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
#: The effect values the SDK serves from a connector's EFFECTS table.
EFFECT_READ = "read"
EFFECT_WRITE = "write"
EFFECT_DESTRUCTIVE = "destructive"

# --- the refusal and violation codes ---

NO_EFFECT_ANNOTATIONS = "NO_EFFECT_ANNOTATIONS"
CONTRADICTORY_EFFECT_HINTS = "CONTRADICTORY_EFFECT_HINTS"
WRITE_NOT_SERVED_DESTRUCTIVE = "WRITE_NOT_SERVED_DESTRUCTIVE"
WRITE_UNDECLARED = "WRITE_UNDECLARED"
READ_NOT_SERVED_READONLY = "READ_NOT_SERVED_READONLY"
OPEN_OUTPUT_SCHEMA = "OPEN_OUTPUT_SCHEMA"
HOLLOW_READ_MODEL = "HOLLOW_READ_MODEL"
POST_READ_UNDECLARED = "POST_READ_UNDECLARED"
DECLARED_READ_WRITES = "DECLARED_READ_WRITES"
GRAPH_WRITE_NOT_SERVED_AS_DECLARED = "GRAPH_WRITE_NOT_SERVED_AS_DECLARED"
EFFECT_DECLARATION_INVALID = "EFFECT_DECLARATION_INVALID"
SERVER_UNBUILDABLE = "SERVER_UNBUILDABLE"


@dataclass(frozen=True)
class ServedEffect:
    """One served tool as the probe read it: the facts the rules judge."""

    name: str
    tags: tuple[str, ...]
    annotations: Mapping[str, Any] | None
    output_schema: Mapping[str, Any] | None
    api_declared: bool | None
    fn_declared: bool | None
    verb: str | None
    lookalike_verb: str | None = None
    lookalike_declared: bool = False

    @property
    def read_only_hint(self) -> bool | None:
        """The served ``read_only_hint``, or ``None`` without annotations."""
        return None if self.annotations is None else self.annotations.get("read_only_hint")

    @property
    def destructive_hint(self) -> bool | None:
        """The served ``destructive_hint``, or ``None`` without annotations."""
        return None if self.annotations is None else self.annotations.get("destructive_hint")

    @property
    def words(self) -> frozenset[str]:
        """The tool name split into words."""
        return frozenset(self.name.casefold().split("_"))


@dataclass(frozen=True)
class Finding:
    """One violation: the tool, the code and the detail that names the fix."""

    tool: str
    code: str
    detail: str

    @property
    def line(self) -> str:
        """The one printed line of the violation."""
        if self.tool:
            return f"{self.tool}: {self.code}: {self.detail}"
        return f"connector-effects: {self.code}: {self.detail}"


def is_value(words: frozenset[str]) -> bool:
    """True when the tool's words name content that can carry a credential."""
    return bool(words & VALUE_ALWAYS or (words & VALUE_WITH and words & VALUE_CONTEXT)) and not (words & NOT_VALUE)


def is_write_name(words: frozenset[str]) -> bool:
    """True when a write token in the name makes the tool a write (never a declaration)."""
    return bool(words & WRITE_TOKENS) and not (words & READ_HINT_TOKENS)


def is_secrets_package(name: str) -> bool:
    """True when the package name marks a secrets connector."""
    return any(token in name for token in SECRETS_TOKENS)


def is_credential_worded(name: str, tags: Sequence[str]) -> bool:
    """True when the tool name or its tags mention a credential word."""
    text = (name + " " + " ".join(tags)).casefold()
    return any(word in text for word in CREDENTIAL_WORDS)


def _field_models(field: Any, defs: Mapping[str, Any], seen: frozenset[str] = frozenset()) -> list[Mapping[str, Any]]:
    """The leaf schemas one field holds, through references, lists and alternatives."""
    if not isinstance(field, Mapping):
        return []
    defs = {**defs, **(field.get("$defs") or {})}
    reference = str(field.get("$ref") or "").removeprefix("#/$defs/")
    if reference:
        if reference in seen or reference not in defs:
            return []
        return _field_models(defs[reference], defs, seen | {reference})
    branches = [*(field.get("anyOf") or ()), *(field.get("oneOf") or ()), *(field.get("allOf") or ())]
    if field.get("type") == "array":
        branches = [field.get("items")]
    if not branches:
        return [] if field.get("type") == "null" else [{**field, "$defs": defs}]
    return [model for branch in branches for model in _field_models(branch, defs, seen)]


def _only_field(schema: Mapping[str, Any]) -> list[Mapping[str, Any]] | None:
    """What the field of a single-field model holds; ``None`` for any other model."""
    properties = schema.get("properties") or {}
    if len(properties) != 1:
        return None
    return _field_models(next(iter(properties.values())), schema.get("$defs") or {})


def _states_type(model: Mapping[str, Any]) -> bool:
    """True when a schema states a type, a constant or fields; an untyped one says nothing."""
    return bool({"type", "enum", "const", "properties"} & model.keys())


def _open_or_unnamed(model: Mapping[str, Any], *, wrapped: bool) -> bool:
    """True when one held schema leaves its content open, or is a wrapped value without named fields."""
    if model.get("properties"):
        return model.get("additionalProperties") is True
    return wrapped or model.get("type") == "object" or not _states_type(model)


def _closed_schema(tool: ServedEffect) -> bool:
    """True when the served output schema is a closed named model, also inside its only field."""
    schema = tool.output_schema or {}
    properties = schema.get("properties") or schema.get("$defs")
    if not properties or schema.get("additionalProperties") is True:
        return False
    held = _only_field(schema)
    if held is None:
        return True
    wrapped = bool(schema.get(WRAPPED_RESULT))
    return bool(held) and not any(_open_or_unnamed(model, wrapped=wrapped) for model in held)


def is_hollow_model(schema: Mapping[str, Any] | None) -> bool:
    """True when a served schema holds no field beyond an id or a name.

    A single field is hollow when it states no type or holds only hollow models;
    any other single field is the tool's whole content.
    """
    properties = set(((schema or {}).get("properties") or {}).keys())
    if not schema or not properties:
        return False
    if properties <= HOLLOW_FIELDS:
        return True
    held = _only_field(schema)
    if held is None:
        return False
    return not all(_states_type(model) for model in held) or all(is_hollow_model(model) for model in held)


def _hint_violations(tool: ServedEffect) -> list[Finding]:
    """The annotation rules: no annotations, and the contradictory hint pair."""
    bad: list[Finding] = []
    if tool.annotations is None:
        bad.append(
            Finding(tool.name, NO_EFFECT_ANNOTATIONS, "the tool serves no annotations, so it declares no effect")
        )
    elif tool.read_only_hint is True and tool.destructive_hint is True:
        bad.append(
            Finding(
                tool.name,
                CONTRADICTORY_EFFECT_HINTS,
                "served read_only_hint True AND destructive_hint True (contradictory: clients treat the pair as a "
                "plain read; a value-bearing tool is read_only_hint False + destructive_hint True)",
            )
        )
    return bad


def is_graph_write(tool: ServedEffect, effects: Mapping[str, str], *, secrets: bool) -> bool:
    """True when the ``write`` declaration covers the tool: it writes only to the ecosystem's graph.

    It never covers a tool whose method sends a write verb or is declared
    destructive, nor a value-bearing tool of a secrets connector.
    """
    return (
        effects.get(tool.name) == EFFECT_WRITE
        and tool.verb not in WRITE_VERBS
        and not (tool.api_declared or tool.fn_declared)
        and not (secrets and is_value(tool.words))
    )


def _graph_write_violations(tool: ServedEffect) -> list[Finding]:
    """A declared graph write is served as neither a read nor a destructive tool."""
    if tool.read_only_hint is False and tool.destructive_hint is False:
        return []
    return [
        Finding(
            tool.name,
            GRAPH_WRITE_NOT_SERVED_AS_DECLARED,
            "a tool declared write is served read_only_hint False and destructive_hint False "
            f"(served {tool.read_only_hint} and {tool.destructive_hint})",
        )
    ]


def _declared_read_violations(tool: ServedEffect) -> list[Finding]:
    """A declared read is checked against its own method, then against its hints."""
    if tool.verb in WRITE_VERBS or tool.api_declared or tool.fn_declared:
        why = "is declared destructive" if tool.api_declared or tool.fn_declared else f"sends {tool.verb}"
        return [Finding(tool.name, DECLARED_READ_WRITES, f"declared read, but writes: its own method {why}")]
    return _read_hint_violations(tool)


def _read_hint_violations(tool: ServedEffect) -> list[Finding]:
    """A read is served read-only."""
    if tool.read_only_hint is True:
        return []
    detail = f"a read must be served read_only (read_only_hint is {tool.read_only_hint})"
    return [Finding(tool.name, READ_NOT_SERVED_READONLY, detail)]


def _undeclared_effect_violations(tool: ServedEffect, *, destructive: bool, secrets: bool) -> list[Finding]:
    """The effect rules of a tool that no ``read`` or ``write`` declaration covers."""
    declared = bool(tool.api_declared or tool.fn_declared or destructive)
    write_verb = tool.verb in WRITE_VERBS or tool.lookalike_verb in WRITE_VERBS
    if write_verb and tool.read_only_hint is True and tool.destructive_hint is not True:
        return [
            Finding(
                tool.name,
                POST_READ_UNDECLARED,
                "a tool with a write verb is served as a read; serve it destructive with an explicit declaration",
            )
        ]
    write_word = is_write_name(tool.words) or (secrets and is_value(tool.words))
    if not (declared or write_verb or tool.lookalike_declared or write_word):
        return _read_hint_violations(tool)
    bad: list[Finding] = []
    if tool.destructive_hint is not True:
        detail = f"a write must be served destructive (destructive_hint is {tool.destructive_hint})"
        bad.append(Finding(tool.name, WRITE_NOT_SERVED_DESTRUCTIVE, detail))
    if not declared:
        bad.append(
            Finding(
                tool.name,
                WRITE_UNDECLARED,
                "a write must carry an explicit declaration (@destructive_operation on its Api method or on its "
                "served tool function); the name-token rule never counts as a declaration",
            )
        )
    return bad


def _effect_violations(tool: ServedEffect, effects: Mapping[str, str], *, secrets: bool) -> list[Finding]:
    """The effect rules: the declaration decides, and an undeclared tool is judged by all the evidence."""
    if tool.annotations is None:
        return []
    effect = effects.get(tool.name)
    if effect == EFFECT_READ:
        return _declared_read_violations(tool)
    if is_graph_write(tool, effects, secrets=secrets):
        return _graph_write_violations(tool)
    return _undeclared_effect_violations(tool, destructive=effect == EFFECT_DESTRUCTIVE, secrets=secrets)


def _schema_violations(tool: ServedEffect, *, secrets: bool, graph_write: bool) -> list[Finding]:
    """The closed-schema and hollow-model rules over a tool served without confirmation."""
    bad: list[Finding] = []
    if tool.read_only_hint is not True and not graph_write:
        return bad
    if secrets or is_credential_worded(tool.name, tool.tags):
        if not _closed_schema(tool):
            why = "on a secrets connector" if secrets else "and its name or tags mention a credential word"
            bad.append(
                Finding(
                    tool.name,
                    OPEN_OUTPUT_SCHEMA,
                    f"served without confirmation {why} but its response is not a closed named model; return a "
                    "named allowlist model with fixed non-secret fields asserted in the test, otherwise declare it destructive",
                )
            )
    if tool.read_only_hint is True and is_hollow_model(tool.output_schema):
        bad.append(
            Finding(
                tool.name,
                HOLLOW_READ_MODEL,
                "a read-only tool whose model has no field beyond an id or a name; make it destructive with its "
                "real content, or give the model its real fixed non-secret fields",
            )
        )
    return bad


@dataclass(frozen=True)
class Admitted:
    """The tools a declaration admits, listed for review: an admission is never silent."""

    declared_reads: list[str]
    unverified_reads: list[str]
    graph_writes: list[str]

    @property
    def lines(self) -> list[str]:
        """One printed line per admitted tool."""
        listed = (
            ("declared read", self.declared_reads),
            ("declared read, not verified", self.unverified_reads),
            ("declared graph write", self.graph_writes),
        )
        return [f"connector-effects: {label}: {name}" for label, names in listed for name in names]


def admitted(tools: Sequence[ServedEffect], effects: Mapping[str, str], *, secrets: bool) -> Admitted:
    """Every tool that passes on its ``read`` or ``write`` declaration; no known verb means not verified."""
    reads = [
        tool
        for tool in tools
        if effects.get(tool.name) == EFFECT_READ
        and tool.annotations is not None
        and not _declared_read_violations(tool)
    ]
    return Admitted(
        declared_reads=[tool.name for tool in reads if tool.verb],
        unverified_reads=[tool.name for tool in reads if not tool.verb],
        graph_writes=[tool.name for tool in tools if is_graph_write(tool, effects, secrets=secrets)],
    )


def evaluate(
    tools: Sequence[ServedEffect], effects: Mapping[str, str], *, package: str, effects_error: str | None = None
) -> tuple[list[Finding], Admitted]:
    """Every rule over every served tool, and the tools a declaration admits."""
    secrets = is_secrets_package(package)
    findings = [Finding("", EFFECT_DECLARATION_INVALID, effects_error)] if effects_error else []
    for tool in tools:
        findings += _hint_violations(tool)
        findings += _effect_violations(tool, effects, secrets=secrets)
        graph_write = is_graph_write(tool, effects, secrets=secrets)
        findings += _schema_violations(tool, secrets=secrets, graph_write=graph_write)
    return findings, admitted(tools, effects, secrets=secrets)


def served_effects(root: Path, package: str) -> tuple[list[ServedEffect], dict[str, str], str | None]:
    """The served tools with their effect data, the EFFECTS table and its error, if any."""
    command = [*interpreter(root), "-c", PROBE, package]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"connector-effects: {SERVER_UNBUILDABLE}: cannot start the connector interpreter: {exc}")
    lines = [line for line in done.stdout.splitlines() if line.startswith(MARKER)]
    if done.returncode or not lines:
        reason = (done.stderr.strip().splitlines() or ["no output"])[-1][:300]
        raise Unavailable(f"connector-effects: {SERVER_UNBUILDABLE}: the server of {package} did not build: {reason}")
    try:
        payload = json.loads(lines[-1][len(MARKER) :])
    except ValueError as exc:
        raise CannotRun(f"connector-effects: the probe payload does not parse: {exc}") from exc
    tools = [
        ServedEffect(
            name=str(item["name"]),
            tags=tuple(str(tag) for tag in item.get("tags") or ()),
            annotations=item.get("annotations"),
            output_schema=item.get("output_schema"),
            api_declared=item.get("api_declared"),
            fn_declared=item.get("fn_declared"),
            verb=item.get("verb"),
            lookalike_verb=item.get("lookalike_verb"),
            lookalike_declared=bool(item.get("lookalike_declared")),
        )
        for item in payload.get("tools") or []
    ]
    effects = {str(name): str(value) for name, value in (payload.get("effects") or {}).items()}
    error = payload.get("effects_error")
    return tools, effects, str(error) if error else None


def main(argv: list[str]) -> int:
    """One line per violation, exit 1 on any; ``--json`` prints the report as JSON."""
    parser = argparse.ArgumentParser(prog="connector-effects", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true", dest="as_json")
    args, _ = parser.parse_known_args(argv)
    package = connector_package(args.root)
    if package is None:
        print("connector-effects: no scion_sdk.connector entry point; not a connector, pass")
        return 0
    tools, effects, effects_error = served_effects(args.root, package)
    findings, listed = evaluate(tools, effects, package=package, effects_error=effects_error)
    if args.as_json:
        print(
            json.dumps(
                {
                    "connector": package,
                    "checked": len(tools),
                    "violations": [{"tool": f.tool, "code": f.code, "detail": f.detail} for f in findings],
                    **asdict(listed),
                }
            )
        )
    else:
        print(f"connector-effects: {len(tools)} served tool(s) of {package}; {len(findings)} violation(s)")
        for finding in findings:
            print(finding.line)
        for line in listed.lines:
            print(line)
    return 1 if findings else 0
