"""connector-effects: the served effect of every tool and the closed output schema rule.

A connector's served surface carries one effect machine: the SDK serves each tool
with its ``read_only_hint`` and ``destructive_hint`` annotations, derived from the
tool's Api declaration, and a hand-written tool states its effect through the
connector's ``EFFECTS`` table. This gate builds the connector's MCP server offline
in the connector's own interpreter, lists the tools it serves, and checks every
one of them. A connector may start a server that it builds itself, with tools the
declared connector does not have. The gate therefore also calls each such start
command, takes the server it is about to run, and checks its tools too:

* the start command and the declared connector serve the same tools, or it is
  ``SURFACES_DIFFER``; a command that cannot be started offline without settings
  is ``START_COMMAND_NOT_READABLE``, never skipped;
* a tool without annotations is a violation;
* a tool served with both ``read_only_hint`` True and ``destructive_hint`` True is
  a violation: clients treat the pair as a plain read;
* a write is served ``destructive_hint`` True and carries an explicit declaration
  (``scion_sdk.mcp.destructive.is_declared_destructive`` on its Api method or on
  its served tool function); the name-token rule never counts as a declaration;
* a read is served ``read_only_hint`` True. An undeclared tool is only called a
  read when its method sends GET and its name has no write word; any other tool
  without a sign of its effect is ``EFFECT_UNKNOWN``;
* every read whose name or tags mention a credential word, and every read of a
  secrets connector, serves a closed named output schema (``output_schema`` with
  ``properties`` and no ``additionalProperties: true``);
* a read model with only id or name fields is hollow: ``HOLLOW_READ_MODEL``; a
  single field is judged by what it holds;
* the served effect follows the declared HTTP verb: an undeclared write verb is
  never served as a read;
* an ``EFFECTS`` entry naming the tool ``read`` beats a write word in its name and
  a POST, which many search calls send. A declared read whose own method sends
  PUT, PATCH or DELETE or is declared destructive is ``DECLARED_READ_WRITES``. One
  that sends POST, and one whose method or verb is unknown, is listed as such;
* a tool that writes only our own state, the graph or the connector's own store,
  is declared ``write`` in ``EFFECTS``, served as neither hint and needs no
  confirmation. A tool whose code sends any request, GET included, or that is
  declared destructive is ``DECLARED_WRITE_LEAVES``.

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
import os
import subprocess
import tempfile
import tomllib
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pipelines_hooks.connector.served_tools import (
    ENTRY_POINT_GROUP,
    TIMEOUT_SECONDS,
    connector_package,
    interpreter,
)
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
WRITE_VERBS = ("DELETE", "PATCH", "PUT", "POST")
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

OFFLINE = ["--transport", "stdio", "--auth-type", "none"]

def confine(home):
    """Refuse a network, a port, a child process and every write outside ``home`` for this process."""
    import os
    allowed = (os.path.realpath(home) + os.sep, os.devnull)
    writing = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    changing = {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.link", "os.symlink", "os.truncate",
                "os.chmod", "os.chown", "os.utime", "shutil.rmtree"}
    leaving = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto", "subprocess.Popen",
               "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}
    def check(event, args):
        if event in leaving:
            raise OSError("the gate starts a server offline and alone: " + event + " refused")
        if event == "open" and not (args[2] or 0) & writing or event != "open" and event not in changing:
            return
        for path in args[:2] if event in ("os.rename", "os.link") else args[:1]:
            if isinstance(path, (str, bytes)) and not os.path.realpath(os.fsdecode(path)).startswith(allowed):
                raise PermissionError("the gate starts a server that writes nothing: " + os.fsdecode(path))
    sys.addaudithook(check)

def started_server(script, target, home):
    """The server a start command runs: the command is called, and its run call hands the server over."""
    from fastmcp import FastMCP
    confine(home)
    held = []
    def hold(server, *args, **kwargs):
        held.append(server)
        raise SystemExit(0)
    async def hold_async(server, *args, **kwargs):
        hold(server)
    FastMCP.run, FastMCP.run_async = hold, hold_async
    sys.argv = [script, *OFFLINE]
    module, _, function = target.partition(":")
    try:
        getattr(importlib.import_module(module), function)()
    except SystemExit:
        pass
    if not held:
        raise RuntimeError("the start command " + script + " ran no server")
    return held[0]

mcp = started_server(*sys.argv[2:5]) if len(sys.argv) > 2 else build_server(package, command_args=OFFLINE)[1]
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

REQUESTS = (r"""["'](GET|HEAD|POST|PUT|PATCH|DELETE)["']""",
            r"\b\w*(?:session|client|http|requests)\w*\.(get|head|post|put|patch|delete)\(",
            r"""\.(get|head|post|put|patch|delete)\(\s*[rbfu]*["'](?:/|https?:|\{)""")

def source_of(fn):
    try:
        return inspect.getsource(inspect.unwrap(fn))
    except (OSError, TypeError):
        return ""

def sent_by(source):
    """Every request verb that the source states."""
    return {found.upper() for pattern in REQUESTS for found in re.findall(pattern, source)}

def requests_of(name, owners, verb):
    """Every request verb in the source of the tool's own methods and of its served function."""
    sent = {verb} if verb else set()
    return sorted(sent.union(*(sent_by(source_of(fn)) for fn in [*(fn for fn, _ in owners), fns.get(name)])))

def calls_of(name):
    """The request verbs of the client methods that the served function calls by name; DESTRUCTIVE for a declared one."""
    sent = set()
    for called in set(re.findall(r"\b\w*(?:client|api)\w*\.(\w+)\(", source_of(fns.get(name)))):
        for fn in methods.get(called.removeprefix("_"), ()):
            sent |= sent_by(source_of(fn)) | ({"DESTRUCTIVE"} if declared(fn) else set())
    return sorted(sent)

def verb_of(tool, owners):
    """The declared verb; the strictest one wins, and POST is the mildest write verb."""
    found = re.search(r"Method:\s*(GET|POST|PUT|PATCH|DELETE)\b", str(tool.description or ""))
    verbs = [found.group(1)] if found else []
    for fn, operation in owners:
        try:
            verbs.append(method_tools.operation_verb(fn, operation))
        except Exception:
            continue
    verbs = [verb for verb in verbs if verb]
    return next((verb for verb in WRITE_VERBS if verb in verbs), verbs[0] if verbs else None)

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
        "requests": requests_of(name, owners, verb),
        "calls": calls_of(name),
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
#: The one write verb a declared read may send: many search calls are a POST.
READABLE_WRITE_VERB = "POST"
#: The effect values the SDK serves from a connector's EFFECTS table.
EFFECT_READ = "read"
EFFECT_WRITE = "write"
EFFECT_DESTRUCTIVE = "destructive"

#: The surface of the declared connector; every other surface is named by its start command.
DECLARED_SURFACE = "the declared connector"
#: The function name of a connector's own start command, and the SDK's shared one.
START_FUNCTION = "mcp_server"
SDK_START = "scion_sdk.cli:serve"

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
EFFECT_UNKNOWN = "EFFECT_UNKNOWN"
SURFACES_DIFFER = "SURFACES_DIFFER"
START_COMMAND_NOT_READABLE = "START_COMMAND_NOT_READABLE"
WRITE_NOT_SERVED_AS_DECLARED = "WRITE_NOT_SERVED_AS_DECLARED"
DECLARED_WRITE_LEAVES = "DECLARED_WRITE_LEAVES"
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
    requests: tuple[str, ...] = ()
    calls: tuple[str, ...] = ()
    lookalike_verb: str | None = None
    lookalike_declared: bool = False
    surface: str = DECLARED_SURFACE

    @property
    def read_only_hint(self) -> bool | None:
        """The served ``read_only_hint``, or ``None`` without annotations."""
        return None if self.annotations is None else self.annotations.get("read_only_hint")

    @property
    def destructive_hint(self) -> bool | None:
        """The served ``destructive_hint``, or ``None`` without annotations."""
        return None if self.annotations is None else self.annotations.get("destructive_hint")

    @property
    def sent(self) -> frozenset[str]:
        """Every request verb known for the tool: the declared one, the ones in its code and each write it calls."""
        stated = {self.verb} if self.verb else set()
        return frozenset(self.requests) | stated | (frozenset(self.calls) & WRITE_VERBS)

    @property
    def calls_destructive(self) -> bool:
        """True when its served function calls a client method that is declared destructive."""
        return "DESTRUCTIVE" in self.calls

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


def is_declared_read(tool: ServedEffect, effects: Mapping[str, str], *, secrets: bool) -> bool:
    """True when the ``read`` declaration covers the tool; never a value-bearing tool of a secrets connector."""
    return effects.get(tool.name) == EFFECT_READ and not (secrets and is_value(tool.words))


def is_own_write(tool: ServedEffect, effects: Mapping[str, str], *, secrets: bool) -> bool:
    """True when the ``write`` declaration covers the tool: it writes only our own state.

    Own state is the graph or the connector's own store. The declaration never
    covers a tool whose code sends a request, GET included, that calls a client
    method which writes, or that is declared destructive, nor a value-bearing tool of a secrets connector.
    """
    return effects.get(tool.name) == EFFECT_WRITE and not _leaves(tool, secrets=secrets)


def _leaves(tool: ServedEffect, *, secrets: bool) -> str:
    """Why a tool is more than a write to our own state; empty when nothing shows it."""
    if tool.api_declared or tool.fn_declared or tool.calls_destructive:
        return "it is declared destructive"
    if tool.sent:
        return f"its code sends {', '.join(sorted(tool.sent))}"
    return "it returns a secret value" if secrets and is_value(tool.words) else ""


def _declared_write_violations(tool: ServedEffect, *, secrets: bool) -> list[Finding]:
    """A declared write stays inside our own state and is served as neither a read nor a destructive tool."""
    why = _leaves(tool, secrets=secrets)
    if why:
        return [Finding(tool.name, DECLARED_WRITE_LEAVES, f"declared write, but not only to our own state: {why}")]
    if tool.read_only_hint is False and tool.destructive_hint is False:
        return []
    detail = (
        "a tool declared write is served read_only_hint False and destructive_hint False "
        f"(served {tool.read_only_hint} and {tool.destructive_hint})"
    )
    return [Finding(tool.name, WRITE_NOT_SERVED_AS_DECLARED, detail)]


def _declared_read_violations(tool: ServedEffect) -> list[Finding]:
    """A declared read is checked against its own code, then against its hints."""
    destructive = tool.api_declared or tool.fn_declared or tool.calls_destructive
    writes = sorted(tool.sent & (WRITE_VERBS - {READABLE_WRITE_VERB}))
    if destructive or writes:
        why = "is declared destructive" if destructive else f"sends {', '.join(writes)}"
        return [Finding(tool.name, DECLARED_READ_WRITES, f"declared read, but writes: its own method {why}")]
    return _read_hint_violations(tool)


def _read_hint_violations(tool: ServedEffect) -> list[Finding]:
    """A read is served read-only."""
    if tool.read_only_hint is True:
        return []
    detail = f"a read must be served read_only (read_only_hint is {tool.read_only_hint})"
    return [Finding(tool.name, READ_NOT_SERVED_READONLY, detail)]


def _undeclared_read_violations(tool: ServedEffect) -> list[Finding]:
    """A tool with no sign of a write: only a GET with no write word may be called a read."""
    if tool.read_only_hint is True:
        return []
    if tool.verb == "GET" and not tool.words & WRITE_TOKENS:
        return _read_hint_violations(tool)
    detail = (
        "nothing shows what the tool does and it states no effect; read its code, then declare it "
        "read, write or destructive"
    )
    return [Finding(tool.name, EFFECT_UNKNOWN, detail)]


def _undeclared_effect_violations(tool: ServedEffect, *, destructive: bool, secrets: bool) -> list[Finding]:
    """The effect rules of a tool that no ``read`` or ``write`` declaration covers."""
    declared = bool(tool.api_declared or tool.fn_declared or destructive)
    write_verb = tool.verb in WRITE_VERBS or tool.lookalike_verb in WRITE_VERBS
    if write_verb and tool.read_only_hint is True and tool.destructive_hint is not True:
        return [
            Finding(
                tool.name,
                POST_READ_UNDECLARED,
                "a tool with a write verb is served as a read; serve it destructive with an explicit declaration, or "
                "declare a POST that changes nothing read in EFFECTS",
            )
        ]
    write_word = is_write_name(tool.words) or (secrets and is_value(tool.words))
    if not (declared or write_verb or tool.lookalike_declared or write_word):
        return _undeclared_read_violations(tool)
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
    if is_declared_read(tool, effects, secrets=secrets):
        return _declared_read_violations(tool)
    if effect == EFFECT_WRITE:
        return _declared_write_violations(tool, secrets=secrets)
    return _undeclared_effect_violations(tool, destructive=effect == EFFECT_DESTRUCTIVE, secrets=secrets)


def _schema_violations(tool: ServedEffect, *, secrets: bool, own_write: bool) -> list[Finding]:
    """The closed-schema and hollow-model rules over a tool served without confirmation."""
    bad: list[Finding] = []
    if tool.read_only_hint is not True and not own_write:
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
    post_reads: list[str]
    unverified_reads: list[str]
    own_writes: list[str]
    reading_writes: list[str]

    @property
    def lines(self) -> list[str]:
        """One printed line per admitted tool."""
        listed = (
            ("declared read", self.declared_reads),
            ("declared read, sends POST", self.post_reads),
            ("declared read, not verified", self.unverified_reads),
            ("declared write to our own state", self.own_writes),
            ("declared write to our own state, reads through the client", self.reading_writes),
        )
        return [f"connector-effects: {label}: {name}" for label, names in listed for name in names]


def admitted(tools: Sequence[ServedEffect], effects: Mapping[str, str], *, secrets: bool) -> Admitted:
    """Every tool that passes on its ``read`` or ``write`` declaration; no known verb means not verified."""
    tools = list({tool.name: tool for tool in tools}.values())
    reads = [
        tool
        for tool in tools
        if is_declared_read(tool, effects, secrets=secrets)
        and tool.annotations is not None
        and not _declared_read_violations(tool)
    ]
    own = [tool for tool in tools if is_own_write(tool, effects, secrets=secrets)]
    return Admitted(
        declared_reads=[tool.name for tool in reads if tool.sent and READABLE_WRITE_VERB not in tool.sent],
        post_reads=[tool.name for tool in reads if READABLE_WRITE_VERB in tool.sent],
        unverified_reads=[tool.name for tool in reads if not tool.sent],
        own_writes=[tool.name for tool in own if "GET" not in tool.calls],
        reading_writes=[tool.name for tool in own if "GET" in tool.calls],
    )


def surface_findings(tools: Sequence[ServedEffect]) -> list[Finding]:
    """The tools a start command serves and the declared connector does not, or the reverse."""
    names: dict[str, set[str]] = {DECLARED_SURFACE: set()}
    for tool in tools:
        names.setdefault(tool.surface, set()).add(tool.name)
    declared = names.pop(DECLARED_SURFACE)
    findings = []
    for command, served in names.items():
        if served == declared:
            continue
        detail = (
            f"{command} serves {len(served)} tool(s), the declared connector {len(declared)}; "
            f"only started: {_some(served - declared)}; only declared: {_some(declared - served)}"
        )
        findings.append(Finding("", SURFACES_DIFFER, detail))
    return findings


def _some(names: set[str]) -> str:
    """The first names of a set and how many there are."""
    shown = ", ".join(sorted(names)[:5])
    return f"{len(names)} ({shown}{', ...' if len(names) > 5 else ''})" if names else "0"


def evaluate(
    tools: Sequence[ServedEffect], effects: Mapping[str, str], *, package: str, effects_error: str | None = None
) -> tuple[list[Finding], Admitted]:
    """Every rule over every served tool of every surface, and the tools a declaration admits."""
    secrets = is_secrets_package(package)
    findings = [Finding("", EFFECT_DECLARATION_INVALID, effects_error)] if effects_error else []
    findings += surface_findings(tools)
    for tool in tools:
        findings += _hint_violations(tool)
        findings += _effect_violations(tool, effects, secrets=secrets)
        own_write = is_own_write(tool, effects, secrets=secrets)
        findings += _schema_violations(tool, secrets=secrets, own_write=own_write)
    # A tool with the same fault on two surfaces is one finding.
    return list(dict.fromkeys(findings)), admitted(tools, effects, secrets=secrets)


def start_commands(root: Path) -> list[tuple[str, str]]:
    """The console scripts that start a server the connector builds itself: name and target.

    A script with the connector's name counts when no script names a start
    function: beside one it is a command-line tool.
    """
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    declared = project.get("entry-points", {}).get(ENTRY_POINT_GROUP, {})
    scripts = sorted(project.get("scripts", {}).items())
    own = [(name, target) for name, target in scripts if target.endswith(f":{START_FUNCTION}")]
    if own or SDK_START in dict(scripts).values():
        return own
    return [(name, target) for name, target in scripts if name in declared]


def _probe(command: Sequence[str], package: str, *, cwd: Path, env: Mapping[str, str] | None) -> dict[str, Any]:
    """The payload of one probe run in the connector's interpreter; ``Unavailable`` states why there is none."""
    try:
        done = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"connector-effects: {SERVER_UNBUILDABLE}: cannot start the connector interpreter: {exc}")
    lines = [line for line in done.stdout.splitlines() if line.startswith(MARKER)]
    if done.returncode or not lines:
        reason = (done.stderr.strip().splitlines() or ["no output"])[-1][:300]
        raise Unavailable(f"connector-effects: {SERVER_UNBUILDABLE}: the server of {package} did not build: {reason}")
    try:
        return dict(json.loads(lines[-1][len(MARKER) :]))
    except ValueError as exc:
        raise CannotRun(f"connector-effects: the probe payload does not parse: {exc}") from exc


def _served(payload: Mapping[str, Any], surface: str) -> list[ServedEffect]:
    """The tools of one probe payload."""
    return [
        ServedEffect(
            name=str(item["name"]),
            tags=tuple(str(tag) for tag in item.get("tags") or ()),
            annotations=item.get("annotations"),
            output_schema=item.get("output_schema"),
            api_declared=item.get("api_declared"),
            fn_declared=item.get("fn_declared"),
            verb=item.get("verb"),
            requests=tuple(item.get("requests") or ()),
            calls=tuple(item.get("calls") or ()),
            lookalike_verb=item.get("lookalike_verb"),
            lookalike_declared=bool(item.get("lookalike_declared")),
            surface=surface,
        )
        for item in payload.get("tools") or []
    ]


def _python(root: Path) -> str:
    """The path of the connector's interpreter, so a start command needs neither uv nor the repository as its directory."""
    python = interpreter(root)
    command = [*python, "-c", "import sys; print(sys.executable)"]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"connector-effects: {SERVER_UNBUILDABLE}: cannot start the connector interpreter: {exc}")
    return python[0] if len(python) == 1 else done.stdout.strip()


def started_effects(root: Path, package: str) -> tuple[list[ServedEffect], list[Finding]]:
    """The tools of every own start command, and one finding for each command that cannot be read.

    A command runs in an empty home without the caller's environment. It gets no
    network, port or child process and writes only into that home, so it reads no
    live setting, reaches no system and leaves the repository as it is.
    """
    tools: list[ServedEffect] = []
    findings: list[Finding] = []
    commands = start_commands(root)
    python = _python(root) if commands else ""
    for name, target in commands:
        with tempfile.TemporaryDirectory() as home:
            env = {
                "HOME": home,
                "TMPDIR": home,
                "PATH": os.environ.get("PATH", os.defpath),
                "PYTHONPATH": str(root.resolve()),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            try:
                payload = _probe([python, "-c", PROBE, package, name, target, home], package, cwd=Path(home), env=env)
            except Unavailable as exc:
                detail = f"{name} does not start offline without settings, so its tools are unknown: {exc}"
                findings.append(Finding("", START_COMMAND_NOT_READABLE, detail))
                continue
        tools += _served(payload, name)
    return tools, findings


def served_effects(root: Path, package: str) -> tuple[list[ServedEffect], dict[str, str], str | None]:
    """The tools of the declared connector with their effect data, the EFFECTS table and its error, if any."""
    payload = _probe([*interpreter(root), "-c", PROBE, package], package, cwd=root, env=None)
    effects = {str(name): str(value) for name, value in (payload.get("effects") or {}).items()}
    error = payload.get("effects_error")
    return _served(payload, DECLARED_SURFACE), effects, str(error) if error else None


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
    started, unreadable = started_effects(args.root, package)
    tools += started
    findings, listed = evaluate(tools, effects, package=package, effects_error=effects_error)
    findings = unreadable + findings
    if args.as_json:
        print(
            json.dumps(
                {
                    "connector": package,
                    "checked": len({tool.name for tool in tools}),
                    "surfaces": dict(Counter(tool.surface for tool in tools)),
                    "violations": [{"tool": f.tool, "code": f.code, "detail": f.detail} for f in findings],
                    **asdict(listed),
                }
            )
        )
    else:
        print(
            f"connector-effects: {len({tool.name for tool in tools})} served tool(s) of {package}; {len(findings)} violation(s)"
        )
        for finding in findings:
            print(finding.line)
        for line in listed.lines:
            print(line)
    return 1 if findings else 0
