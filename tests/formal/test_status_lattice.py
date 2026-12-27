# spec: PIPE-CONNSPEC-R192.1
"""The computed spec status is the meet of the state lattice.

PIPE-CONNSPEC-R192.1. The model ``formal/models/spec-status-lattice.lean``
proves ``st/status_computation_is_a_lattice``: the four states form a bounded
lattice on the chain SPECIFIED < LANDED < VERIFIED, with RETIRED excluded
from every comparison, and the computed status of a spec — the lowest state of
its rows, the meet through rollups — is the lattice meet: monotone, confluent,
and never raising a state above its rows. The bound Python reading is
``pipelines_hooks/specs/ids.py`` + ``rollup.py`` + ``generator.py``; the
differential oracle below runs the model over the real export and compares
every state with the Python computation.
"""

from __future__ import annotations

import pytest

from pipelines_hooks.formal.proofs import PROOFS
from pipelines_hooks.formal.registry import load_registry, proof_current
from pipelines_hooks.formal.toolchain import PinError, load_pin
from pipelines_hooks.specs.formal_field import theorem_of
from pipelines_hooks.specs.generator import generate
from pipelines_hooks.specs.graph_laws import rollup_findings
from pipelines_hooks.specs.ids import ORDER
from pipelines_hooks.specs.requirements_doc import parse_rows
from pipelines_hooks.specs.rollup import apply_rollup, overall_state
from tests.formal.support import REPO_ROOT, battery_lines, require_toolchain, run_model_file, run_model_source

#: The model file the lattice theorem lives in (the declared proof unit of R192.1).
MODEL_REL = "models/spec-status-lattice.lean"


def _records(*pairs: tuple[str, str]) -> dict[str, dict[str, object]]:
    return {rid: {"id": rid, "delivery_state": state} for rid, state in pairs}


def _rollup(ids: list[str], states: dict[str, str]) -> dict[str, str]:
    """Run the real ``apply_rollup`` over one tree and return the computed states."""
    records = _records(*states.items())
    apply_rollup(ids, states, records)
    return states


@pytest.mark.spec("PIPE-CONNSPEC-R192.1")
def test_computed_status_is_the_meet() -> None:
    """The Python computation is the meet; a planted non-monotone aggregation is a finding."""
    # The live order is the chain SPECIFIED < LANDED < VERIFIED; RETIRED enters
    # no comparison — it is excluded from the ORDER the computation reads.
    assert ORDER == {"SPECIFIED": 0, "LANDED": 1, "VERIFIED": 2}
    assert "RETIRED" not in ORDER
    # The spec-level state: the minimum of the live states, RETIRED exactly
    # when every row is retired (and of no rows at all).
    assert overall_state({"A": "RETIRED", "B": "RETIRED"}) == "RETIRED"
    assert overall_state({}) == "RETIRED"
    assert overall_state({"A": "SPECIFIED", "B": "VERIFIED"}) == "SPECIFIED"
    assert overall_state({"A": "RETIRED", "B": "LANDED"}) == "LANDED"
    # The rollup is the meet of the LIVE children — not the minimum of the
    # parent and its children: a parent is replaced by the meet of its rows.
    states = _rollup(["R", "R.1", "R.2"], {"R": "SPECIFIED", "R.1": "LANDED", "R.2": "VERIFIED"})
    assert states["R"] == "LANDED"
    # A retired parent is skipped and keeps RETIRED; a child family of only
    # retired children leaves the parent its own state.
    states = _rollup(["R", "R.1"], {"R": "RETIRED", "R.1": "VERIFIED"})
    assert states["R"] == "RETIRED"
    states = _rollup(["R", "R.1", "R.2"], {"R": "SPECIFIED", "R.1": "RETIRED", "R.2": "RETIRED"})
    assert states["R"] == "SPECIFIED"
    # The rolled state is never RETIRED and never above a live child: improving
    # one child never lowers the meet, and the meet is the lowest live state.
    states = _rollup(["R", "R.1", "R.2"], {"R": "VERIFIED", "R.1": "SPECIFIED", "R.2": "VERIFIED"})
    assert states["R"] == "SPECIFIED"
    # A planted non-monotone aggregation is refused by the gate's law check:
    # a rollup above a live child is a finding, the computed document is not.
    planted = {
        "requirement_ids": ["R", "R.1"],
        "requirements": [
            {"id": "R", "delivery_state": "VERIFIED"},
            {"id": "R.1", "delivery_state": "SPECIFIED"},
        ],
        "delivery_state": "VERIFIED",
    }
    assert rollup_findings(planted), "the planted non-monotone aggregation is a finding"
    computed_states = _rollup(["R", "R.1"], {"R": "VERIFIED", "R.1": "SPECIFIED"})
    clean = {
        "requirement_ids": ["R", "R.1"],
        "requirements": [
            {"id": "R", "delivery_state": computed_states["R"]},
            {"id": "R.1", "delivery_state": computed_states["R.1"]},
        ],
        "delivery_state": overall_state(computed_states),
    }
    assert rollup_findings(clean) == []

    # The model proves the laws and computes its sample as the Python reading
    # computes it: every row agrees between the two computations (AGREE), and
    # the spec level agrees too.
    require_toolchain()
    lines = battery_lines(run_model_file(MODEL_REL))
    assert lines == [
        ["F", "VERIFIED", "AGREE"],
        ["F.a", "VERIFIED", "AGREE"],
        ["F.b", "RETIRED", "AGREE"],
        ["overall", "VERIFIED", "AGREE"],
    ]


def _proof_currency() -> dict[str, bool]:
    """Theorem -> whether its check is recorded against the current content."""
    try:
        registry = load_registry(REPO_ROOT)
        pin = load_pin(REPO_ROOT)
    except (PinError, ValueError, OSError):
        return {}
    return {unit.theorem: proof_current(REPO_ROOT, registry, unit, pin.digest) for unit in PROOFS}


def _oracle_source(families: list[tuple[str, list[tuple[str, bool, bool, bool]]]]) -> str:
    """One Lean source computing the model's states over every exported family."""

    def lean_row(rid: str, retired: bool, landed: bool, tested: bool) -> str:
        fields = [("retired", retired), ("landed", landed), ("tested", tested)]
        rendered = ", ".join(f"{key} := {'true' if value else 'false'}" for key, value in fields)
        return '{ id := "%s", %s }' % (rid, rendered)

    entries = []
    for name, rows in families:
        rendered = ", ".join(lean_row(*row) for row in rows)
        entries.append(f'  ("{name}", [{rendered}])')
    return (
        "import SpecFormal.Eval\n"
        "\n"
        "open SpecLattice\n"
        "\n"
        "def realExport : List (String × List Row) :=\n"
        "  [\n" + ",\n".join(entries) + "\n  ]\n"
        "\n"
        "#eval do\n"
        "  for (name, rows) in realExport do\n"
        "    let res := computeSpecFast rows\n"
        "    for id in res.rowIds do\n"
        '      IO.println (name ++ "\\t" ++ id ++ "\\t" ++ Status.text (res.stateOf id))\n'
        '    IO.println (name ++ "\\toverall\\t" ++ Status.text res.overall)\n'
    )


@pytest.mark.spec("PIPE-CONNSPEC-R192.1")
def test_the_model_computes_the_real_export() -> None:
    """The differential oracle: the model's computation equals the Python computation over every spec.

    The ground truth is the real status computation (:func:`generate` reads git
    history, the test tree, the frozen legacy landings and the proof registry);
    the model input is the same per-row evidence, with the R191.2 formal-row
    rule folded in — a formal row whose proof check is not current computes
    as if untested, exactly what ``records.py`` computes for it — and the
    caller-chain rule of PIPE-CONNSPEC-R001.7: a row whose chain is broken
    has no landing that counts. Every row
    state and every spec-level state must agree; a mismatch is a model defect
    or a computation defect, never an expectation to relax.
    """
    require_toolchain()
    findings: dict = {}
    documents = generate(REPO_ROOT, "HEAD", findings=findings)
    assert documents, "the export carries spec documents"
    proof_by = _proof_currency()

    families: list[tuple[str, list[tuple[str, bool, bool, bool]]]] = []
    expected: dict[str, tuple[dict[str, str], str]] = {}
    for path in sorted(documents):
        document = documents[path]
        rows_by_id = {row.id: row for row in parse_rows((path.parent / "requirements.md").read_text("utf-8"))}
        evidence: list[tuple[str, bool, bool, bool]] = []
        states: dict[str, str] = {}
        for record in document["requirements"]:
            rid = str(record["id"])
            state = str(record["delivery_state"])
            states[rid] = state
            row = rows_by_id.get(rid)
            tested = bool(record["verified_by"])
            if row is not None and row.formal:
                theorem = theorem_of(row.formal[0]) or ""
                tested = tested and proof_by.get(theorem, False)
            landed = bool(record["landed_in"]) and (rid not in findings or findings[rid].state != "broken")
            evidence.append((rid, state == "RETIRED", landed, tested))
        name = path.parent.name
        families.append((name, evidence))
        expected[name] = (states, str(document["delivery_state"]))

    output = run_model_source(_oracle_source(families), timeout=900)
    computed_states: dict[tuple[str, str], str] = {}
    computed_overall: dict[str, str] = {}
    for row in battery_lines(output):
        if len(row) == 3 and row[1] != "overall":
            computed_states[(row[0], row[1])] = row[2]
        elif len(row) == 3:
            computed_overall[row[0]] = row[2]

    mismatches: list[str] = []
    for name, (states, doc_overall) in expected.items():
        for rid, state in states.items():
            got = computed_states.get((name, rid))
            if got != state:
                mismatches.append(f"{name}/{rid}: the model computes {got}, the export computes {state}")
        if computed_overall.get(name) != doc_overall:
            mismatches.append(
                f"{name} overall: the model computes {computed_overall.get(name)}, the export computes {doc_overall}"
            )
    total_rows = sum(len(states) for states, _ in expected.values())
    assert len(computed_states) == total_rows, "the model computed every exported row"
    assert mismatches == [], "\n".join(mismatches[:20])
