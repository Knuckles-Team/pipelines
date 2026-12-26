"""The cells of every requirement row, read the way a markdown renderer reads them (PIPE-READINESS-R007).

A renderer splits a table line at each unescaped pipe, also inside a code span. A row whose
cell count differs from its header therefore shows cut or shifted text. The acceptance column
is found by its header name, never by its position.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from pipelines_hooks.specs.ids import ROW_RE

#: The header names that declare the acceptance column, in lower case.
ACCEPTANCE_HEADERS = (
    "acceptance",
    "acceptance evidence",
    "verification",
    "proof",
    "evidence",
    "planned evidence",
)

_PIPE_RE = re.compile(r"(?<!\\)\|")
_DELIMITER_RE = re.compile(r"^\|(?:\s*:?-+:?\s*\|)+\s*$")


class TableRow(NamedTuple):
    """One requirement row with the header of its table; ``line`` is 1-based."""

    line: int
    id: str
    header: tuple[str, ...]
    cells: tuple[str, ...]

    def acceptance(self) -> str | None:
        """The acceptance cell, ``""`` when the row has none, ``None`` when no header names the column."""
        column = acceptance_column(self.header)
        if column is None:
            return None
        return self.cells[column] if column < len(self.cells) else ""


def line_cells(line: str) -> tuple[str, ...]:
    """The cells of one table line, split at each unescaped pipe."""
    parts = _PIPE_RE.split(line.strip())
    if parts and not parts[0]:
        parts = parts[1:]
    if parts and not parts[-1]:
        parts = parts[:-1]
    return tuple(part.strip() for part in parts)


def acceptance_column(header: tuple[str, ...]) -> int | None:
    names = [cell.strip("*` ").casefold() for cell in header]
    return next((names.index(name) for name in ACCEPTANCE_HEADERS if name in names), None)


def table_rows(text: str) -> list[TableRow]:
    """Every requirement row under a table header.

    A header is the line above a delimiter line. A blank line between rows does not drop the
    header, so rows below one are still checked against it.
    """
    lines = text.splitlines()
    header: tuple[str, ...] = ()
    out: list[TableRow] = []
    for number, line in enumerate(lines, 1):
        if number < len(lines) and line.startswith("|") and _DELIMITER_RE.match(lines[number]):
            header = line_cells(line)
            continue
        match = ROW_RE.match(line)
        if match and header:
            out.append(TableRow(number, match.group(1), header, line_cells(line)))
    return out


def check_table_cells(text: str, retired: set[str]) -> list[str]:
    """One finding per row whose cells do not match its header or whose acceptance cell is empty."""
    out = []
    for row in table_rows(text):
        where = f"requirements.md:{row.line}: row {row.id}"
        if len(row.cells) != len(row.header):
            out.append(f"{where} has {len(row.cells)} cells, its table header has {len(row.header)}")
        if row.id in retired:
            continue
        acceptance = row.acceptance()
        if acceptance is None:
            out.append(f"{where} is in a table with no acceptance column")
        elif not acceptance:
            out.append(f"{where} has an empty acceptance cell")
    return out
