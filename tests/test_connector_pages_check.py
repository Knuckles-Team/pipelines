"""The connector pages check, one fixture per code (PIPE-PAGES-R102)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from scripts import connector_pages_check as cpc  # noqa: E402
from pipelines_hooks.connector.pages import check  # noqa: E402
from scripts.connector_pages_check import main  # noqa: E402

SLUG = "demo-mcp"
SITE = "https://knuckles-team.github.io"
MODEL = {
    "id": "r",
    "children": [{"id": "connectors", "children": [{"id": "conn.media", "label": "M", "children": [{"repo": SLUG}]}]}],
}
README = f"# {SLUG}\n\n[Pages]({SITE}/{SLUG}/) [Canopy]({SITE}/architecture/#repo={SLUG}) [Org]({SITE}/)\n"
CONFIG = f'site_name: "{SLUG}"\nsite_url: "{SITE}/{SLUG}/"\nrepo_url: "https://github.com/Knuckles-Team/{SLUG}"\nnav:\n  - Home: index.md\n'


def _repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / SLUG
    (repo / "docs").mkdir(parents=True)
    (repo / ".github/workflows").mkdir(parents=True)
    (repo / "pyproject.toml").write_text(f'[project]\nname = "{SLUG}"\n', encoding="utf-8")
    (repo / "mkdocs.yml").write_text(CONFIG, encoding="utf-8")
    (repo / "docs/index.md").write_text(f"# {SLUG}\n\nText.\n", encoding="utf-8")
    (repo / "README.md").write_text(README, encoding="utf-8")
    (repo / ".github/workflows/connector.yml").write_text("jobs:\n  pipeline:\n    uses: x\n", encoding="utf-8")
    model = tmp_path / "model.json"
    model.write_text(json.dumps(MODEL), encoding="utf-8")
    return repo, model


def _codes(repo: Path, model: Path) -> list[str]:
    return [line.split()[0] for line in check(repo, slug=SLUG, model=model, shared_css=cpc.SHARED_CSS)]


@pytest.mark.spec("PIPE-PAGES-R102")
def test_a_conforming_fixture_prints_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, model = _repo(tmp_path)
    assert main([str(repo), "--slug", SLUG, "--model", str(model)]) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.spec("PIPE-PAGES-R102")
def test_each_code_fires_on_a_fixture_that_breaks_exactly_that_rule(tmp_path: Path) -> None:
    cases = {
        "CP001": lambda r: (r / "mkdocs.yml").write_text(CONFIG + "theme:\n  name: material\n", encoding="utf-8"),
        "CP002": lambda r: (r / "mkdocs.yml").write_text(CONFIG.replace(f'"{SLUG}"', '"Vendor"', 1), encoding="utf-8"),
        "CP003": lambda r: (r / "mkdocs.yml").write_text(CONFIG.replace(f"/{SLUG}/", "/other/"), encoding="utf-8"),
        "CP004": lambda r: (r / "docs/index.md").unlink(),
        "CP005": lambda r: (r / "docs/index.md").write_text("# x\n\n<style>a{color:#fff}</style>\n", encoding="utf-8"),
        "CP006": lambda r: (r / "docs/site.css").write_text("a{}", encoding="utf-8"),
        "CP007": lambda r: (r / ".github/workflows/connector.yml").write_text(
            "pages-enabled: false\n", encoding="utf-8"
        ),
        "CP008": lambda r: (r / "README.md").write_text("# demo\n", encoding="utf-8"),
    }
    for code, break_it in cases.items():
        repo, model = _repo(tmp_path / code)
        break_it(repo)
        assert set(_codes(repo, model)) == {code}, code
    repo, model = _repo(tmp_path / "CP009")
    model.write_text(json.dumps({"id": "r", "children": [{"id": "connectors", "children": []}]}), encoding="utf-8")
    assert _codes(repo, model) == ["CP009"]


@pytest.mark.spec("PIPE-PAGES-R102")
def test_foreign_assets_inline_colours_and_a_stale_shared_stylesheet_are_named(tmp_path: Path) -> None:
    repo, model = _repo(tmp_path)
    (repo / "docs/index.md").write_text(
        '# x\n\n![a](https://cdn.example.org/a.png)\n<p style="color: red">x</p>\n```\n<style>ok in code</style>\n```\n',
        encoding="utf-8",
    )
    (repo / "docs/stylesheets").mkdir()
    (repo / "docs/stylesheets/extra.css").write_text("stale", encoding="utf-8")
    lines = check(repo, slug=SLUG, model=model, shared_css=cpc.SHARED_CSS)
    assert any("an asset from another origin" in line for line in lines)
    assert any("an inline colour" in line for line in lines)
    assert not any("header, style, link or script" in line for line in lines)
    assert cpc.SHARED_CSS.is_file() and any("differs from the shared copy" in line for line in lines)
