# spec: PIPE-CONNSPEC-R191.1
"""The typed formal field: every formal row names exactly one theorem.

PIPE-CONNSPEC-R191.1. The model ``formal/models/spec-status-field.lean``
proves ``st/formal_field_is_typed``: the optional ``Formal:`` clause is a
total part of the row contract — every row that holds it parses as typed data,
a well-formed clause names exactly one theorem, and a malformed clause is
refused (``FORMAL_CHECK_FAILED``) instead of being ignored. The bound Python
reading is ``pipelines_hooks/specs/formal_field.py``; the model's sample
battery and this module's planted refusals check both readings.
"""

from __future__ import annotations

import pytest

from pipelines_hooks.formal.proofs import PROOFS, unit_for_theorem
from pipelines_hooks.specs.formal_field import FORMAL_CHECK_FAILED, clauses, parse_clause, theorem_of, validate
from pipelines_hooks.specs.requirements_doc import parse_rows
from pipelines_hooks.specs.status import _formal_field_findings
from tests.formal.support import REPO_ROOT, battery_lines, require_toolchain, run_model_file

#: The model file the field theorem lives in (the declared proof unit of R191.1).
MODEL_REL = "models/spec-status-field.lean"


def _corpus_rows():
    return parse_rows((REPO_ROOT / "specs" / "connector-spec-delivery" / "requirements.md").read_text("utf-8"))


@pytest.mark.spec("PIPE-CONNSPEC-R191.1")
def test_every_formal_row_names_one_theorem() -> None:
    """Every formal row of the real corpus names exactly one declared theorem.

    The four formal rows of the spec-status family each carry exactly one
    well-formed ``Formal:`` clause, the clause names a theorem the proof
    registry declares, and the declaring model file carries the theorem
    declaration and the ``theoremName`` the gate binds the row by.
    """
    formal_rows = [row for row in _corpus_rows() if row.formal]
    assert len(formal_rows) == 4, "the spec-status family carries four formal rows"
    for row in formal_rows:
        assert len(row.formal) == 1, f"{row.id}: a formal row names exactly one theorem"
        assert validate(row.id, row.formal) is None, f"{row.id}: its formal field is well-formed"
        theorem = theorem_of(row.formal[0])
        assert theorem is not None, f"{row.id}: its clause names a theorem"
        unit = unit_for_theorem(theorem)
        assert unit is not None, f"{row.id}: {theorem} is not a declared proof"
        model_text = (REPO_ROOT / unit.model).read_text("utf-8")
        short_name = theorem.rsplit("/", 1)[-1]
        assert f"theorem {short_name} " in model_text or f"theorem {short_name}\n" in model_text, (
            f"{unit.model}: does not declare {theorem}"
        )
        assert f'def theoremName : String := "{theorem}"' in model_text
        for bound in unit.bound_code:
            assert bound in model_text, f"{unit.model}: does not reference its bound code {bound}"


@pytest.mark.spec("PIPE-CONNSPEC-R191.1")
def test_a_planted_malformed_clause_is_refused_not_ignored(tmp_path) -> None:
    """A malformed clause is refused by name; the spec gate reports FORMAL_CHECK_FAILED."""
    # The typed parse: exactly one `<namespace>/<name>`, or nothing.
    assert parse_clause("st/formal_field_is_typed").name == "formal_field_is_typed"
    assert parse_clause(" st/formal_field_is_typed ") is not None  # surrounding whitespace is ignored
    for malformed in ("st/a/b", "st/", "/formal_field_is_typed", "st/Formal Field", "st/formal field", ""):
        assert parse_clause(malformed) is None, f"{malformed!r} is malformed"
    # The refusal is by name, never silent: the row is refused, not ignored.
    assert validate("X-R001", ("st/a/b",)) is not None
    assert "X-R001" in validate("X-R001", ("st/a/b",))
    assert validate("X-R002", ("st/formal_field_is_typed", "st/spec_graph_laws")) is not None
    assert validate("X-R003", ()) is None  # a row without the field is clean
    assert FORMAL_CHECK_FAILED == "FORMAL_CHECK_FAILED"
    # A backticked prose mention is not a clause.
    assert clauses("the ``Formal:`` clause of the row") == ()
    # The spec-status gate refuses a planted malformed row in a real tree.
    planted = tmp_path / "specs" / "planted"
    planted.mkdir(parents=True)
    (planted / "requirements.md").write_text(
        "| `X-R001` | **A row.** Formal: st/a/b. Outcome: the gate refuses it.\n",
        encoding="utf-8",
    )
    findings = _formal_field_findings(tmp_path)
    assert findings, "the planted malformed formal field is refused"
    assert "X-R001" in findings[0]


@pytest.mark.spec("PIPE-CONNSPEC-R191.1")
def test_the_model_battery_types_every_clause_it_checks() -> None:
    """The model's sample battery: the four family references parse, the malformed ones refuse."""
    require_toolchain()
    lines = battery_lines(run_model_file(MODEL_REL))
    assert len(lines) == 10
    by_clause = {row[0]: row[1] for row in lines}
    for reference in (
        "st/formal_field_is_typed",
        "st/verified_requires_current_proof",
        "st/spec_graph_laws",
        "st/status_computation_is_a_lattice",
    ):
        assert by_clause[reference] == "OK", f"{reference}: the model admits a well-formed clause"
    # Every planted malformed clause parses as malformed in the model too.
    assert all(verdict == "OK" for _, verdict in lines), "a planted parse disagreement"
    # The declared proof units and the model's own data agree.
    field_unit = next(unit for unit in PROOFS if unit.theorem == "st/formal_field_is_typed")
    assert field_unit.model == "formal/models/spec-status-field.lean"
