"""The connector standard reference names the cross-connector use cases and naming rules."""

from __future__ import annotations

from pathlib import Path

import pytest

STANDARD = Path(__file__).resolve().parents[1] / "reference" / "connector-surface.md"


# spec: PIPE-CONNSPEC-R194
@pytest.mark.spec("PIPE-CONNSPEC-R194")
def test_the_standard_names_both_rules():
    text = STANDARD.read_text(encoding="utf-8")
    assert "## Cross-connector use cases" in text
    assert "## Connector naming" in text
    for label in ("Join keys", "OWL", "SHACL", "UQL"):
        assert f"| {label} |" in text
    assert "`<creative-name>-connector`" in text
    assert "`<creative_name>_connector`" in text
    assert "PIPE-CONNSPEC-R193" in text
    assert "PIPE-CONNSPEC-R194" in text


# spec: PIPE-CONNSPEC-R195
@pytest.mark.spec("PIPE-CONNSPEC-R195")
def test_the_standard_names_the_fewest_connectors_rule():
    text = STANDARD.read_text(encoding="utf-8")
    assert "## Overlap search" in text
    assert "fewest connectors" in text
    assert "PIPE-CONNSPEC-R195" in text
    assert "US-CONNECTOR-BUILDER-R020.9" in text


# spec: PIPE-CONNSPEC-R196
@pytest.mark.spec("PIPE-CONNSPEC-R196")
def test_the_standard_names_the_condensed_surface():
    text = STANDARD.read_text(encoding="utf-8")
    assert "## Condensed MCP surface" in text
    assert "one MCP tool per resource" in text
    assert "`method` parameter" in text
    assert "`<prefix>_<resource>`" in text
    assert "condensed_census" in text
    assert "| Tools | One typed tool per resource with a `method` parameter" in text
    assert "register_method_tools" in text
    assert "`action_dispatch=True` is a gap" in text
    assert "PIPE-CONNSPEC-R196" in text
    assert "PIPE-CONNSPEC-R197" in text
    assert "PIPE-VALIDATION-R001.12.1" in text
