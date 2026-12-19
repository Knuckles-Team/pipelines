"""The connector pages standard is one reference that the scripts enforce (PIPE-PAGES-R097) and a real build obeys it."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from scripts import connector_hub_assets, connector_page_record, connector_pages_config  # noqa: E402
from scripts.site_links import check_tree  # noqa: E402

REFERENCE = (ROOT / "reference/project-pages.md").read_text(encoding="utf-8")


@pytest.mark.spec("PIPE-PAGES-R097")
def test_every_check_code_and_bar_rule_the_reference_names_is_enforced_by_a_script() -> None:
    from pipelines_hooks.connector import pages

    codes = sorted(set(re.findall(r"`(CP\d{3})`", REFERENCE)))
    assert codes == [f"CP00{n}" for n in range(1, 10)] + ["CP010", "CP011"]
    source = Path(pages.__file__).read_text(encoding="utf-8")
    assert all(f'"{code}' in source or f"{code} " in source for code in codes)
    for phrase in ("data-cx-bar", "Back to the ecosystem", "noopener noreferrer", "/assets/hub/v<major>/"):
        assert phrase in REFERENCE
    scripts = {
        "connector_pages_check.py",
        "connector_pages_probe.py",
        "connector_page_record.py",
        "connector_pages_config.py",
        "connector_hub_assets.py",
    }
    assert {"connector_pages_check.py", "connector_pages_probe.py"} <= {
        s for s in scripts if s.replace(".py", "") in REFERENCE.replace("python scripts/", "")
    }
    assert all((ROOT / "scripts" / name).is_file() for name in scripts)
    assert {connector_pages_config, connector_hub_assets, connector_page_record}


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


def _hub(root: Path) -> Path:
    import hashlib

    root.mkdir(parents=True)
    files = {"connector.css": b".cx-bar{outline:0}", "shell.js": b"", "categories.json": b"[]"}
    for name, data in files.items():
        (root / name).write_bytes(data)
    manifest = {"major": 1, "files": {n: hashlib.sha256(d).hexdigest() for n, d in files.items()}}
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


@pytest.mark.spec("PIPE-PAGES-R098")
@pytest.mark.spec("PIPE-PAGES-R099")
@pytest.mark.spec("PIPE-PAGES-R101")
def test_a_connector_with_its_own_theme_builds_with_the_bar_the_hub_links_and_no_own_look(tmp_path: Path) -> None:
    mkdocs = shutil.which("mkdocs") or str(Path(sys.executable).with_name("mkdocs"))
    if not Path(mkdocs).exists():
        pytest.skip("mkdocs is not installed")
    repo = tmp_path / "demo-mcp"
    (repo / "docs").mkdir(parents=True)
    (repo / "docs/index.md").write_text("# demo-mcp\n\n*Connects the demo system.*\n\nHello.\n", encoding="utf-8")
    (repo / "docs/more.md").write_text("# More\n\nText.\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('[project]\nname = "demo-mcp"\nversion = "1.2.3"\n', encoding="utf-8")
    (repo / "mkdocs.yml").write_text(
        'site_name: "demo-mcp"\nsite_url: "https://knuckles-team.github.io/demo-mcp/"\n'
        'repo_url: "https://github.com/Knuckles-Team/demo-mcp"\n'
        "theme:\n  name: material\n  favicon: https://example.test/own.png\n  palette:\n    - scheme: default\n      primary: indigo\n"
        "nav:\n  - Home: index.md\n  - More: more.md\n",
        encoding="utf-8",
    )
    model = {
        "id": "r",
        "children": [
            {
                "id": "connectors",
                "children": [
                    {"id": "conn.media", "label": "Media and entertainment", "children": [{"repo": "demo-mcp"}]}
                ],
            }
        ],
    }
    (tmp_path / "model.json").write_text(json.dumps(model), encoding="utf-8")
    record = "docs/assets/connector-page.json"
    assert (
        connector_page_record.main(
            [
                "--repo",
                "demo-mcp",
                "--pyproject",
                str(repo / "pyproject.toml"),
                "--model",
                str(tmp_path / "model.json"),
                "--out",
                str(repo / record),
            ]
        )
        == 0
    )
    assert connector_pages_config.main(["--mkdocs", str(repo / "mkdocs.yml"), "--record", record]) == 0
    assert (
        connector_hub_assets.main(
            ["--source", str(_hub(tmp_path / "hub")), "--major", "1", "--site-assets", str(repo / "docs/assets")]
        )
        == 0
    )
    (repo / ".pipeline-theme").symlink_to(ROOT, target_is_directory=True)
    from scripts.sync_mkdocs_theme import sync_theme

    sync_theme(source_root=ROOT, repository_root=repo, content_source="docs", mode="sync")
    (repo / "docs/assets/shell/tokens.css").write_text(":root{--background:#e9ede5}", encoding="utf-8")
    result = subprocess.run([mkdocs, "build", "-q"], cwd=repo, capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stderr
    home = (repo / "site/index.html").read_text(encoding="utf-8")
    assert home.count("data-sx-header") == 1 and home.count("data-cx-bar") == 1
    assert "indigo" not in home and "example.test" not in home
    baked = home.index('data-cx-assets="baked"')
    assert baked < home.index('data-cx-assets="live"') and 'href="/assets/hub/v1/connector.css"' in home
    assert "<title>demo-mcp | Media and entertainment | Arbora ecosystem</title>" in home
    assert 'href="assets/hub/v1/connector.css"' in home
    deeper = (repo / "site/more/index.html").read_text(encoding="utf-8")
    assert deeper.count("data-cx-bar") == 1 and 'href="../assets/hub/v1/connector.css"' in deeper
    assert "<title>More | demo-mcp |" in deeper
    # the built connector pages satisfy the connector rules of the link checker
    tree = tmp_path / "tree"
    shutil.copytree(repo / "site", tree / "demo-mcp")
    problems, _ = check_tree(tree, origin="http://localhost:1")
    rules = ("CONNECTOR_BAR_MISSING", "hub stylesheet", "given name", "noopener")
    assert [p for p in problems if any(rule in p for rule in rules)] == [], problems
