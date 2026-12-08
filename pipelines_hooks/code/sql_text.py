"""Shared SQL-text utilities for the two query-security gates (PIPE-GATES-R114).

``sql-interpolation`` and ``select-star`` read SQL text differently — one
parses Python sources, the other scans SQL, Python and TypeScript/JavaScript
text — but they share the SQL-shape heuristic that decides when a piece of
text is a SQL statement, the star-projection pattern, the per-repository
``exclude`` policy read, and the empty-universe refusal: a gate that reads
nothing proves nothing.
"""

from __future__ import annotations

import re
from fnmatch import fnmatch
from pathlib import Path

from pipelines_hooks.core.config import load_config, string_tuple
from pipelines_hooks.core.errors import CannotRun

#: The statement verbs that anchor a SQL-shape check.
SQL_VERBS = (
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "MERGE",
    "REPLACE",
    "CREATE",
    "ALTER",
    "DROP",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "WITH",
)

#: The clause markers that must accompany an anchored verb.
CLAUSE_MARKERS = (
    "FROM",
    "WHERE",
    "JOIN",
    "INTO",
    "VALUES",
    "SET",
    "ON",
    "USING",
    "HAVING",
    r"GROUP\s+BY",
    r"ORDER\s+BY",
    "LIMIT",
    "RETURNING",
    "TABLE",
    "INDEX",
    "UPDATE",
)

_SQL_SHAPE_RE = re.compile(rf"\s*(?:{'|'.join(SQL_VERBS)})\b", re.IGNORECASE)
_CLAUSE_MARKER_RE = re.compile(rf"\b(?:{'|'.join(CLAUSE_MARKERS)})\b", re.IGNORECASE)

#: A ``SELECT`` that projects every column: a bare ``*`` or a table-qualified
#: ``t.*``. ``COUNT(*)`` is an aggregate call, not a projection, and does not
#: match: the projection list holds only ``DISTINCT``/``ALL`` and an optional
#: ``table.`` qualifier before the star.
STAR_PROJECTION_RE = re.compile(
    r"SELECT\s+(?:DISTINCT\s+|ALL\s+)?(?:\w+\s*\.\s*)*\*",
    re.IGNORECASE,
)


def is_sql_shaped(text: str) -> bool:
    """Whether ``text`` reads as a SQL statement: an anchored verb plus a clause marker.

    The anchor is what keeps prose out: an error message that merely contains
    the word ``SELECT`` does not start with a statement verb, and a statement
    that starts with one but carries no clause marker is not a query either.
    """
    return bool(_SQL_SHAPE_RE.match(text)) and bool(_CLAUSE_MARKER_RE.search(text))


def policy_exclude(root: Path, section: str) -> tuple[str, ...]:
    """The ``exclude`` glob array of one policy section, empty when absent."""
    table = load_config(root).section(section)
    if not table.get("exclude"):
        return ()
    return string_tuple(table["exclude"], f"{section}.exclude")


def excluded(rel: str, patterns: tuple[str, ...]) -> bool:
    """Whether a repository-relative POSIX path matches any policy glob."""
    return any(fnmatch(rel, pattern) for pattern in patterns)


def refuse_empty_universe(gate: str) -> CannotRun:
    """The empty-universe refusal: a gate that reads nothing proves nothing."""
    return CannotRun(f"{gate}: no source file to scan; a gate that reads nothing proves nothing")
