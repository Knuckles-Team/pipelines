"""spec-standard passes a clean spec and fires once per check kind."""

from __future__ import annotations

from tests.git_fixture_environment import fixture_git_environment

import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.specs.standard import main

FILES = (
    "spec.md",
    "plan.md",
    "requirements.md",
    "tasks.md",
    "test-spec.md",
    "status.json",
)

#: The readiness clauses every fixture row carries (PIPE-READINESS-R002): a staged spec is new,
#: so the gate blocks every finding of the directory unless the fixture is thick.
ROW_CLAUSES = "Trigger: When the gate runs. Outcome: the gate passes. Refuses: none."

FM_HEADER = (
    "| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure "
    "| Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |\n"
    "|---|---|---|---|---|---|---|---|---|\n"
)


def _fm_row(row_id: str) -> str:
    """One failure-mode matrix row for a fixture row: every cell is an n/a with its reason."""
    return f"| `{row_id}` | " + " | ".join(["n/a: a test row"] * 8) + " |\n"


RESEARCH = """# {id} — Research

## Grounding

- The gate under test is `pipelines_hooks/specs/standard.py:1`.

## Assumptions

- The fixture is a self-contained temporary repository.

## Gap sweep

- crud: n/a: the fixture moves no data.
- consumers: n/a: the fixture has no consumers.
- config: n/a: the fixture holds no configuration.
- docs: n/a: the fixture is a test fixture.
- observability: n/a: the fixture has no runtime.
- security-privacy: n/a: the fixture holds no secrets.
- performance: n/a: the fixture has no performance path.
- deploy: n/a: the fixture is never deployed.
- non-goals: n/a: the fixture proves one gate.

## Contradictions

- same-repo: none found.
- cross-repo-index: none found.
- constitution: none found.
- ecosystem-boundaries: none found.

## Alternatives

No alternative was considered: the fixture mirrors the standard's own template.

## Review

Author: the spec author.
Reviewer: an independent reviewer agent.
"""


NARRATIVE = """# {id} — Title

### User Story 1 - Read (Priority: P1)

1. **Given** a spec, **When** the gate runs, **Then** it passes.

### Edge Cases

- A missing file.

- **FR-001**: The gate passes. Rows: `{id}-R001`.
- **SC-001**: One run. Rows: `{id}-R001`.

## Assumptions

- None.
"""


PLAN = (
    "# FOO — Plan\n\n## Summary\n\n## Technical Context\n\n"
    + "".join(
        f"- **{f}**: x\n"
        for f in (
            "Language/Version",
            "Primary Dependencies",
            "Storage",
            "Testing",
            "Target Platform",
            "Project Type",
            "Performance Goals",
            "Constraints",
            "Scale/Scope",
        )
    )
    + "\n"
    + "".join(
        f"## {s}\n\nx\n\n"
        for s in (
            "Constitution Check",
            "Project Structure",
            "Phase 0: Research",
            "Phase 1: Design",
            "Phase 2: Task approach",
            "Complexity Tracking",
            "Build contract",
            "Production caller chain",
            "Cross-repo seams",
        )
    )
)


def _clean_plan() -> str:
    """The plan with no unknowns and no seams, so no optional artifact is required."""
    design = "".join(
        f"- **{n}.** none, with its reason.\n"
        for n in (
            "Owner",
            "Cohesion",
            "Dependency direction",
            "Interface depth",
            "Special cases",
            "State",
            "Environment",
        )
    )
    return (
        PLAN.replace("## Phase 0: Research\n\nx", "## Phase 0: Research\n\nno unknowns")
        .replace("## Phase 1: Design\n\nx", f"## Phase 1: Design\n\n{design}")
        .replace("## Cross-repo seams\n\nx", "## Cross-repo seams\n\nnone")
    )


def _stage(root: Path, *names: str) -> None:
    subprocess.run(["git", "-C", str(root), "add", "--", *names], env=fixture_git_environment(), check=True)


def _spec(root: Path, name: str = "foo", spec_id: str = "FOO") -> Path:
    d = root / "specs" / name
    d.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        (d / f).write_text(f'{{"spec_id": "{spec_id}"}}\n' if f.endswith(".json") else "x\n")
    (d / "spec.md").write_text(NARRATIVE.format(id=spec_id))
    (d / "requirements.md").write_text(
        f"| `{spec_id}-R001` | req {ROW_CLAUSES} Caller chain: a to b. Shape: edit b. Depends: none. "
        f"| `tests/t.py::test_a` |\n"
    )
    (d / "tasks.md").write_text(f"- [ ] T001 {spec_id}-R001 do it\n")
    (d / "test-spec.md").write_text(
        f"| T-001 | {spec_id}-R001 | Unit | x | y |\n\n## Failure modes\n\n{FM_HEADER}{_fm_row(f'{spec_id}-R001')}"
    )
    (d / "research.md").write_text(RESEARCH.format(id=spec_id))
    (d / "plan.md").write_text(_clean_plan())
    (d / "checklists").mkdir(exist_ok=True)
    (d / "checklists" / "requirements.md").write_text("- [x] done\n")
    (root / "specs" / "README.md").write_text(f"- [x]({name}/spec.md)\n")
    constitution = root / ".specify" / "memory" / "constitution.md"
    constitution.parent.mkdir(parents=True, exist_ok=True)
    constitution.write_text("# Constitution\n")
    return d


@pytest.fixture
def root(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], env=fixture_git_environment(), check=True)
    return tmp_path


def _run(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = main(["--root", str(root)])
    out = capsys.readouterr().out
    # Readiness output (PIPE-READINESS) has its own tests in test_spec_readiness.py.
    kept = [ln for ln in out.splitlines(keepends=True) if "READY-" not in ln and not ln.startswith("spec-readiness:")]
    return code, "".join(kept)


def test_clean(root, capsys):
    _spec(root)
    assert _run(root, capsys) == (0, "spec-standard: clean (1 spec(s) checked)\n")


def test_file_set(root, capsys):
    d = _spec(root)
    (d / "plan.md").unlink()
    (d / "design.md").write_text("x")
    code, out = _run(root, capsys)
    assert code == 1
    assert "missing required file plan.md" in out and "forbidden file design.md" in out


def test_title(root, capsys):
    d = _spec(root)
    (d / "spec.md").write_text("# FOO - Title\n")
    assert "line 1 must match" in _run(root, capsys)[1]


def test_id_suffix_and_rows(root, capsys):
    d = _spec(root, "foo", "FOO-001")
    (d / "requirements.md").write_text("| `BAR-R001` | req |\n")
    out = _run(root, capsys)[1]
    assert "numeric suffix" in out and "does not start with FOO-001-R" in out


def test_names(root, capsys):
    _spec(root, "foo-audit", "FOO-FIX")
    out = _run(root, capsys)[1]
    assert "directory name contains forbidden word 'audit'" in out
    assert "spec ID contains forbidden word 'fix'" in out


def test_index(root, capsys):
    _spec(root)
    (root / "specs" / "README.md").write_text("nothing\n")
    assert "not listed in specs/README.md" in _run(root, capsys)[1]


@pytest.mark.parametrize("bad", ["DS-01", "FOO-01", "FOO-R01", "FOO-R0001", "foo-R001", "FOO-R001.", "FOO-001"])
def test_nonstandard_row_id_is_a_finding(root, capsys, bad):
    req = _spec(root) / "requirements.md"
    req.write_text(req.read_text() + f"| `{bad}` | A nonconforming row ID. |\n")
    code, out = _run(root, capsys)
    assert code == 1
    assert f"row {bad} does not match <PREFIX>-R<nnn>[.n]" in out


def test_child_and_nested_prefix_row_ids_pass(root, capsys):
    req = _spec(root) / "requirements.md"
    req.write_text(req.read_text() + "| `FOO-R001.2` | child |\n| `FOO-R002.1.3` | grandchild |\n")
    assert _run(root, capsys)[0] == 0


@pytest.mark.parametrize(
    "title, expected",
    [
        ("**RETIRED: replaced by FOO-R001.**", 0),
        ("Active row; RETIRED is discussed only.", 1),
        ("**Active row.** RETIRED: replaced by FOO-R001.", 1),
    ],
)
def test_moved_retired_identity_uses_shared_status_parser(root, capsys, title, expected):
    # spec: PIPE-CONNSPEC-R006
    req = _spec(root) / "requirements.md"
    req.write_text(req.read_text() + f"| `OLD-R001` | {title} | preserved |\n")
    assert _run(root, capsys)[0] == expected


def test_retired_duplicate_does_not_hide_active_wrong_prefix(root, capsys):
    # spec: PIPE-CONNSPEC-R006
    req = _spec(root) / "requirements.md"
    req.write_text(
        req.read_text() + "| `OLD-R001` | **RETIRED: replaced by FOO-R001.** | |\n"
        "| `OLD-R001` | **Active duplicate.** | |\n"
    )
    assert main(["--root", str(root), "--tombstones"]) == 1


def test_tombstone_row_is_a_finding(root, capsys):
    req = _spec(root) / "requirements.md"
    req.write_text(req.read_text() + "| `FOO-R002` | RETIRED: replaced by BAR-R001 |\n")
    out = _run(root, capsys)[1]
    assert "requirements.md row FOO-R002 is a tombstone for a moved row; delete it" in out


def test_tombstone_row_is_advisory_by_default(root, capsys):
    req = _spec(root) / "requirements.md"
    req.write_text(req.read_text() + "| `FOO-R002` | RETIRED: replaced by BAR-R001 |\n")
    code, out = _run(root, capsys)
    assert code == 0 and "ADV spec-standard:" in out


def test_optional_artifacts_are_accepted(root, capsys):
    # spec: PIPE-GATES-R022
    d = _spec(root)
    for name in ("research.md", "data-model.md", "quickstart.md"):
        (d / name).write_text("x\n")
    (d / "contracts").mkdir()
    (d / "contracts" / "a.md").write_text("x\n")
    code, out = _run(root, capsys)
    assert code == 0 and "must be a" not in out


def test_optional_artifact_of_the_wrong_kind_is_a_finding(root, capsys):
    # spec: PIPE-GATES-R022
    d = _spec(root)
    (d / "contracts").write_text("x\n")
    (d / "research.md").unlink()
    (d / "research.md").mkdir()
    code, out = _run(root, capsys)
    assert code == 1 and "contracts/ must be a directory" in out and "research.md must be a file" in out


@pytest.mark.parametrize("name", ["design.md", "architecture.md", "coverage.md", "cross-repo.md"])
def test_forbidden_files_stay_forbidden(root, capsys, name):
    # spec: PIPE-GATES-R022
    (_spec(root) / name).write_text("x\n")
    code, out = _run(root, capsys)
    assert code == 1 and f"forbidden file {name}" in out


def test_missing_constitution_is_advisory(root, capsys):
    # spec: PIPE-GATES-R023
    _spec(root)
    (root / ".specify" / "memory" / "constitution.md").unlink()
    code, out = _run(root, capsys)
    assert code == 0 and "ADV spec-standard: .specify/memory/constitution.md is missing" in out


def test_constitution_present_is_clean(root, capsys):
    # spec: PIPE-GATES-R023
    _spec(root)
    assert _run(root, capsys) == (0, "spec-standard: clean (1 spec(s) checked)\n")


def test_narrative_sections_fail_for_a_touched_spec(root, capsys):
    # spec: PIPE-GATES-R024
    d = _spec(root)
    (d / "spec.md").write_text("# FOO — Title\n\nNo sections.\n")
    _stage(root, "specs/foo/spec.md")
    code, out = _run(root, capsys)
    assert code == 1
    for part in ("User Story N", "Given/When/Then", "'Edge Cases'", "'Assumptions'"):
        assert part in out
    assert not [line for line in out.splitlines() if "specs/foo: spec.md" in line and "advisory" in line]


def test_narrative_sections_are_advisory_for_an_untouched_spec(root, capsys):
    # spec: PIPE-GATES-R024
    d = _spec(root)
    (d / "spec.md").write_text("# FOO — Title\n\nNo sections.\n")
    code, out = _run(root, capsys)
    assert code == 0
    assert "ADV spec-standard: specs/foo: spec.md has no 'Assumptions' section (advisory: spec not touched)" in out


def test_label_must_name_existing_rows(root, capsys):
    # spec: PIPE-GATES-R024
    d = _spec(root)
    text = (d / "spec.md").read_text()
    (d / "spec.md").write_text(text + "- **FR-002**: No rows.\n- **FR-003**: Bad row. Rows: `FOO-R009`.\n")
    _stage(root, "specs/foo/spec.md")
    code, out = _run(root, capsys)
    assert code == 1 and "FR-002 names no -R row" in out and "names FOO-R009, which requirements.md lacks" in out


def test_complete_narrative_is_clean(root, capsys):
    # spec: PIPE-GATES-R024
    _spec(root)
    _stage(root, "specs/foo/spec.md")
    assert _run(root, capsys) == (0, "spec-standard: clean (1 spec(s) checked)\n")


def test_clarification_marker_is_a_finding(root, capsys):
    # spec: PIPE-GATES-R025
    d = _spec(root)
    (d / "spec.md").write_text((d / "spec.md").read_text() + "\n[NEEDS CLARIFICATION: which store?]\n")
    code, out = _run(root, capsys)
    assert code == 1 and "spec.md:" in out and "open [NEEDS CLARIFICATION: ...] marker" in out
    (d / "spec.md").write_text(NARRATIVE.format(id="FOO"))
    (d / "requirements.md").write_text("| `FOO-R001` | req [NEEDS CLARIFICATION: scope] |\n")
    assert "requirements.md:1 holds an open" in _run(root, capsys)[1]


def test_marker_in_code_is_ignored(root, capsys):
    # spec: PIPE-GATES-R025
    d = _spec(root)
    (d / "spec.md").write_text(
        (d / "spec.md").read_text()
        + "\nWrite `[NEEDS CLARIFICATION: q]` in prose.\n\n```\n[NEEDS CLARIFICATION: q]\n```\n"
    )
    assert _run(root, capsys)[0] == 0


def _tasks(root: Path, body: str) -> None:
    (root / "specs" / "foo" / "tasks.md").write_text(body)


def test_numbered_task_line_is_clean(root, capsys):
    # spec: PIPE-GATES-R026
    _spec(root)
    _tasks(
        root, "- [ ] T001 [P] [US1] FOO-R001 Do it.\n- [x] T002 FOO-R001 Do more.\n- [ ] T003 [US2] FOO-R001 Next.\n"
    )
    _stage(root, "specs/foo/tasks.md")
    assert _run(root, capsys) == (0, "spec-standard: clean (1 spec(s) checked)\n")


def test_task_line_needs_a_row_id(root, capsys):
    # spec: PIPE-GATES-R026
    _spec(root)
    _tasks(root, "- [ ] T001 Do it without a row.\n- [ ] Free text.\n")
    _stage(root, "specs/foo/tasks.md")
    code, out = _run(root, capsys)
    assert code == 1 and out.count("must read '- [ ] T001") == 2


def test_task_line_with_unknown_row_is_a_finding(root, capsys):
    # spec: PIPE-GATES-R026
    _spec(root)
    _tasks(root, "- [ ] T001 FOO-R009 Do it.\n")
    _stage(root, "specs/foo/tasks.md")
    code, out = _run(root, capsys)
    assert code == 1 and "names FOO-R009, which requirements.md lacks" in out


def test_task_lines_are_advisory_for_an_untouched_spec(root, capsys):
    # spec: PIPE-GATES-R026
    _spec(root)
    _tasks(root, "- [ ] Free text.\n")
    code, out = _run(root, capsys)
    assert (
        code == 0
        and "ADV spec-standard: specs/foo: tasks.md:1 must read" in out
        and "(advisory: spec not touched)" in out
    )


def test_status_header_is_a_finding(root, capsys):
    # spec: PIPE-GATES-R027
    d = _spec(root)
    (d / "plan.md").write_text("# FOO — Plan\n\n**Status**: Draft\n")
    code, out = _run(root, capsys)
    assert code == 0 and "plan.md:3 writes a Status line" in out and "ADV" in out
    _stage(root, "specs/foo/plan.md")
    code, out = _run(root, capsys)
    assert code == 1 and "ADV spec-standard: specs/foo: plan.md:3" not in out


def test_a_change_against_the_base_revision_counts_as_touched(root, capsys):
    # spec: PIPE-GATES-R024
    d = _spec(root)
    env = fixture_git_environment()
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "add", "--", "."], env=env, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "base"], env=env, check=True)
    (d / "spec.md").write_text("# FOO — Title\n\nNo sections.\n")
    assert main(["--root", str(root), "--base", "HEAD"]) == 1
    capsys.readouterr()
    assert main(["--root", str(root)]) == 0


def _touch(root, d, name, text):
    (d / name).write_text(text)
    _stage(root, f"specs/{d.name}/{name}", f"specs/{d.name}/requirements.md")


def test_complete_plan_is_clean(root, capsys):
    # spec: PIPE-GATES-R028
    d = _spec(root)
    _touch(root, d, "plan.md", _clean_plan())
    assert _run(root, capsys)[0] == 0


def test_plan_sections_fail_for_a_touched_spec(root, capsys):
    # spec: PIPE-GATES-R028
    d = _spec(root)
    _touch(root, d, "plan.md", "# FOO — Plan\n\n## Summary\n\n## Technical Context\n\n- **Testing**: x\n")
    code, out = _run(root, capsys)
    assert code == 1
    for part in (
        "Constitution Check",
        "Complexity Tracking",
        "Build contract",
        "Cross-repo seams",
        "Primary Dependencies",
    ):
        assert part in out


def test_plan_sections_are_advisory_for_an_untouched_spec(root, capsys):
    # spec: PIPE-GATES-R028
    d = _spec(root)
    (d / "plan.md").write_text("# FOO — Plan\n")
    _stage(root, "specs/README.md")
    code, out = _run(root, capsys)
    assert code == 0
    assert "ADV" in out and "Constitution Check" in out


def test_analysis_row_without_task_fails_when_touched(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _touch(root, d, "tasks.md", "No tasks.\n")
    code, out = _run(root, capsys)
    assert code == 1 and "no task line for FOO-R001" in out


def test_analysis_task_naming_no_row(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _touch(root, d, "tasks.md", "- [ ] T001 FOO-R001 ok\n- [ ] nonsense FOO-R009\n")
    code, out = _run(root, capsys)
    assert code == 1 and "names FOO-R009" in out


def test_analysis_row_without_test(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _touch(root, d, "test-spec.md", "nothing\n")
    code, out = _run(root, capsys)
    assert code == 1 and "FOO-R001 has no bound test" in out


def test_analysis_test_by_label_is_enough(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _touch(
        root,
        d,
        "test-spec.md",
        "| T-001 | FR-001 | Unit | x | y |\n\n"
        "## Row test entries\n\n"
        "- `FOO-R001`: `tests/t.py::test_a` observes the bound test.\n\n"
        f"## Failure modes\n\n{FM_HEADER}{_fm_row('FOO-R001')}",
    )
    assert _run(root, capsys)[0] == 0


def test_analysis_orphan_label(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _touch(root, d, "test-spec.md", "| T-001 | FOO-R001 FR-007 | Unit | x | y |\n")
    code, out = _run(root, capsys)
    assert code == 1 and "cites FR-007" in out


def test_analysis_marker_in_design_files(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _touch(root, d, "plan.md", PLAN + "\n[NEEDS CLARIFICATION: which store?]\n")
    code, out = _run(root, capsys)
    assert code == 1 and "plan.md" in out and "NEEDS CLARIFICATION" in out


def test_analysis_rollup_parent_is_covered_by_children(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    (d / "requirements.md").write_text(
        "| `FOO-R001` | parent |\n"
        f"| `FOO-R001.1` | child {ROW_CLAUSES} Caller chain: a. Shape: b. Depends: none. | `t.py::test_a` |\n"
    )
    _touch(root, d, "tasks.md", "- [ ] T001 FOO-R001.1 do\n")
    _touch(
        root,
        d,
        "test-spec.md",
        f"| T-001 | FOO-R001.1 | Unit | x | y |\n\n## Failure modes\n\n{FM_HEADER}{_fm_row('FOO-R001.1')}",
    )
    assert _run(root, capsys)[0] == 0


def test_analysis_is_advisory_for_an_untouched_spec(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    (d / "tasks.md").write_text("No tasks.\n")
    _stage(root, "specs/README.md")
    code, out = _run(root, capsys)
    assert code == 0 and "ADV" in out and "no task line" in out


def test_unchecked_checklist_item_is_a_finding(root, capsys):
    # spec: PIPE-GATES-R030
    d = _spec(root)
    _touch(root, d, "checklists/requirements.md", "- [x] a\n- [ ] b\n")
    code, out = _run(root, capsys)
    assert code == 1 and "unchecked item" in out


def test_checked_checklist_is_clean(root, capsys):
    # spec: PIPE-GATES-R030
    d = _spec(root)
    _touch(root, d, "checklists/requirements.md", "- [x] a\n")
    assert _run(root, capsys)[0] == 0


def test_work_that_landed_on_main_after_the_fork_is_not_touched(root, capsys):
    # spec: PIPE-GATES-R029
    d = _spec(root)
    _stage(root, "specs", ".specify")
    env = fixture_git_environment()
    for who in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{who}_NAME"] = "test"
        env[f"GIT_{who}_EMAIL"] = "test@example.invalid"
    run = lambda *a: subprocess.run(["git", "-C", str(root), *a], env=env, check=True, capture_output=True)  # noqa: E731
    run("commit", "-q", "-m", "base")
    run("branch", "-M", "main")
    run("update-ref", "refs/remotes/origin/main", "HEAD")
    run("switch", "-q", "-c", "work")
    run("switch", "-q", "main")
    (d / "tasks.md").write_text("No tasks.\n")
    run("commit", "-qam", "main moves on")
    run("update-ref", "refs/remotes/origin/main", "HEAD")
    run("switch", "-q", "work")
    code, out = _run(root, capsys)
    assert code == 0 and "No tasks" not in out and "tasks.md has no task line" not in out


def test_the_standard_requires_a_pre_untangled_design():
    # spec: PIPE-GATES-R090
    text = (Path(__file__).resolve().parent.parent / "reference" / "spec-standard.md").read_text()
    body = text.split("## Pre-untangled design", 1)[1].split("\n## ", 1)[0].lower()
    for item in (
        "owner",
        "cohesion",
        "dependency direction",
        "interface depth",
        "special cases",
        "state machine",
        "environment",
        "two current call sites by file",
        "coupling",
        "environment-config-only",
    ):
        assert item in body, item


def test_the_standard_keeps_secret_bearing_data_out_of_rows_and_responses():
    # spec: PIPE-GATES-R097
    text = (Path(__file__).resolve().parent.parent / "reference" / "spec-standard.md").read_text()
    body = text.split("## Secret-bearing data", 1)[1].split("\n## ", 1)[0]
    for item in (
        "Article XX",
        "redacts them by default",
        "returns the secret once",
        "`x-secret-bearing`",
        "`secret-fields`",
    ):
        assert item in body, item


def _rows(root: Path, name: str, spec_id: str, *rows: str) -> None:
    d = root / "specs" / name
    (d / "requirements.md").write_text(
        "".join(
            f"| `{spec_id}-{r}` | req Caller chain: a to b. Shape: edit b. {dep} | `tests/t.py::test_a` |\n"
            for r, dep in rows
        )
    )


def test_depends_ids_that_resolve_are_clean(root, capsys):
    # spec: PIPE-GATES-R102
    d = _spec(root)
    _rows(
        root,
        "foo",
        "FOO",
        ("R001", "Depends: none."),
        ("R002", "Depends: FOO-R001."),
        ("R003", "Depends: `R001`, `R002`."),
    )
    (d / "tasks.md").write_text("".join(f"- [ ] T00{i} FOO-R00{i} do it\n" for i in (1, 2, 3)))
    code, out = _run(root, capsys)
    assert code == 0 and "Depends" not in out


def test_depends_id_that_names_no_row_is_an_error(root, capsys):
    # spec: PIPE-GATES-R102
    _spec(root)
    _rows(root, "foo", "FOO", ("R001", "Depends: FOO-R009."))
    code, out = _run(root, capsys)
    assert code == 1
    assert "FOO-R001 depends on FOO-R009, which no row defines" in out


def test_depends_id_of_another_repository_is_checked_against_the_index(root, capsys, monkeypatch):
    # spec: PIPE-GATES-R102
    # The gate workflow exports a real index; this case starts with none.
    monkeypatch.delenv("PIPELINES_SPEC_ID_INDEX", raising=False)
    _spec(root)
    _rows(root, "foo", "FOO", ("R001", "Depends: BAR-R017."))
    assert _run(root, capsys)[0] == 0
    index = root / "index.json"
    index.write_text('{"repos": {"bar": ["BAR-R018"]}}')
    monkeypatch.setenv("PIPELINES_SPEC_ID_INDEX", str(index))
    code, out = _run(root, capsys)
    assert code == 1 and "FOO-R001 depends on BAR-R017, which no row defines" in out


def test_dependency_cycle_is_an_error(root, capsys):
    # spec: PIPE-GATES-R102
    _spec(root)
    _rows(
        root,
        "foo",
        "FOO",
        ("R001", "Depends: FOO-R002."),
        ("R002", "Depends: FOO-R003."),
        ("R003", "Depends: FOO-R001."),
    )
    code, out = _run(root, capsys)
    assert code == 1
    assert "dependency cycle: FOO-R001 -> FOO-R002 -> FOO-R003 -> FOO-R001" in out


def test_row_without_a_depends_line_is_a_warning_before_the_cutover(root, capsys):
    # spec: PIPE-GATES-R102
    _spec(root)
    _rows(root, "foo", "FOO", ("R001", ""))
    code, out = _run(root, capsys)
    assert code == 0
    assert "ADV spec-standard: specs/foo: 1 row(s) have no 'Depends:' line (FOO-R001)" in out


def test_row_without_a_depends_line_is_an_error_after_the_cutover():
    # spec: PIPE-GATES-R102
    from datetime import date

    from pipelines_hooks.specs.dependencies import REQUIRED_FROM, check_dependencies

    text = "| `FOO-R001` | req Depends: none. | t |\n| `FOO-R002` | req | t |\n"
    found = check_dependencies({"foo": text}, today=REQUIRED_FROM)
    assert found == [("foo", "FOO-R002 has no 'Depends:' line; list prerequisite row IDs or 'Depends: none'")]
    assert all("warning" in m for _, m in check_dependencies({"foo": text}, today=date(2026, 11, 12)))


def test_an_older_depends_spelling_is_not_read():
    # spec: PIPE-GATES-R102
    from pipelines_hooks.specs.dependencies import check_dependencies
    from pipelines_hooks.specs.requirements_doc import parse_rows

    for spelling in ("Depends on:", "Depends-on:", "Depends on"):
        text = f"| `FOO-R001` | req {spelling} FOO-R009. | t |\n"
        assert parse_rows(text)[0].depends_on == ()
        assert [m for _, m in check_dependencies({"foo": text})] == [
            "1 row(s) have no 'Depends:' line (FOO-R001) (warning: error from 2027-01-01)"
        ]


def test_the_standard_and_the_constitution_require_a_depends_clause():
    # spec: PIPE-GATES-R102
    root = Path(__file__).resolve().parent.parent
    body = (root / "reference" / "spec-standard.md").read_text().split("## Row dependencies", 1)[1].split("\n## ", 1)[0]
    for item in ("Depends: none", "its own row first", "not a dependency", "research.md", "cycle", "2027-01-01"):
        assert item in body, item
    constitution = (root / ".specify" / "memory" / "constitution.md").read_text()
    assert "`Depends: none`" in constitution and "gets its own row first" in constitution


def _committed_spec_with_old_findings(root):
    """A spec whose two rows both lack a Shape sentence, committed as the base revision."""
    d = _spec(root)
    row = f"| `FOO-R00{{n}}` | req {ROW_CLAUSES} Caller chain: a to b. Depends on: none. | `tests/t.py::test_a` |\n"
    (d / "requirements.md").write_text(row.format(n=1) + row.format(n=2))
    (d / "tasks.md").write_text("- [ ] T001 FOO-R001 do it\n- [ ] T002 FOO-R002 do it\n")
    (d / "test-spec.md").write_text(
        "| T-001 | FOO-R001 | Unit | x | y |\n| T-002 | FOO-R002 | Unit | x | y |\n\n## Failure modes\n\n"
        f"{FM_HEADER}{_fm_row('FOO-R001')}{_fm_row('FOO-R002')}"
    )
    env = fixture_git_environment()
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "add", "--", "."], env=env, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "base"], env=env, check=True)
    return d


def test_a_row_changed_only_in_its_depends_clause_keeps_its_old_findings_advisory(root, capsys):
    # spec: PIPE-GATES-R102
    d = _committed_spec_with_old_findings(root)
    text = (d / "requirements.md").read_text().replace("Depends on: none.", "Depends: none.")
    (d / "requirements.md").write_text(text)
    code = main(["--root", str(root), "--base", "HEAD"])
    out = capsys.readouterr().out
    assert code == 0
    assert "FOO-R001 behaviour row lacks a 'Shape:' sentence" in out and "ADV" in out


def test_a_row_changed_in_its_text_fails_on_its_findings_and_untouched_rows_stay_advisory(root, capsys):
    # spec: PIPE-GATES-R102
    d = _committed_spec_with_old_findings(root)
    text = (d / "requirements.md").read_text().replace("Depends on: none.", "Depends: none.")
    (d / "requirements.md").write_text(
        text.replace(
            "Trigger: When the gate runs.",
            "Trigger: When the row is read.",
            1,
        )
    )
    code = main(["--root", str(root), "--base", "HEAD"])
    out = capsys.readouterr().out
    assert code == 1
    failing = [line for line in out.splitlines() if "Shape" in line and not line.startswith("ADV")]
    assert len(failing) == 1 and "FOO-R001" in failing[0]
    assert any("FOO-R002" in line and line.startswith("ADV") for line in out.splitlines())


def test_a_clause_only_change_is_still_judged_on_the_new_clause(root, capsys):
    # spec: PIPE-GATES-R102
    d = _committed_spec_with_old_findings(root)
    text = (d / "requirements.md").read_text().replace("Depends on: none.", "Depends: FOO-R009.", 1)
    (d / "requirements.md").write_text(text)
    code = main(["--root", str(root), "--base", "HEAD"])
    out = capsys.readouterr().out
    assert code == 1 and "FOO-R001 depends on FOO-R009, which no row defines" in out


def test_an_alternative_or_malformed_prerequisite_fails_like_the_architecture_explorer():
    # spec: PIPE-GATES-R102.1
    from pipelines_hooks.specs.dependencies import check_dependencies

    text = (
        "| `FOO-R001` | **A.** Depends: none. | t |\n"
        "| `FOO-R002` | **B.** Depends: `FOO-R001`, and an engine row that exempts or resets the counter. | t |\n"
        "| `FOO-R003` | **C.** Depends: FOO-R001, `FOO-REPO-INGEST`. | t |\n"
        "| `FOO-R004` | **D.** Depends: FOO-R001 and FOO-R002. Shape: one or two files. | t |\n"
    )
    assert [m for _, m in check_dependencies({"foo": text})] == [
        "FOO-R002: ambiguous alternative requirement prerequisites; list each prerequisite row ID, all of them required",
        "FOO-R003: malformed requirement-like dependency token 'FOO-REPO-INGEST'; list each prerequisite row ID, "
        "all of them required",
    ]


def test_the_spec_gate_and_the_architecture_explorer_read_one_dependency_grammar():
    # spec: PIPE-GATES-R102.1
    from pipelines_hooks.specs import requirements_doc
    from scripts.architecture_explorer import story_sources

    body = " **B.** Depends: `FOO-R001` or `FOO-R003`. "
    with pytest.raises(requirements_doc.DependencyGap) as shared:
        requirements_doc.dependency_evidence(body, "FOO-R002")
    with pytest.raises(story_sources.SourceGap) as page:
        story_sources.dependency_evidence(body, "FOO-R002")
    assert str(page.value) == str(shared.value) == "FOO-R002: ambiguous alternative requirement prerequisites"
    assert story_sources.dependency_evidence(" Depends: FOO-R001. ", "FOO-R002")[0] == ["FOO-R001"]
