"""The ``Part:`` line: declaration parsing, the four gate codes, and the guidance that defines it."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.specs import part_line

ROOT = Path(__file__).parents[1]

SPEC = """# FOO — Feature

## Delivery mapping

Component: Gateway
Part: gateway.door — Door and admission
Depends-on: FOO-R001

## User Scenarios & Testing
"""


@pytest.mark.spec("PIPE-PAGES-R063.1")
def test_part_line_parses_id_and_optional_label() -> None:
    decl = part_line.part_declaration(SPEC)
    assert decl == part_line.PartDecl(part="gateway.door", label="Door and admission")
    # A bare id, without a label, declares too.
    assert part_line.part_declaration("Component: x\nPart: gateway\n") == part_line.PartDecl(part="gateway", label="")
    # Fenced examples are not declarations: the reader skips fenced code like the delivery generator.
    fenced = "```markdown\nPart: other.fake — Not a declaration\n```\nPart: gateway.door — Real\n"
    assert part_line.part_declaration(fenced) == part_line.PartDecl(part="gateway.door", label="Real")
    # No declaration at all is None.
    assert part_line.part_declaration("# FOO — Feature\n\nComponent: Gateway\n") is None
    # The part id is dotted lowercase segments, with an optional child depth.
    assert part_line.PART_RE.match("city.game.space") and part_line.PART_RE.match("gateway")
    assert part_line.PART_RE.match("conn.infra.repository-manager.workspacehost")
    assert (
        not part_line.PART_RE.match("Gateway")
        and not part_line.PART_RE.match("a-.b")
        and not part_line.PART_RE.match("-a")
        and not part_line.PART_RE.match("a..b")
        and not part_line.PART_RE.match("a.")
    )


@pytest.mark.spec("PIPE-PAGES-R063.2")
def test_each_part_finding_is_reported_with_its_code() -> None:
    registry = {"pages_node": {"core": "core"}}
    specs = {
        "missing": "# FOO — Feature\n\nComponent: Gateway\n",
        "malformed": "# FOO — Feature\n\nPart: Core.Door — Wrong shape\n",
        "twice": "# FOO — Feature\n\nPart: core.door — One\nPart: core.gate — Two\n",
        "outside": "# FOO — Feature\n\nPart: other.door — Not this repository\n",
        "a-first": "# FOO — Feature\n\nPart: core.door — Door\n",
        "z-clash": "# FOO — Feature\n\nPart: core.door — Gateway\n",
        "clean": "# FOO — Feature\n\nPart: core.gate — Gate\n",
    }
    found = part_line.check_parts("core", specs, registry)
    codes = [(f.path.parts[1], f.code) for f in found]
    assert ("missing", "PART_MISSING") in codes
    assert ("malformed", "PART_MALFORMED") in codes
    assert ("twice", "PART_MALFORMED") in codes
    assert ("outside", "PART_OUTSIDE_REPO") in codes
    assert ("z-clash", "PART_LABEL_CONFLICT") in codes
    assert not [f for f in found if f.path.parts[1] in ("a-first", "clean")]
    # The finding renders as its path, line and code, like the third-party-name finding.
    rendered = [f.render() for f in found]
    assert any("specs/missing/spec.md:1: PART_MISSING" in r for r in rendered)
    assert any("PART_OUTSIDE_REPO" in r and "core" in r for r in rendered)
    # A repository the registry does not map declares no placement and gets no findings.
    assert part_line.check_parts("unmapped-repo", specs, registry) == []
    # One part id with one label across two specs is not a conflict; a part at the top level is valid.
    assert part_line.check_parts("core", {"a": "# A\n\nPart: core\n", "b": "# B\n\nPart: core\n"}, registry) == []


@pytest.mark.spec("PIPE-PAGES-R063.6")
def test_spec_template_and_standard_define_the_part_line() -> None:
    template = (ROOT / ".specify/templates/spec-template.md").read_text(encoding="utf-8")
    standard = (ROOT / "reference/spec-standard.md").read_text(encoding="utf-8")
    assert "Part: [repo-part].[child-part] — [label]" in template
    # The template line sits beside Component: in the delivery mapping block.
    block = template[template.index("## Delivery mapping") :]
    assert "Component:" in block and "Part:" in block
    assert block.index("Component:") < block.index("Part:")
    # The standard defines the declaration, its four gate codes and the repository-owns rule.
    section = standard[standard.index("## Delivery relationships") :]
    for code in ("PART_MISSING", "PART_MALFORMED", "PART_OUTSIDE_REPO", "PART_LABEL_CONFLICT"):
        assert code in section
    assert "A repository owns its own child parts" in section
    assert "Part: gateway.door — Door and admission" in section
