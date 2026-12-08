"""sql-interpolation: SQL statement text is never built by interpolation.

A SQL statement reaches the database as text. When that text is built by an
f-string, a percent-format, a concatenation or a ``format`` call, a runtime
value lands inside the statement itself: the one injection class a bound
parameter cannot catch, because the value never travels as a parameter at
all. This gate parses every tracked Python source and refuses each
interpolation construct whose literal text is SQL-shaped (row
PIPE-GATES-R114.1).

Within an f-string the slot decides the verdict. A value slot — a position
after ``=``, ``IN``, ``VALUES`` or anywhere a literal belongs — is always a
finding: only a bound parameter carries a value. An identifier slot — a table,
index, column or schema name after ``FROM``, ``INTO``, ``JOIN``, ``TABLE`` and
friends — passes only through a recognized guard: a validation call by name,
a one-hop local helper that calls one, a driver quoting primitive, a
``*IDENTIFIER*`` regex ``fullmatch``, an ALL-CAPS module constant, a
module-level guard-assigned constant, a guard call in an enclosing lexical
scope, or a ``!r``/``!a`` conversion. The percent-format, concatenation and
``format``-call forms carry no reliable slot geometry, so they are findings
outright.

SQL-shaped means an anchored statement verb plus a clause marker: prose that
merely contains query words is not a finding. A statement assembled from
fragments none of which is SQL-shaped is out of scope; values bind through
placeholders and the statement text stays literal.

A finding line is ``SQL_INTERPOLATION <path>:<line>``. Exit 0 clean, 1
findings, 2 cannot-run: an empty universe, a syntax error or an unreadable
source is a refusal, never a quiet pass. Policy
``[tool.pipelines_hooks.sql_interpolation]``: ``exclude`` is an array of glob
patterns. No baseline and no allowance.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Container
from pathlib import Path

from pipelines_hooks.code.sql_text import excluded, is_sql_shaped, policy_exclude, refuse_empty_universe
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.tracked import skipped, tracked_or_walked

FINDING = "SQL_INTERPOLATION"

#: The fleet's identifier-validation family: a call by any of these names is a
#: recognized guard. An explicit set, never a prefix or a substring match.
GUARD_NAMES = frozenset(
    {
        "validate_identifier",
        "validate_sql_identifier",
        "quote_sql_identifier",
        "quote_ident",
        "_require_sql_identifier",
        "_require_identifier",
        "_require_database_identifier",
        "_schema_identifier",
        "sanitize_label",
        "_sanitize_label",
        "safe_label",
        "_safe_rel_type",
        "_safe_ident",
    }
)

#: A driver's own quoting primitive (``Identifier(...)``) is always safe.
_SAFE_ATTR_CALLS = frozenset({"Identifier"})

#: A regex object plausibly gating identifiers: ``..._IDENTIFIER..._RE.fullmatch(...)``.
_IDENTIFIER_REGEX_NAME_RE = re.compile("IDENTIFIER", re.IGNORECASE)

#: Literal text ending in a quote means the next slot is a bare, quoted or
#: backticked identifier position.
_QUOTE_SUFFIX_RE = re.compile(r"[\"`:]\Z")

#: Literal text ending in one of these DDL keywords means the next slot is a
#: bare identifier position.
_KEYWORD_SUFFIX_RE = re.compile(
    r"\b(TABLE|INDEX|EXTENSION|POLICY|COLUMN|EXISTS|ON|FROM|TO|INTO|UPDATE|JOIN|USING|REFERENCES)\s?\Z",
    re.IGNORECASE,
)

#: A PEP8 module-constant name: a fixed, code-controlled compile-time symbol,
#: never runtime or caller data.
_CONSTANT_NAME_RE = re.compile(r"^_*[A-Z][A-Z0-9_]*$")

#: ``!r`` and ``!a`` conversions quote the value; they never inline a bare name.
_SAFE_CONVERSIONS = frozenset({ord("r"), ord("a")})


def _callee_name(func: ast.expr) -> str | None:
    """Best-effort bare-or-attribute name of a call's callee."""
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _is_guard_call(call: ast.Call, guards: Container[str]) -> bool:
    """Whether ``call`` is a recognized identifier-validation guard."""
    name = _callee_name(call.func)
    if name in guards:
        return True
    if name in _SAFE_ATTR_CALLS and isinstance(call.func, ast.Attribute):
        return True
    return (
        name in ("fullmatch", "match", "search")
        and isinstance(call.func, ast.Attribute)
        and isinstance(call.func.value, ast.Name)
        and bool(_IDENTIFIER_REGEX_NAME_RE.search(call.func.value.id))
    )


def _local_guard_names(tree: ast.Module) -> set[str]:
    """One-hop closure: a function of this file that calls a base guard is itself a guard."""
    names = set(GUARD_NAMES)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            calls = [child for child in ast.walk(node) if isinstance(child, ast.Call)]
            if any(_is_guard_call(call, GUARD_NAMES) for call in calls):
                names.add(node.name)
    return names


def _validated_constants(tree: ast.Module, guards: set[str]) -> set[str]:
    """Module-level names assigned from a recognized guard call are pre-validated."""
    found: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets: list[ast.expr] = list(node.targets)
            value: ast.expr = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        else:
            continue
        if not isinstance(value, ast.Call) or not _is_guard_call(value, guards):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                found.add(target.id)
    return found


def _enclosing_functions(tree: ast.Module, lineno: int) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Every function whose body spans ``lineno`` — a closure shares its enclosing bindings."""
    out: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            end = node.end_lineno or node.lineno
            if node.lineno <= lineno <= end:
                out.append(node)
    return out


def _scope_has_guard_call(scope: ast.AST, guards: set[str]) -> bool:
    calls = [child for child in ast.walk(scope) if isinstance(child, ast.Call)]
    return any(_is_guard_call(call, guards) for call in calls)


def _literal_text(node: ast.expr) -> str:
    """The literal (non-runtime) text of an expression, in source order."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            part.value for part in node.values if isinstance(part, ast.Constant) and isinstance(part.value, str)
        )
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _literal_text(node.left) + _literal_text(node.right)
    return ""


def _has_runtime(node: ast.expr) -> bool:
    """Whether an expression carries a value the scan cannot read as literal text."""
    if isinstance(node, ast.Constant):
        return False
    if isinstance(node, ast.JoinedStr):
        return any(isinstance(part, ast.FormattedValue) for part in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _has_runtime(node.left) or _has_runtime(node.right)
    return True


def _collect_sites(tree: ast.Module) -> list[ast.expr]:
    """Every interpolation construct whose literal text is SQL-shaped."""
    sites: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            has_slot = any(isinstance(part, ast.FormattedValue) for part in node.values)
            if has_slot and is_sql_shaped(_literal_text(node)):
                sites.append(node)
        elif isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Mod):
                if is_sql_shaped(_literal_text(node.left)):
                    sites.append(node)
            elif isinstance(node.op, ast.Add):
                if _has_runtime(node) and is_sql_shaped(_literal_text(node)):
                    sites.append(node)
        elif isinstance(node, ast.Call):
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "format"
                and isinstance(func.value, ast.Constant)
                and isinstance(func.value.value, str)
                and bool(node.args or node.keywords)
                and is_sql_shaped(func.value.value)
            ):
                sites.append(node)
    return sites


def _is_identifier_slot(prefix: str) -> bool:
    """Whether the literal text touching a slot ends in an identifier position."""
    tail = prefix.rstrip()
    return bool(_QUOTE_SUFFIX_RE.search(tail) or _KEYWORD_SUFFIX_RE.search(tail))


def _slot_is_guarded(
    slot: ast.FormattedValue, prefix: str, tree: ast.Module, guards: set[str], validated: set[str]
) -> bool:
    """Whether an identifier slot's value passes through a recognized guard."""
    if not _is_identifier_slot(prefix):
        return False
    if slot.conversion in _SAFE_CONVERSIONS:
        return True
    value = slot.value
    if isinstance(value, ast.Call) and _is_guard_call(value, guards):
        return True
    if isinstance(value, ast.Name) and (_CONSTANT_NAME_RE.match(value.id) or value.id in validated):
        return True
    return any(_scope_has_guard_call(scope, guards) for scope in _enclosing_functions(tree, slot.lineno))


def _fstring_violates(node: ast.JoinedStr, tree: ast.Module, guards: set[str], validated: set[str]) -> bool:
    """One bad slot is one violation: a value slot, or an identifier slot without a guard."""
    prefix = ""
    for part in node.values:
        if isinstance(part, ast.Constant):
            prefix += part.value if isinstance(part.value, str) else ""
            continue
        if isinstance(part, ast.FormattedValue):
            if not _slot_is_guarded(part, prefix, tree, guards, validated):
                return True
            prefix = ""
    return False


def _file_findings(rel: str, tree: ast.Module) -> list[str]:
    guards = _local_guard_names(tree)
    validated = _validated_constants(tree, guards)
    found: list[str] = []
    for site in _collect_sites(tree):
        if isinstance(site, ast.JoinedStr) and not _fstring_violates(site, tree, guards, validated):
            continue
        found.append(f"{FINDING} {rel}:{site.lineno}")
    return found


def scan(root: Path) -> tuple[list[str], int]:
    """Every finding under ``root`` and the number of files scanned."""
    exclude = policy_exclude(root, "sql_interpolation")
    findings: list[str] = []
    scanned = 0
    for path in tracked_or_walked(root, ("*.py",), root=root):
        rel = path.relative_to(root).as_posix()
        if skipped(path) or excluded(rel, exclude):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise CannotRun(f"sql-interpolation: cannot read {rel}: {exc}") from exc
        try:
            tree = ast.parse(text, filename=rel)
        except SyntaxError as exc:
            raise CannotRun(f"sql-interpolation: cannot parse {rel}: {exc}") from exc
        scanned += 1
        findings += _file_findings(rel, tree)
    if scanned == 0:
        raise refuse_empty_universe("sql-interpolation")
    return sorted(set(findings)), scanned


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sql-interpolation", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    root = repo_root(parser.parse_args(argv).root)
    found, scanned = scan(root)
    for finding in found:
        print(finding)
    if found:
        print(f"sql-interpolation: FAIL ({len(found)} violation(s) in {scanned} file(s))")
        return 1
    print(f"sql-interpolation: OK (0 violations in {scanned} file(s))")
    return 0
