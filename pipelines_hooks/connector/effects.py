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
* a read model with only id or name fields, or with a single field, is hollow:
  ``HOLLOW_READ_MODEL``;
* the served effect follows the declared HTTP verb: a POST served as a read is
  allowed only through an explicit per-method read declaration (an ``EFFECTS``
  entry naming the tool ``read``); anything not explicitly declared stays
  destructive.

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
from dataclasses import dataclass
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
from scion_sdk.connector import build_server
from scion_sdk.mcp.destructive import is_declared_destructive

package = sys.argv[1]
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
methods, privates = {}, {}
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
                if not callable(fn):
                    continue
                if mname.startswith("_"):
                    privates.setdefault(mname[1:], fn)
                else:
                    methods.setdefault(mname, fn)
except Exception:
    pass

effects, effects_error = {}, None
try:
    from scion_sdk.mcp.declared_effects import declared_effects
except ModuleNotFoundError:
    declared_effects = None
if declared_effects is not None:
    try:
        effects = declared_effects(package)
    except Exception as exc:
        effects_error = str(exc)[:200]

def match(name, table):
    for candidate in table:
        if name == candidate or name.endswith("_" + candidate):
            return candidate
    return None

def declared(fn):
    try:
        return bool(is_declared_destructive(fn)) if fn is not None else None
    except Exception:
        return None

def verb_of(tool, method, owner):
    found = re.search(r"Method:\s*(GET|POST|PUT|PATCH|DELETE)\b", str(tool.description or ""))
    if found:
        return found.group(1)
    if owner is None:
        return None
    try:
        from scion_sdk.mcp.method_tools import operation_verb
        return operation_verb(owner)
    except Exception:
        return None

tools = []
for name, tool in sorted(served.items()):
    ann = getattr(tool, "annotations", None)
    annotations = None
    if ann is not None:
        annotations = {
            "read_only_hint": getattr(ann, "read_only_hint", None),
            "destructive_hint": getattr(ann, "destructive_hint", None),
        }
    method = match(name, methods) or match(name, privates)
    owner = methods.get(method) if method in methods else privates.get(method) if method else None
    tools.append({
        "name": str(name),
        "description": str(tool.description or ""),
        "tags": sorted(str(tag) for tag in (getattr(tool, "tags", None) or [])),
        "annotations": annotations,
        "output_schema": getattr(tool, "output_schema", None),
        "api_method": method,
        "api_declared": declared(methods.get(method)) if method in methods else (
            declared(privates.get(method)) if method else None),
        "fn_declared": declared(fns.get(name)),
        "verb": verb_of(tool, method, owner),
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
#: Package-name substrings that make a connector a secrets connector.
SECRETS_TOKENS = ("openbao", "vault", "secret", "bitwarden", "infisical", "keepass", "credential")
#: The declared verbs that make a tool a write whatever its name says.
WRITE_VERBS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
#: The effect values the SDK serves from a connector's EFFECTS table.
EFFECT_READ = "read"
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


def _closed_schema(tool: ServedEffect) -> bool:
    """True when the served output schema is a closed named model."""
    schema = tool.output_schema or {}
    properties = schema.get("properties") or schema.get("$defs")
    return bool(properties) and schema.get("additionalProperties") is not True


def is_hollow_model(schema: Mapping[str, Any] | None) -> bool:
    """True when a served schema holds no field beyond an id or a name, or one field."""
    properties = set(((schema or {}).get("properties") or {}).keys())
    return bool(properties) and (properties <= HOLLOW_FIELDS or len(properties) == 1)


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


def _effect_violations(tool: ServedEffect, effects: Mapping[str, str], *, secrets: bool) -> tuple[list[Finding], bool]:
    """The effect rules; the second value is whether the tool is an admitted POST read."""
    if tool.annotations is None:
        return [], False
    declared = bool(tool.api_declared or tool.fn_declared or effects.get(tool.name) == EFFECT_DESTRUCTIVE)
    declared_read = effects.get(tool.name) == EFFECT_READ
    served_as_read = tool.read_only_hint is True and tool.destructive_hint is not True
    if tool.verb in WRITE_VERBS and served_as_read and not declared_read:
        return (
            [
                Finding(
                    tool.name,
                    POST_READ_UNDECLARED,
                    "a write verb served as a read is allowed only through an explicit per-method read declaration "
                    "(an EFFECTS entry naming the tool read); anything not explicitly declared stays destructive",
                )
            ],
            False,
        )
    bad: list[Finding] = []
    is_write = not declared_read and (
        declared or is_write_name(tool.words) or (tool.verb in WRITE_VERBS) or (secrets and is_value(tool.words))
    )
    if is_write:
        if tool.destructive_hint is not True:
            bad.append(
                Finding(
                    tool.name,
                    WRITE_NOT_SERVED_DESTRUCTIVE,
                    f"a write must be served destructive (destructive_hint is {tool.destructive_hint})",
                )
            )
        if not declared:
            bad.append(
                Finding(
                    tool.name,
                    WRITE_UNDECLARED,
                    "a write must carry an explicit declaration (@destructive_operation on its Api method or on its "
                    "served tool function); the name-token rule never counts as a declaration",
                )
            )
    elif tool.read_only_hint is not True:
        bad.append(
            Finding(
                tool.name,
                READ_NOT_SERVED_READONLY,
                f"a read must be served read_only (read_only_hint is {tool.read_only_hint})",
            )
        )
    return bad, bool(tool.verb in WRITE_VERBS and declared_read and served_as_read)


def _schema_violations(tool: ServedEffect, *, secrets: bool) -> list[Finding]:
    """The closed-schema and hollow-model rules over a served read."""
    bad: list[Finding] = []
    if tool.read_only_hint is not True:
        return bad
    if secrets or is_credential_worded(tool.name, tool.tags):
        if not _closed_schema(tool):
            why = "on a secrets connector" if secrets else "and its name or tags mention a credential word"
            bad.append(
                Finding(
                    tool.name,
                    OPEN_OUTPUT_SCHEMA,
                    f"a read-only {why} but its response is not a closed named model; return a named allowlist "
                    "model with fixed non-secret fields asserted in the test, otherwise declare it destructive",
                )
            )
    if is_hollow_model(tool.output_schema):
        bad.append(
            Finding(
                tool.name,
                HOLLOW_READ_MODEL,
                "a read-only tool whose model has no field beyond an id or a name; make it destructive with its "
                "real content, or give the model its real fixed non-secret fields",
            )
        )
    return bad


def evaluate(
    tools: Sequence[ServedEffect], effects: Mapping[str, str], *, package: str, effects_error: str | None = None
) -> tuple[list[Finding], list[str]]:
    """Every rule over every served tool; the POST reads the gate admits."""
    findings: list[Finding] = []
    post_reads: list[str] = []
    secrets = is_secrets_package(package)
    if effects_error:
        findings.append(Finding("", EFFECT_DECLARATION_INVALID, effects_error))
    for tool in tools:
        findings += _hint_violations(tool)
        effect_bad, admitted = _effect_violations(tool, effects, secrets=secrets)
        findings += effect_bad
        findings += _schema_violations(tool, secrets=secrets)
        if admitted:
            post_reads.append(tool.name)
    return findings, post_reads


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
    findings, post_reads = evaluate(tools, effects, package=package, effects_error=effects_error)
    if args.as_json:
        print(
            json.dumps(
                {
                    "connector": package,
                    "checked": len(tools),
                    "violations": [{"tool": f.tool, "code": f.code, "detail": f.detail} for f in findings],
                    "post_reads": post_reads,
                }
            )
        )
    else:
        print(f"connector-effects: {len(tools)} served tool(s) of {package}; {len(findings)} violation(s)")
        for finding in findings:
            print(finding.line)
        for name in post_reads:
            print(f"connector-effects: POST read declared: {name}")
    return 1 if findings else 0
