"""The connector workflow publishes `docs/` by default, the convention the scaffold shares (PIPE-GATES-R117)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]


@pytest.mark.spec("PIPE-GATES-R117")
def test_the_connector_workflow_publishes_docs_by_default() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/connector_pipeline.yml").read_text(encoding="utf-8"))
    assert workflow[True]["workflow_call"]["inputs"]["pages-content-source"]["default"] == "docs"
    standard = (ROOT / "reference/ci-standard.md").read_text(encoding="utf-8")
    assert "keeps its documentation under `docs/` and sets no `pages-content-source` override" in standard
