"""The README front-door standard document and its registration (PIPE-PAGES-R070.1, R070.3).

The gate's behaviour, refusal and evidence tests live under ``tests/hooks/test_front_door_header.py``,
where the catalogue's planted-violation contract scans.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from pipelines_hooks.cli import GATES

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.spec("PIPE-PAGES-R070.1")
def test_standard_names_the_three_pointers() -> None:
    text = (ROOT / "reference" / "readme-front-door.md").read_text(encoding="utf-8")
    assert "https://knuckles-team.github.io/<slug>/" in text, "the Pages pointer"
    assert "https://knuckles-team.github.io/architecture/#repo=<slug>" in text, "the Canopy pointer"
    assert "https://knuckles-team.github.io/" in text, "the organization pointer"
    assert "badges or links" in text.lower() or "badge or a link" in text.lower()
    assert "Regeneration" in text, "the standard carries the fleet regeneration rule"


@pytest.mark.spec("PIPE-PAGES-R070.3")
def test_gate_is_registered_in_the_cli_catalogue() -> None:
    assert "front-door-header" in GATES
    assert GATES["front-door-header"] == "pipelines_hooks.docs.front_door_header"
    hooks = yaml.safe_load((ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8"))
    entry = next(hook for hook in hooks if hook["id"] == "front-door-header")
    assert entry["entry"] == "pipelines-hook front-door-header"
    assert set(entry["stages"]) == {"pre-commit", "pre-push"}
    assert "front-door-header" in (ROOT / "README.md").read_text(encoding="utf-8")
