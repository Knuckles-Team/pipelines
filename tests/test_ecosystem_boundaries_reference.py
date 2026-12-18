"""The ecosystem boundaries reference routes connector consolidation to the covering connector."""

from __future__ import annotations

from pathlib import Path

import pytest

BOUNDARIES = Path(__file__).resolve().parents[1] / "reference" / "ecosystem-boundaries.md"


# spec: PIPE-CONNSPEC-R197
@pytest.mark.spec("PIPE-CONNSPEC-R197")
def test_the_boundaries_name_the_consolidation_rule():
    text = BOUNDARIES.read_text(encoding="utf-8")
    assert "overlapping sources share one connector" in text and "## Connector consolidation" in text
    connectors_row = next(line for line in text.splitlines() if line.startswith("| Connectors ("))
    assert "share one connector" in connectors_row
    assert "extends that connector instead of creating a repository" in text
    assert "PIPE-CONNSPEC-R195" in text and "PIPE-CONNSPEC-R198" in text
