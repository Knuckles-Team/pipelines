"""spec-standard refuses a requirement row whose cells do not match its table header."""

from __future__ import annotations

import pytest

from pipelines_hooks.specs.table_cells import check_table_cells
from scripts.architecture_explorer.details import acceptance_cells
from tests.test_spec_standard import ROW_CLAUSES, _run, _spec, root  # noqa: F401 - root is a fixture

#: A table with a second column between the requirement and its acceptance, and a row one cell short.
FOUR_COLUMNS = """# FOO — Requirements

| ID | Requirement | Blocked by | Acceptance |
|---|---|---|---|
| `FOO-R001` | Full row. | | `tests/t.py::test_a` |
| `FOO-R002` | Short row. | `tests/t.py::test_b` |
"""

HEADER = "| ID | Requirement | Acceptance |\n|---|---|---|\n"


def test_a_short_row_under_a_four_column_header_is_refused_with_line_and_row() -> None:
    # spec: PIPE-READINESS-R007
    assert check_table_cells(FOUR_COLUMNS, set()) == [
        "requirements.md:6: row FOO-R002 has 3 cells, its table header has 4",
        "requirements.md:6: row FOO-R002 has an empty acceptance cell",
    ]


def test_the_export_reads_acceptance_by_header_name_not_position() -> None:
    # spec: PIPE-READINESS-R007
    assert acceptance_cells(FOUR_COLUMNS) == {"FOO-R001": "`tests/t.py::test_a`"}


@pytest.mark.parametrize("requirement", ["Return `str | None`.", "Sort by |v| first."])
def test_an_unescaped_pipe_is_refused_and_an_escaped_one_passes(requirement: str) -> None:
    # spec: PIPE-READINESS-R007
    broken = f"{HEADER}| `FOO-R001` | {requirement} | `tests/t.py::test_a` |\n"
    assert any("cells, its table header has 3" in f for f in check_table_cells(broken, set()))
    assert check_table_cells(broken.replace(requirement, requirement.replace("|", "\\|")), set()) == []


@pytest.mark.parametrize("name", ["Acceptance", "Verification", "Acceptance evidence", "Proof"])
def test_each_acceptance_heading_is_read(name: str) -> None:
    # spec: PIPE-READINESS-R007
    text = f"| ID | Requirement | {name} |\n|---|---|---|\n| `FOO-R001` | Text. | |\n"
    assert check_table_cells(text, set()) == ["requirements.md:3: row FOO-R001 has an empty acceptance cell"]


def test_a_table_without_an_acceptance_column_is_refused() -> None:
    # spec: PIPE-READINESS-R007
    text = "| ID | Requirement |\n|---|---|\n| `FOO-R001` | Text. |\n"
    assert check_table_cells(text, set()) == ["requirements.md:3: row FOO-R001 is in a table with no acceptance column"]


def test_a_blank_line_keeps_the_header_and_a_retired_row_needs_no_acceptance() -> None:
    # spec: PIPE-READINESS-R007
    text = f"{HEADER}\n| `FOO-R001` | RETIRED: withdrawn. | |\n"
    assert check_table_cells(text, {"FOO-R001"}) == []
    assert check_table_cells(text, set()) == ["requirements.md:4: row FOO-R001 has an empty acceptance cell"]


def test_the_gate_fails_on_a_broken_row(root, capsys) -> None:  # noqa: F811
    # spec: PIPE-READINESS-R007
    directory = _spec(root)
    row = f"| `FOO-R001` | req `a | b` {ROW_CLAUSES} Depends: none. | `tests/t.py::test_a` |\n"
    (directory / "requirements.md").write_text(HEADER + row)
    code, out = _run(root, capsys)
    assert code == 1
    assert "specs/foo: requirements.md:3: row FOO-R001 has 4 cells, its table header has 3" in out
