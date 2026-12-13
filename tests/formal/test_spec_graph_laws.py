# spec: PIPE-CONNSPEC-R191.3
"""The spec-graph laws: every spec tree satisfies the declared laws.

PIPE-CONNSPEC-R191.3. The model ``formal/models/spec-graph-laws.lean`` proves
``st/spec_graph_laws``: the dependency graph is acyclic, every rollup is
covered by its children, the state order SPECIFIED < LANDED < VERIFIED is
monotone through rollups, and no two rows with the same Outcome subject carry
contradictory Outcome or Refuses. The bound Python reading is
``pipelines_hooks/specs/graph_laws.py``, the ``spec-graph-laws`` gate: it
decides the decidable skeleton of the laws over the real spec trees and
refuses a planted cyclic or contradictory tree with ``FORMAL_CHECK_FAILED``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.specs import graph_laws
from pipelines_hooks.specs.graph_laws import (
    dependency_findings,
    outcome_findings,
    rollup_findings,
)
from pipelines_hooks.specs.requirements_doc import Row, parse_rows
from tests.formal.support import REPO_ROOT, battery_lines, require_toolchain, run_model_file

#: The model file the graph-laws theorem lives in (the declared proof unit of R191.3).
MODEL_REL = "models/spec-graph-laws.lean"

#: The gate's refusal code, as the row names it.
REFUSAL = "FORMAL_CHECK_FAILED"


def _row(row_id: str, depends: tuple[str, ...] = ()) -> Row:
    return Row(id=row_id, title="A row", retired_reason=None, depends_on=depends)


def _sample_rows() -> list[Row]:
    """The model's sample tree, read in Python: F.a depends on F; F.b is retired."""
    return [_row("F"), _row("F.a", depends=("F",)), _row("F.b")]


def _document(states: dict[str, str], overall: str) -> dict:
    return {
        "requirement_ids": list(states),
        "requirements": [{"id": rid, "delivery_state": state} for rid, state in states.items()],
        "delivery_state": overall,
    }


@pytest.mark.spec("PIPE-CONNSPEC-R191.3")
def test_laws_hold_over_a_sample_tree() -> None:
    """The laws hold over the sample tree in Python, and the model proves them over its sample tree."""
    rows = _sample_rows()
    # Law A: the Depends graph of the sample tree is acyclic.
    assert dependency_findings(rows) == []
    # Law A, planted: a cycle is found and named; a self-loop is a cycle.
    cyclic = [_row("X-R001", depends=("X-R002",)), _row("X-R002", depends=("X-R001",))]
    findings = dependency_findings(cyclic)
    assert findings and "cycle" in findings[0] and "X-R001" in findings[0]
    assert dependency_findings([_row("X-R001", depends=("X-R001",))])
    # Laws B and C over the sample tree's computed states: the parent carries
    # the minimum of its live children, never RETIRED, and the spec level is
    # RETIRED exactly when every row is.
    clean = _document({"F": "VERIFIED", "F.a": "VERIFIED", "F.b": "RETIRED"}, "VERIFIED")
    assert rollup_findings(clean) == []
    # Law C, planted: a rollup above a live child, and a rolled parent RETIRED.
    raised = _document({"F": "VERIFIED", "F.a": "SPECIFIED", "F.b": "RETIRED"}, "VERIFIED")
    assert rollup_findings(raised), "a non-monotone aggregation is a finding"
    retired_rollup = _document({"F": "RETIRED", "F.a": "VERIFIED", "F.b": "RETIRED"}, "VERIFIED")
    assert rollup_findings(retired_rollup), "a rollup over live children is never RETIRED"
    # Law C, planted: the spec level claims RETIRED while a row is live.
    assert rollup_findings(_document({"F": "VERIFIED", "F.a": "VERIFIED"}, "RETIRED"))
    # Law D: rows sharing an Outcome subject carry the same Refuses codes.
    consistent = (
        "| `X-R001` | **A.** Outcome: the gate checks the graph. Refuses: FORMAL_CHECK_FAILED. "
        "Caller chain: none. |\n"
        "| `X-R002` | **B.** Outcome: the gate checks the graph. Refuses: FORMAL_CHECK_FAILED. "
        "Caller chain: none. |\n"
    )
    assert outcome_findings(consistent) == []
    contradictory = (
        "| `X-R001` | **A.** Outcome: the gate checks the graph. Refuses: FORMAL_CHECK_FAILED. "
        "Caller chain: none. |\n"
        "| `X-R002` | **B.** Outcome: the gate checks the graph. Refuses: PLANTED_OTHER. "
        "Caller chain: none. |\n"
    )
    assert outcome_findings(contradictory), "contradictory outcomes are a finding"
    # A row without an Outcome clause enters no comparison.
    assert outcome_findings("| `X-R001` | **A.** No outcome here. |\n") == []

    # The model proves the laws over its own sample tree: the states compute
    # as the Python reading computes them, and the theorem's acceptance
    # conditions (acyclic Depends edges, consistent outcomes) hold for it.
    require_toolchain()
    lines = battery_lines(run_model_file(MODEL_REL))
    assert lines == [
        ["F", "VERIFIED"],
        ["F.a", "VERIFIED"],
        ["F.b", "RETIRED"],
        ["overall", "VERIFIED"],
        ["hier-edges", "2"],
        ["dep-edges", "1"],
    ]


def _planted_repo(tmp_path: Path, body: str) -> Path:
    """A minimal git repository carrying one planted spec tree."""
    spec = tmp_path / "specs" / "planted"
    spec.mkdir(parents=True)
    (spec / "requirements.md").write_text(
        "# Requirements\n\n| ID | Requirement | Proof |\n|---|---|---|\n" + body,
        encoding="utf-8",
    )
    git = ["git", "-c", "user.name=lane", "-c", "user.email=lane@local"]
    for args in (["init", "-q"], ["add", "specs"], ["commit", "-qm", "planted"]):
        subprocess.run(git + args, cwd=tmp_path, check=True, capture_output=True)
    return tmp_path


@pytest.mark.spec("PIPE-CONNSPEC-R191.3")
def test_the_gate_refuses_a_planted_cyclic_tree(tmp_path, capsys) -> None:
    """The end-to-end refusal: a planted cycle fails the gate with FORMAL_CHECK_FAILED."""
    root = _planted_repo(
        tmp_path,
        "| `X-R001` | **First.** Depends: X-R002. | `tests/test_p.py::test_a` |\n"
        "| `X-R002` | **Second.** Depends: X-R001. | `tests/test_p.py::test_b` |\n",
    )
    assert graph_laws.main(["--root", str(root)]) == 1
    output = capsys.readouterr().out
    assert REFUSAL in output
    assert "cycle" in output


@pytest.mark.spec("PIPE-CONNSPEC-R191.3")
def test_the_gate_refuses_a_contradictory_tree(tmp_path, capsys) -> None:
    """The end-to-end refusal: contradictory outcomes over one subject fail the gate."""
    root = _planted_repo(
        tmp_path,
        "| `X-R001` | **First.** Outcome: the gate checks the graph. Refuses: FORMAL_CHECK_FAILED. "
        "Caller chain: none. | `tests/test_p.py::test_a` |\n"
        "| `X-R002` | **Second.** Outcome: the gate checks the graph. Refuses: PLANTED_OTHER. "
        "Caller chain: none. | `tests/test_p.py::test_b` |\n",
    )
    assert graph_laws.main(["--root", str(root)]) == 1
    output = capsys.readouterr().out
    assert REFUSAL in output
    assert "Refuses" in output


@pytest.mark.spec("PIPE-CONNSPEC-R191.3")
def test_the_gate_passes_a_clean_tree(tmp_path, capsys) -> None:
    """The positive case: a clean tree satisfies every law and the gate passes."""
    root = _planted_repo(tmp_path, "| `X-R001` | **A clean row.** | `tests/test_p.py::test_a` |\n")
    assert graph_laws.main(["--root", str(root)]) == 0
    output = capsys.readouterr().out
    assert REFUSAL not in output
    assert "hold" in output


@pytest.mark.spec("PIPE-CONNSPEC-R191.3")
def test_the_laws_hold_over_every_real_spec_tree() -> None:
    """The decidable laws hold over the whole corpus: no cycle, no contradiction, every rollup covered."""
    from pipelines_hooks.specs.generator import computed

    documents = computed(REPO_ROOT, "HEAD")
    findings: list[str] = []
    for path, document in documents.items():
        text = (path.parent / "requirements.md").read_text(encoding="utf-8")
        findings += dependency_findings(parse_rows(text))
        findings += outcome_findings(text)
        findings += rollup_findings(document)
    assert findings == [], "\n".join(findings[:20])
