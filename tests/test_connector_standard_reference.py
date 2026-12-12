"""The connector standard reference names the cross-connector use cases and naming rules."""

from __future__ import annotations

from pathlib import Path

import pytest

STANDARD = Path(__file__).resolve().parents[1] / "reference" / "connector-surface.md"


# spec: PIPE-CONNSPEC-R192
@pytest.mark.spec("PIPE-CONNSPEC-R192")
def test_the_standard_names_both_rules():
    text = STANDARD.read_text(encoding="utf-8")
    assert "## Cross-connector use cases" in text
    assert "## Connector naming" in text
    for label in ("Join keys", "OWL", "SHACL", "UQL"):
        assert f"| {label} |" in text
    assert "`<creative-name>-connector`" in text
    assert "`<creative_name>_connector`" in text
    assert "PIPE-CONNSPEC-R191" in text
    assert "PIPE-CONNSPEC-R192" in text


# spec: PIPE-CONNSPEC-R193
@pytest.mark.spec("PIPE-CONNSPEC-R193")
def test_the_standard_names_the_fewest_connectors_rule():
    text = STANDARD.read_text(encoding="utf-8")
    assert "## Overlap search" in text
    assert "fewest connectors" in text
    assert "PIPE-CONNSPEC-R193" in text
    assert "US-CONNECTOR-BUILDER-R020.9" in text
