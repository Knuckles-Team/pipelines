# spec: PIPE-CONNSPEC-R191.2
"""Proof-bound VERIFIED: a formal row reaches VERIFIED only with a current check.

PIPE-CONNSPEC-R191.2. The model ``formal/models/spec-status-proof.lean``
proves ``st/verified_requires_current_proof``: the status computation returns
VERIFIED for a formal row only when the bound theorem's check is recorded
against the row's current content hash. A stale proof downgrades the row, a
missing check never reports VERIFIED, and the bound test stays required as for
every row. The bound Python reading is
``pipelines_hooks/specs/records.py::_delivery_state`` plus the proof registry.
"""

from __future__ import annotations

import pytest

from pipelines_hooks.formal.proofs import PROOFS, ProofUnit
from pipelines_hooks.formal.registry import content_hash, is_current, proof_current
from pipelines_hooks.formal.toolchain import PinError
from pipelines_hooks.specs.generator import computed
from pipelines_hooks.specs.records import build_record
from pipelines_hooks.specs.requirements_doc import Row
from tests.formal.support import REPO_ROOT, battery_lines, require_toolchain, run_model_file

#: The model file the proof theorem lives in (the declared proof unit of R191.2).
MODEL_REL = "models/spec-status-proof.lean"

_LANDED = ["0123456789ab"]
_TESTS = ["tests/test_x.py::test_x"]


def _row(row_id: str, *, formal: tuple[str, ...] = (), retired_reason: str | None = None) -> Row:
    return Row(id=row_id, title="A row", retired_reason=retired_reason, formal=formal)


_FORMAL_ROW = _row("X-R001", formal=("st/verified_requires_current_proof",))


@pytest.mark.spec("PIPE-CONNSPEC-R191.2")
def test_stale_proof_downgrades_the_row() -> None:
    """The planted VERIFIED without a current check is refused: the row downgrades.

    The leaf-state rule of ``records.py`` plus the formal-row rule: an ordinary
    row keeps the ordinary rule, a formal row reaches VERIFIED only with a
    current proof check, a stale or missing check downgrades it to LANDED, and
    the bound test stays required as for every row.
    """
    plain = _row("X-R002")
    # The ordinary rule is untouched by the formal field.
    assert build_record(plain, _LANDED, _TESTS)["delivery_state"] == "VERIFIED"
    # A formal row with a current check is VERIFIED.
    assert build_record(_FORMAL_ROW, _LANDED, _TESTS, True)["delivery_state"] == "VERIFIED"
    # The planted VERIFIED without a current check: a stale check downgrades,
    # and so does a missing one (the default is no current check).
    assert build_record(_FORMAL_ROW, _LANDED, _TESTS, False)["delivery_state"] == "LANDED"
    assert build_record(_FORMAL_ROW, _LANDED, _TESTS)["delivery_state"] == "LANDED"
    # The bound test stays required as for every row.
    assert build_record(_FORMAL_ROW, _LANDED, [], True)["delivery_state"] == "LANDED"
    # An unlanded formal row stays SPECIFIED even with a current check.
    assert build_record(_FORMAL_ROW, [], _TESTS, True)["delivery_state"] == "SPECIFIED"
    # Retirement outranks every check.
    retired = _row("X-R003", formal=("st/verified_requires_current_proof",), retired_reason="superseded")
    assert build_record(retired, _LANDED, _TESTS, True)["delivery_state"] == "RETIRED"


@pytest.mark.spec("PIPE-CONNSPEC-R191.2")
def test_a_stale_registry_never_verifies_a_formal_row(tmp_path) -> None:
    """One staleness function: a record is current only at the current content hash."""
    record = {"verdict": "clean", "content_hash": "h1", "toolchain_digest": "d1"}
    assert is_current(record, "h1", "d1") is True
    assert is_current(record, "h2", "d1") is False  # a behaviour change stales the verdict
    assert is_current(record, "h1", "d2") is False  # a drifted toolchain stales the verdict
    assert is_current({"verdict": "failed", "content_hash": "h1", "toolchain_digest": "d1"}, "h1", "d1") is False
    # A missing record is never current: the gate's touch set is the complement.
    assert proof_current(tmp_path, {"proofs": {}}, PROOFS[0], "d1") is False
    # The content hash is the model plus its bound code: either moving stales it,
    # and an absent bound file never matches a recorded verdict.
    unit = ProofUnit(model="formal/models/m.lean", theorem="st/t", bound_code=("pkg/a.py",))
    (tmp_path / "formal" / "models").mkdir(parents=True)
    (tmp_path / "formal" / "models" / "m.lean").write_text("-- model\n", encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("a = 1\n", encoding="utf-8")
    first = content_hash(tmp_path, unit)
    assert content_hash(tmp_path, unit) == first
    (tmp_path / "pkg" / "a.py").write_text("a = 2\n", encoding="utf-8")
    assert content_hash(tmp_path, unit) != first
    (tmp_path / "pkg" / "a.py").unlink()
    assert content_hash(tmp_path, unit) != first
    # A drifted pin or a malformed registry downgrades every formal row to no
    # current check; the status computation never raises on it.
    from pipelines_hooks.specs.generator import _proof_evidence

    (tmp_path / "formal" / "toolchain.toml").write_text(
        "[toolchain]\nrelease = 'x'\ndigest = 'nope'\n", encoding="utf-8"
    )
    assert _proof_evidence(tmp_path) == {}
    (tmp_path / "formal" / "toolchain.toml").unlink()
    (tmp_path / "formal" / "proof-registry.json").write_text("{ not json", encoding="utf-8")
    assert _proof_evidence(tmp_path) == {}


@pytest.mark.spec("PIPE-CONNSPEC-R191.2")
def test_no_formal_row_of_the_real_export_is_verified_without_a_current_check() -> None:
    """The invariant over the real export, whatever the registry's state."""
    from pipelines_hooks.formal.registry import load_registry
    from pipelines_hooks.formal.toolchain import load_pin
    from pipelines_hooks.specs.formal_field import theorem_of
    from pipelines_hooks.specs.requirements_doc import parse_rows

    try:
        registry = load_registry(REPO_ROOT)
        pin = load_pin(REPO_ROOT)
    except (PinError, ValueError, OSError):
        proof_by: dict[str, bool] = {}
    else:
        proof_by = {unit.theorem: proof_current(REPO_ROOT, registry, unit, pin.digest) for unit in PROOFS}

    documents = computed(REPO_ROOT, "HEAD")
    formal_seen = 0
    for path, document in documents.items():
        rows = {row.id: row for row in parse_rows((path.parent / "requirements.md").read_text(encoding="utf-8"))}
        for record in document["requirements"]:
            row = rows.get(str(record["id"]))
            if row is None or not row.formal:
                continue
            formal_seen += 1
            theorem = theorem_of(row.formal[0]) or ""
            current = proof_by.get(theorem, False)
            state = str(record["delivery_state"])
            assert state != "VERIFIED" or current, f"{row.id}: VERIFIED without a current proof check"
    assert formal_seen == 4, "the four formal rows of the family are present"


@pytest.mark.spec("PIPE-CONNSPEC-R191.2")
def test_the_model_battery_computes_every_evidence_case() -> None:
    """The model's evidence battery: every case computes the row's rule, planted downgrades included."""
    require_toolchain()
    lines = battery_lines(run_model_file(MODEL_REL))
    assert len(lines) == 9
    by_case = {row[0]: (row[1], row[2]) for row in lines}
    assert by_case["ordinary-verified"] == ("VERIFIED", "OK")
    assert by_case["formal-verified-current"] == ("VERIFIED", "OK")
    # The planted downgrades the row names: stale, missing, failed verdict.
    assert by_case["formal-stale-downgrades"] == ("LANDED", "OK")
    assert by_case["formal-missing-check"] == ("LANDED", "OK")
    assert by_case["formal-failed-verdict"] == ("LANDED", "OK")
    assert by_case["formal-no-test"] == ("LANDED", "OK")
    assert all(verdict == "OK" for _, verdict in by_case.values()), "a planted computation disagreement"
