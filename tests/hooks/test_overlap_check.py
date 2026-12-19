"""The spec-standard gate refuses a connector spec without an Overlap check section."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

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


def _use_cases() -> str:
    """The complete cross-connector use cases section the sibling check requires."""
    body = "".join(
        f"### CQ-{number} — Which records join on the shared identity?\n\n"
        "- Join keys: the shared identity and the time window.\n"
        "- OWL: the property joins the connector class to a declared core class.\n"
        "- SHACL: the shape bounds the join to one record per identity.\n"
        "- UQL: match on the join key and return the records.\n\n"
        for number in range(1, 4)
    )
    return "## Cross-connector use cases\n\n" + body + "\n"


def _overlap() -> str:
    """The completed overlap check: the connectors considered and why none fits."""
    return (
        "## Overlap check\n\n"
        "- Considered: every fleet connector serving this record domain.\n"
        "- None fits: no existing connector serves these record classes.\n"
    )


def _connector(root: Path, overlap: str | None = None) -> Path:
    pkg = "demo_connector"
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "demo-connector"\n\n[project.entry-points."scion_sdk.connector"]\ndemo-connector = "{pkg}:connector"\n',
        encoding="utf-8",
    )
    d = root / "specs" / "demo-connector"
    d.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        (d / f).write_text('{"spec_id": "x"}\n' if f.endswith(".json") else "x\n")
    body = NARRATIVE + _use_cases() + (overlap or "") + ASSUMPTIONS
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


# spec: PIPE-CONNSPEC-R199
@pytest.mark.spec("PIPE-CONNSPEC-R199")
def test_a_connector_spec_without_the_overlap_check_is_refused(root, capsys):
    _connector(root)
    _stage(root)
    code, out = _run(root, capsys)
    assert code == 1 and "overlap check: spec.md holds no '## Overlap check' section" in out


# spec: PIPE-CONNSPEC-R199
@pytest.mark.spec("PIPE-CONNSPEC-R199")
def test_a_completed_overlap_check_passes(root, capsys):
    _connector(root, overlap=_overlap())
    _stage(root)
    code, out = _run(root, capsys)
    assert code == 0 and "overlap check" not in out
