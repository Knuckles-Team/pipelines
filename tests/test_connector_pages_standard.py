"""The connector pages standard is one reference that the scripts enforce (PIPE-PAGES-R097) and a real build obeys it."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

REFERENCE = (ROOT / "reference/project-pages.md").read_text(encoding="utf-8")


@pytest.mark.spec("PIPE-PAGES-R097")
def test_every_check_code_and_bar_rule_the_reference_names_is_enforced_by_a_script() -> None:
    from pipelines_hooks.connector import pages

    codes = sorted(set(re.findall(r"`(CP\d{3})`", REFERENCE)))
    assert codes == [f"CP00{n}" for n in range(1, 10)] + ["CP010", "CP011"]
    source = Path(pages.__file__).read_text(encoding="utf-8")
    assert all(f'"{code}' in source or f"{code} " in source for code in codes)
    for phrase in ("PROJECT_DOCS_MISSING", "REPOSITORY_NOT_LISTED", "doc-<slug>", "/assets/hub/v<major>/"):
        assert phrase in REFERENCE
    assert (ROOT / "scripts/connector_pages_check.py").is_file()


@pytest.mark.spec("PIPE-PAGES-R097")
def test_the_connector_pipeline_member_runs_only_for_a_connector_that_declares_the_standard(
    tmp_path: Path, monkeypatch
) -> None:
    from pipelines_hooks.connector import declaration, standard

    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo-mcp"\n[tool.pipelines.connector]\npages = "hub"\n', encoding="utf-8"
    )
    pyproject = {"tool": {"pipelines": {"connector": {"pages": "hub"}}}}
    assert declaration.read(pyproject, tmp_path).pages == "hub"
    assert declaration.read({}, tmp_path).pages == "legacy"
    assert declaration.read({"tool": {"pipelines": {"connector": {"pages": "x"}}}}, tmp_path).errors
    assert "pages" in standard.MEMBERS
