"""The spec-standard gate refuses a connector spec without cross-connector use cases."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.specs import connector_use_cases
from pipelines_hooks.specs.standard import main
from tests.git_fixture_environment import fixture_git_environment
from tests.test_spec_standard import FILES, ROW_CLAUSES, FM_HEADER, RESEARCH, _clean_plan, _fm_row

NARRATIVE = """# CONN-DEMO — Demo connector

### User Story 1 - Read (Priority: P1)

1. **Given** a spec, **When** the gate runs, **Then** it passes.

### Edge Cases

- A missing section.

- **FR-001**: The gate passes. Rows: `CONN-DEMO-R001`.
- **SC-001**: One run. Rows: `CONN-DEMO-R001`.
"""

ASSUMPTIONS = "\n## Assumptions\n\n- None.\n"

OVERLAP = """## Overlap check

- Considered: every fleet connector serving this record domain.
- None fits: no existing connector serves these record classes.
"""


def _cq(number: int, uql: str = "- UQL: match on the join key and return the records.") -> str:
    """One competency question block; an empty `uql` drops the UQL line."""
    lines = [
        f"### CQ-{number} — Which records join on the shared identity?",
        "",
        "- Join keys: the shared identity and the time window.",
        "- OWL: the property joins the connector class to a declared core class.",
        "- SHACL: the shape bounds the join to one record per identity.",
    ]
    if uql:
        lines.append(uql)
    return "\n".join(lines) + "\n"


def _section(count: int = 3, *, drop_uql: int | None = None) -> str:
    """The section with `count` questions; `drop_uql` names the question whose UQL line is missing."""
    body = "".join(
        _cq(k, uql="" if k == drop_uql else "- UQL: match on the join key and return the records.")
        for k in range(1, count + 1)
    )
    return "## Cross-connector use cases\n\n" + body + "\n"


def _connector(root: Path, section: str | None = None) -> Path:
    pkg = "demo_connector"
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "demo-connector"\n\n[project.entry-points."scion_sdk.connector"]\ndemo-connector = "{pkg}:connector"\n',
        encoding="utf-8",
    )
    d = root / "specs" / "demo-connector"
    d.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        (d / f).write_text('{"spec_id": "x"}\n' if f.endswith(".json") else "x\n")
    body = NARRATIVE + OVERLAP + (section or "") + ASSUMPTIONS
    (d / "spec.md").write_text(body)
    (d / "requirements.md").write_text(
        f"| `CONN-DEMO-R001` | req {ROW_CLAUSES} Caller chain: a to b. Shape: edit b. Depends: none. "
        f"| `tests/t.py::test_a` |\n"
    )
    (d / "tasks.md").write_text("- [ ] T001 CONN-DEMO-R001 do it\n")
    (d / "test-spec.md").write_text(
        f"| T-001 | CONN-DEMO-R001 | Unit | x | y |\n\n## Failure modes\n\n{FM_HEADER}{_fm_row('CONN-DEMO-R001')}"
    )
    (d / "research.md").write_text(RESEARCH.format(id="CONN-DEMO"))
    (d / "plan.md").write_text(_clean_plan())
    (d / "checklists").mkdir(exist_ok=True)
    (d / "checklists" / "requirements.md").write_text("- [x] done\n")
    (root / "specs" / "README.md").write_text("- [x](demo-connector/spec.md)\n")
    constitution = root / ".specify" / "memory" / "constitution.md"
    constitution.parent.mkdir(parents=True, exist_ok=True)
    constitution.write_text("# Constitution\n")
    return d


@pytest.fixture
def root(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], env=fixture_git_environment(), check=True)
    return tmp_path


def _stage(root: Path, *paths: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), "add", "--", *(paths or ("pyproject.toml", "specs", ".specify"))],
        env=fixture_git_environment(),
        check=True,
    )


def _run(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = main(["--root", str(root)])
    out = capsys.readouterr().out
    kept = [ln for ln in out.splitlines(keepends=True) if "READY-" not in ln and not ln.startswith("spec-readiness:")]
    return code, "".join(kept)


# spec: PIPE-CONNSPEC-R193
@pytest.mark.spec("PIPE-CONNSPEC-R193")
def test_a_connector_spec_without_the_section_is_refused(root, capsys):
    _connector(root, section=None)
    _stage(root)
    code, out = _run(root, capsys)
    assert code == 1
    assert "connector use cases: spec.md holds no '## Cross-connector use cases' section" in out


# spec: PIPE-CONNSPEC-R193
@pytest.mark.spec("PIPE-CONNSPEC-R193")
def test_three_complete_questions_pass(root, capsys):
    _connector(root, section=_section())
    _stage(root)
    code, out = _run(root, capsys)
    assert code == 0, out
    assert "connector use cases" not in out


# spec: PIPE-CONNSPEC-R193
@pytest.mark.spec("PIPE-CONNSPEC-R193")
def test_a_missing_element_or_short_section_is_refused(root, capsys):
    _connector(root, section=_section(count=2, drop_uql=2))
    _stage(root)
    code, out = _run(root, capsys)
    assert code == 1
    assert "holds 2 competency question(s); at least 3 are required" in out
    assert "CQ-2 holds no non-empty '- UQL:' line" in out


# spec: PIPE-CONNSPEC-R193
@pytest.mark.spec("PIPE-CONNSPEC-R193")
def test_an_untouched_spec_is_advisory_and_a_plain_repo_is_unchecked(root, capsys):
    _connector(root, section=None)
    code, out = _run(root, capsys)
    assert code == 0
    assert "ADV spec-standard: specs/demo-connector: connector use cases: spec.md holds no" in out
    (root / "pyproject.toml").unlink()
    _stage(root, "specs", ".specify")
    code, out = _run(root, capsys)
    assert code == 0
    assert "connector use cases" not in out


# spec: PIPE-CONNSPEC-R193
@pytest.mark.spec("PIPE-CONNSPEC-R193")
def test_is_connector_repo_reads_the_entry_point_declaration(root):
    assert connector_use_cases.is_connector_repo(root) is False
    _connector(root, section=_section())
    assert connector_use_cases.is_connector_repo(root) is True
    (root / "pyproject.toml").write_text('[project]\nname = "x"\n')
    assert connector_use_cases.is_connector_repo(root) is False
    (root / "pyproject.toml").write_text("not toml [[[")
    assert connector_use_cases.is_connector_repo(root) is False
