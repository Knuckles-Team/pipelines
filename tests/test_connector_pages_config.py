"""A connector site builds from its manifest keys only (PIPE-PAGES-R098)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.connector_pages_config import ConfigError, effective_config, main  # noqa: E402

OWN = """site_name: "demo-mcp"
site_url: "https://knuckles-team.github.io/demo-mcp/"
repo_url: "https://github.com/Knuckles-Team/demo-mcp"
theme:
  name: material
  favicon: https://example.org/favicon.png
  palette:
    - scheme: slate
      primary: indigo
plugins:
  - search
extra:
  social:
    - icon: fontawesome/brands/github
nav:
  - Home: index.md
  - Setup: setup.md
markdown_extensions:
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
"""


@pytest.mark.spec("PIPE-PAGES-R098")
def test_a_connector_theme_palette_favicon_and_social_keys_are_dropped_and_named() -> None:
    text, dropped = effective_config(OWN, record="assets/connector-page.json")
    assert dropped == ["theme", "plugins", "extra"]
    assert "indigo" not in text and "favicon" not in text and "social" not in text
    assert text.startswith("INHERIT: .pipeline-theme/templates/mkdocs-theme/base.mkdocs.yml\n")
    assert "extra:\n  connector_record: assets/connector-page.json\n" in text


@pytest.mark.spec("PIPE-PAGES-R098")
def test_the_manifest_keys_survive_unchanged() -> None:
    text, _ = effective_config(OWN)
    assert 'site_name: "demo-mcp"' in text and "nav:\n  - Home: index.md\n  - Setup: setup.md" in text
    assert "!!python/name:pymdownx.superfences.fence_code_format" in text


@pytest.mark.spec("PIPE-PAGES-R098")
def test_a_configuration_without_a_site_name_or_with_a_repeated_key_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="CONNECTOR_CONFIG_INVALID"):
        effective_config("nav:\n  - Home: index.md\n")
    with pytest.raises(ConfigError, match="declared twice"):
        effective_config("site_name: a\nsite_name: b\n")
    path = tmp_path / "mkdocs.yml"
    path.write_text("nav: []\n", encoding="utf-8")
    assert main(["--mkdocs", str(path)]) == 1
    path.write_text(OWN, encoding="utf-8")
    assert main(["--mkdocs", str(path)]) == 0 and "\ntheme:" not in path.read_text(encoding="utf-8")
