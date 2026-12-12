"""The typed formal field: a requirement row's ``Formal:`` clause, as typed data.

PIPE-CONNSPEC-R191.1. The row contract (``reference/spec-standard.md``, States)
lets a row name its theorem as ``Formal: <namespace>/<name>``. The model
``formal/models/spec-status-field.lean`` proves the field total and typed
(``st/formal_field_is_typed``): every row's field is absent, or names exactly
one theorem reference, or is malformed. This module is the Python reading of
that contract over the requirement text:

* :func:`clauses` extracts the clause payloads a row body carries;
* :func:`parse_clause` is the typed parse of one payload — the theorem
  reference, or ``None`` when malformed;
* :func:`validate` refuses a row whose field names no theorem, several
  theorems, or a malformed clause, by name (:data:`FORMAL_CHECK_FAILED`),
  instead of ignoring it.

The payload grammar mirrors the model: surrounding whitespace is ignored, the
payload is exactly one ``<namespace>/<name>`` reference, the namespace's
characters are ``[a-z0-9-]`` and the name's ``[a-z0-9_]``. A backticked prose
mention (``\\`Formal:\\```) is not a clause.
"""

from __future__ import annotations

import re
from typing import NamedTuple

#: The refusal code of the formal rows, as data.
FORMAL_CHECK_FAILED = "FORMAL_CHECK_FAILED"

#: A well-formed theorem reference: `<namespace>/<name>`, the model's character classes.
_REF_RE = re.compile(r"[a-z0-9-]+/[a-z0-9_]+")

#: A clause in a row body: `Formal:` outside backticks, its payload up to the
#: next clause boundary (a period before the next keyword, a cell pipe, or the
#: row end). The payload is taken verbatim so a malformed one can be refused.
_CLAUSE_RE = re.compile(r"(?<!`)Formal:(?!`)\s*(?P<payload>.*?)(?:\.\s+(?=\w)|\||$)")


class FormalRef(NamedTuple):
    """One theorem reference: the family namespace and the theorem name."""

    ns: str
    name: str

    def __str__(self) -> str:
        return f"{self.ns}/{self.name}"


def clauses(body: str) -> tuple[str, ...]:
    """Every ``Formal:`` clause payload a row body carries, in document order."""
    return tuple(match.group("payload") for match in _CLAUSE_RE.finditer(body))


def parse_clause(text: str) -> FormalRef | None:
    """The typed parse of a clause payload: the one reference, or ``None`` when malformed."""
    trimmed = text.strip()
    if _REF_RE.fullmatch(trimmed) is None:
        return None
    ns, name = trimmed.split("/")
    return FormalRef(ns, name)


def theorem_of(payload: str) -> str | None:
    """The theorem reference a clause payload names, as ``<ns>/<name>``; ``None`` when malformed."""
    ref = parse_clause(payload)
    return str(ref) if ref is not None else None


def validate(row_id: str, payloads: tuple[str, ...]) -> str | None:
    """The formal-field refusal for one row's clause payloads, or ``None`` when clean.

    A row names exactly one theorem: a row without the field is clean, a row
    whose field is malformed or names several theorems is refused by name
    instead of being ignored.
    """
    if not payloads:
        return None
    if len(payloads) > 1:
        return f"{row_id}: the formal field names {len(payloads)} theorems; a row names exactly one"
    if parse_clause(payloads[0]) is None:
        return f"{row_id}: malformed formal field {payloads[0].strip()!r}"
    return None
