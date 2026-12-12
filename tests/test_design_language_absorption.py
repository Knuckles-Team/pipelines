"""The absorbed rows keep their IDs and their families (PIPE-DESIGN-R015).

The pages material and motion rows stay in ecosystem-pages-parity; the
overstory design seed stays in the overstory browser-design-system family.
This family cross-references them by ID and moves no row: a moved row would
break committed ``Spec:`` trailers and bound tests. The test reads the two
requirements files and the family spec, and proves the cited rows still live
in their owning family with their bound tests.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.specs.requirements_doc import parse_rows

ROOT = Path(__file__).parents[1]
PAGES_REQUIREMENTS = ROOT / "specs" / "ecosystem-pages-parity" / "requirements.md"
DESIGN_REQUIREMENTS = ROOT / "specs" / "design-language" / "requirements.md"
DESIGN_SPEC = ROOT / "specs" / "design-language" / "spec.md"
EXPLORER_TESTS = ROOT / "tests" / "test_architecture_explorer.py"

#: The absorbed references this family cites by ID, never owns.
ABSORBED = (
    "PIPE-PAGES-R049",
    "PIPE-PAGES-R050",
    "OVERSTORY-DESIGN-R002",
    "OVERSTORY-DESIGN-R013",
    "TUIG-RUNTIME-R008",
    "AXIL-CLIENT-R013",
)


@pytest.mark.spec("PIPE-DESIGN-R015")
def test_absorbed_rows_keep_ids_and_owning_families() -> None:
    # The pages material and motion rows still exist in their owning family.
    pages_rows = {row.id: row for row in parse_rows(PAGES_REQUIREMENTS.read_text(encoding="utf-8"))}
    for row_id in ("PIPE-PAGES-R049", "PIPE-PAGES-R050"):
        assert row_id in pages_rows, row_id
        assert pages_rows[row_id].retired_reason is None, row_id
    # Their bound tests still live in the owning family's test file, and the
    # owning rows still cite them.
    explorer = EXPLORER_TESTS.read_text(encoding="utf-8")
    assert "def test_every_surface_uses_a_glass_level_and_layers_stay_translucent" in explorer
    assert "def test_reduced_motion_disables_parallax_scale_and_pulse" in explorer
    pages_text = PAGES_REQUIREMENTS.read_text(encoding="utf-8")
    assert "test_every_surface_uses_a_glass_level_and_layers_stay_translucent" in pages_text
    assert "test_reduced_motion_disables_parallax_scale_and_pulse" in pages_text
    # This family moves no row: every row it owns is its own.
    design_rows = parse_rows(DESIGN_REQUIREMENTS.read_text(encoding="utf-8"))
    assert design_rows
    assert all(row.id.startswith("PIPE-DESIGN-") for row in design_rows)
    # The absorbed references are cited by ID in the family spec and the
    # family requirements, so a reader resolves them in the owning family.
    spec_text = DESIGN_SPEC.read_text(encoding="utf-8")
    design_text = DESIGN_REQUIREMENTS.read_text(encoding="utf-8")
    for row_id in ABSORBED:
        assert row_id in spec_text, row_id
    for row_id in ("PIPE-PAGES-R049", "PIPE-PAGES-R050"):
        assert row_id in design_text, row_id
