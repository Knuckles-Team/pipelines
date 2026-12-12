"""The declared proof units: one per formal row of the spec-status family.

Each unit names the model file that proves the row's theorem, the theorem
reference the row's ``Formal:`` clause carries, and the code the model
references as data (its bound code). The content hash of a unit covers the
model file and every bound-code file; the touched-proof gate re-checks exactly
the units whose content hash moved since the proof registry recorded a verdict,
and the status computation reports a formal row VERIFIED only while its unit's
record is current. The ``theoremName`` and ``boundCode`` declarations inside
each model file are the same data, checked by the bound tests.
"""

from __future__ import annotations

from typing import NamedTuple


class ProofUnit(NamedTuple):
    """One declared proof: a model file, the theorem it proves, its bound code."""

    model: str
    theorem: str
    bound_code: tuple[str, ...]


#: The declared proof units, in row order. Every formal row names one of these
#: theorems; a row whose clause names no declared theorem is refused.
PROOFS: tuple[ProofUnit, ...] = (
    ProofUnit(
        model="formal/models/spec-status-field.lean",
        theorem="st/formal_field_is_typed",
        bound_code=(
            "pipelines_hooks/specs/formal_field.py",
            "pipelines_hooks/specs/requirements_doc.py",
        ),
    ),
    ProofUnit(
        model="formal/models/spec-status-proof.lean",
        theorem="st/verified_requires_current_proof",
        bound_code=(
            "pipelines_hooks/specs/records.py",
            "pipelines_hooks/specs/generator.py",
            "pipelines_hooks/formal/gate.py",
        ),
    ),
    ProofUnit(
        model="formal/models/spec-graph-laws.lean",
        theorem="st/spec_graph_laws",
        bound_code=(
            "pipelines_hooks/specs/graph_laws.py",
            "pipelines_hooks/specs/requirements_doc.py",
        ),
    ),
    ProofUnit(
        model="formal/models/spec-status-lattice.lean",
        theorem="st/status_computation_is_a_lattice",
        bound_code=(
            "pipelines_hooks/specs/ids.py",
            "pipelines_hooks/specs/rollup.py",
            "pipelines_hooks/specs/generator.py",
            "pipelines_hooks/specs/records.py",
        ),
    ),
)


def unit_for_theorem(theorem: str) -> ProofUnit | None:
    """The declared unit whose theorem is ``theorem``, or None."""
    return next((unit for unit in PROOFS if unit.theorem == theorem), None)
