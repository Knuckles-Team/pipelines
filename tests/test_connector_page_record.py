"""The connector page record: given name, system and category from committed sources (PIPE-PAGES-R100)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from scripts.connector_page_record import RecordError, build_record, categories, main  # noqa: E402

MODEL = {
    "id": "root",
    "children": [
        {
            "id": "connectors",
            "children": [
                {"id": "conn.media", "label": "Media and entertainment", "children": [{"repo": "demo-mcp"}]},
                {"id": "conn.data", "label": "Data platforms", "children": [{"repo": "other-mcp"}]},
            ],
        }
    ],
}
PYPROJECT = {"project": {"name": "demo-mcp", "version": "1.2.3", "description": "Demo MCP server"}}
ENTRIES = {"demo-mcp": {"repo": "demo-mcp", "name": "Vendor", "system": "the demo vendor", "sentence": "Does demos."}}


@pytest.mark.spec("PIPE-PAGES-R100")
def test_the_record_carries_the_package_name_the_system_and_the_category() -> None:
    record = build_record("demo-mcp", pyproject=PYPROJECT, entries=ENTRIES, model=MODEL)
    assert record["name"] == "demo-mcp" and record["system"] == "the demo vendor"
    assert record["category"] == {"key": "media", "title": "Media and entertainment", "order": 1}
    assert record["hub_url"] == "/connectors/demo-mcp/" and record["category_url"] == "/connectors/media/"
    assert record["version"] == "1.2.3" and record["purpose"] == "Does demos."


@pytest.mark.spec("PIPE-PAGES-R100")
def test_a_connector_the_model_does_not_place_and_a_renamed_package_are_refused() -> None:
    with pytest.raises(RecordError, match="CONNECTOR_UNPLACED"):
        build_record("lost-mcp", pyproject={"project": {"name": "lost-mcp"}}, entries={}, model=MODEL)
    with pytest.raises(RecordError, match="CONNECTOR_NAME_MISMATCH"):
        build_record("demo-mcp", pyproject={"project": {"name": "demo"}}, entries={}, model=MODEL)


@pytest.mark.spec("PIPE-PAGES-R100")
def test_categories_come_in_model_order_and_the_real_model_places_every_domain() -> None:
    assert [c["key"] for c in categories(MODEL)] == ["media", "data"]
    real = json.loads((ROOT / "scripts/architecture_explorer/model.json").read_text(encoding="utf-8"))
    keys = [c["key"] for c in categories(real)]
    assert keys[:8] == ["media", "infra", "data", "security", "business", "knowledge", "home", "finance"]


@pytest.mark.spec("PIPE-PAGES-R100")
def test_the_command_writes_the_record_and_exits_1_on_a_refusal(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo-mcp"\nversion = "1.0.0"\n', encoding="utf-8")
    model = tmp_path / "model.json"
    model.write_text(json.dumps(MODEL), encoding="utf-8")
    out = tmp_path / "out" / "connector-page.json"
    args = [
        "--repo",
        "demo-mcp",
        "--pyproject",
        str(tmp_path / "pyproject.toml"),
        "--model",
        str(model),
        "--out",
        str(out),
    ]
    assert main(args) == 0 and json.loads(out.read_text(encoding="utf-8"))["id"] == "demo-mcp"
    assert main(["--repo", "lost-mcp", *args[2:]]) == 1
