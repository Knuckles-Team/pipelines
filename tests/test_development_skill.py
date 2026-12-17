"""The repository ships its development skill with valid frontmatter and a public-only body."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
SKILL = ROOT / "skills" / "pipelines-development" / "SKILL.md"
INTERNAL = [
    r"/home/",
    r"/var/tmp",
    r"/Users/",
    r"~/",
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    r"\b[\w-]+\.(?:lan|internal|local|home|corp)\b",
    r"(?i)homelab",
]


def _parts() -> tuple[dict, str]:
    _, front, body = SKILL.read_text().split("---\n", 2)
    return yaml.safe_load(front), body


@pytest.mark.spec("PIPE-CONNSPEC-R200")
def test_skill_frontmatter_is_valid() -> None:
    meta, body = _parts()
    assert set(meta) == {"name", "description", "license", "metadata"}
    assert meta["name"] == SKILL.parent.name == "pipelines-development"
    assert 0 < len(meta["description"]) < 300
    assert meta["license"] == "MIT"
    assert set(meta["metadata"]) == {"author", "version"}
    assert body.strip()


@pytest.mark.spec("PIPE-CONNSPEC-R200")
def test_skill_body_names_nothing_private() -> None:
    meta, body = _parts()
    text = f"{meta['description']}\n{body}"
    hits = [p for p in INTERNAL if re.search(p, text)]
    assert hits == []
