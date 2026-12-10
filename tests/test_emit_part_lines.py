"""The R063.5 migration script: every claimed family gets its node id and label as a Part: line."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from scripts.architecture_explorer.emit_part_lines import (  # noqa: E402
    claimed_parts,
    emit_repository,
    insert_part_line,
    part_for,
    part_line,
)

MODEL = json.loads((ROOT / "scripts/architecture_explorer/model.json").read_text(encoding="utf-8"))


@pytest.mark.spec("PIPE-PAGES-R063.5")
def test_each_claimed_family_gets_its_node_id_and_label() -> None:
    claims = claimed_parts(MODEL)
    # A claimed family maps to the claiming node's id and label.
    assert part_for(claims, "medulla", "decision-engine") == ("eg.decide", "Decision Engine")
    # A wildcard claim owns every family of its repository.
    assert part_for(claims, "arbora-city", "any-family") == part_for(claims, "arbora-city", "*")
    # An unclaimed family has no part.
    assert part_for(claims, "medulla", "no-such-family") is None
    # Every claim of the shipped model is a dotted lowercase id.
    assert all(part and part == part.lower() for (repo, _fam), (part, _label) in claims.items() if repo)
    # The declaration line carries the label after an em dash.
    assert part_line("city.game", "Game") == "Part: city.game — Game"
    assert part_line("city", "") == "Part: city"


@pytest.mark.spec("PIPE-PAGES-R063.5")
def test_the_line_lands_beside_component_and_never_rewrites_a_declaration(tmp_path) -> None:
    spec = tmp_path / "specs" / "demo" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(
        "# DEMO — Demo\n\n## Delivery mapping\n\nComponent: Thing\nDepends-on: DEMO-R001\n", encoding="utf-8"
    )
    updated = insert_part_line(spec.read_text(encoding="utf-8"), "demo.thing", "Thing")
    assert updated is not None
    lines = updated.splitlines()
    assert lines[lines.index("Component: Thing") + 1] == "Part: demo.thing — Thing"
    # A spec that already declares a part is never rewritten.
    assert insert_part_line(updated, "demo.other", "Other") is None
    # A spec without a declaration block takes the line under its title.
    assert insert_part_line("# DEMO — Demo\n\n## User Scenarios\n", "demo.thing", "Thing") == (
        "# DEMO — Demo\n\nPart: demo.thing — Thing\n\n## User Scenarios\n"
    )
    assert insert_part_line("no title here\n", "demo.thing", "Thing") is None
    # The repository walk writes one line per claimed family and leaves the rest alone.
    claims = {("demo", "alpha"): ("demo.alpha", "Alpha"), ("demo", "beta"): ("demo.beta", "")}
    for name in ("alpha", "beta", "gamma"):
        child = spec.parent.parent / name / "spec.md"
        child.parent.mkdir(parents=True, exist_ok=True)
        child.write_text(f"# {name.upper()} — {name}\n\n## Delivery mapping\n\nComponent: {name}\n", encoding="utf-8")
    written = emit_repository(tmp_path, claims, "demo")
    assert written == ["alpha", "beta"]
    assert "Part: demo.alpha — Alpha" in (spec.parent.parent / "alpha" / "spec.md").read_text(encoding="utf-8")
    assert "Part:" not in (spec.parent.parent / "gamma" / "spec.md").read_text(encoding="utf-8")


def test_the_first_segment_is_the_registry_top_level_part() -> None:
    from scripts.architecture_explorer.emit_part_lines import under_top

    assert under_top("pipe.gates.identity", "pipelines") == "pipelines.gates.identity"
    assert under_top("pipe", "pipelines") == "pipelines"
    assert under_top("demo.alpha", None) == "demo.alpha"
