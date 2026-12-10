"""The spec generator writes what the spec gates accept, and the standard shows its real output (PIPE-READINESS-R006)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from pipelines_hooks.specs import decomposition, howto, plan_conformance, scaffold, standard
from pipelines_hooks.specs.templates_sync import vended_source
from tests.spec_dashboard_fixtures import run

PIPELINES = Path(__file__).resolve().parents[1]
STANDARD = PIPELINES / "reference" / "spec-standard.md"
REGISTRY = PIPELINES / "scripts" / "architecture_explorer" / "registry.json"
BLOCK_RE = re.compile(r"<!-- scaffold: ([^>]+?) -->\n```markdown\n(.*?)\n```", re.S)
MARKER_RE = re.compile(r"\[NEEDS CLARIFICATION:([^\]]*)\]")
EXAMPLE = ["widget-cache", "--id", "PIPE-WIDGETS", "--title", "Widget cache", "--component", "Gates"]
PART = ["--part", "pipelines.widgets", "--label", "Widgets"]


def _doc_blocks() -> dict[str, str]:
    return dict(BLOCK_RE.findall(STANDARD.read_text(encoding="utf-8")))


def _example_outputs() -> dict[str, str]:
    """The generator's output for the example the standard uses, keyed like the standard's blocks."""
    files = scaffold.new_family(
        "PIPE-WIDGETS", "Widget cache", "pipelines", "Gates", "pipelines.widgets", "Widgets", ""
    )
    added, child, _ = scaffold.add_row(files["requirements.md"], "R001")
    return {
        "new spec.md": files["spec.md"],
        "new requirements.md": files["requirements.md"],
        "add-row requirements.md": added,
        "add-row parent": added,
        "add-row test entry": scaffold.add_test_rows(files["test-spec.md"], child),
        "add-row matrix line": scaffold.add_test_rows(files["test-spec.md"], child),
        "add-row tasks.md": scaffold.add_task(files["tasks.md"], child),
    }


def test_the_standard_shows_the_generator_output() -> None:
    # spec: PIPE-READINESS-R006.4
    blocks, outputs = _doc_blocks(), _example_outputs()
    assert set(blocks) == set(outputs)
    for name, block in blocks.items():
        shown, made = block.splitlines(), outputs[name].splitlines()
        # Whole lines in order: a shortened or reworded line fails, a block may show a run of the output.
        assert any(made[i : i + len(shown)] == shown for i in range(len(made))), name


def _fill(family: Path, *, check: bool = True) -> None:
    """Replace every marker with a value of the kind it asks for, as an author would."""
    count = 0

    def value(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        if "path::name" in match.group(1):
            return f"tests/test_widgets.py::test_widget_{count}"
        if match.group(1).strip() == scaffold.COVER:
            return f"n/a: reason {count} holds"
        return f"text {count} at src/widgets.py:{count}"

    for path in family.rglob("*.md"):
        text = MARKER_RE.sub(value, path.read_text(encoding="utf-8"))
        if check and path.parent.name == "checklists":
            text = text.replace("- [ ]", "- [x]")
        path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A committed repository named like pipelines, with the vended templates and no spec yet."""
    root = tmp_path / "pipelines"
    (root / "specs").mkdir(parents=True)
    shutil.copytree(vended_source(), root / ".specify" / "templates")
    (root / ".specify" / "memory").mkdir()
    (root / ".specify" / "memory" / "constitution.md").write_text("# Constitution\n", encoding="utf-8")
    (root / "specs" / "README.md").write_text("# Specs\n\n| Spec | Requirement | Owner |\n|---|---|---|\n")
    run(root, "init", "-q", "-b", "main")
    run(root, "config", "user.name", "Fixture")
    run(root, "config", "user.email", "fixture@example.com")
    run(root, "remote", "add", "origin", "https://github.com/Knuckles-Team/pipelines.git")
    run(root, "add", "specs", ".specify")
    run(root, "commit", "-q", "-m", "base")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    monkeypatch.setattr(standard, "_explorer_registry", lambda _root: registry)
    monkeypatch.setattr(scaffold, "_registry", lambda _root: registry)
    monkeypatch.setattr(standard, "readiness_blocking", lambda: True)
    return root


def _gates(root: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, list[str]]:
    run(root, "add", "specs")
    capsys.readouterr()
    codes = [
        standard.main(["--root", str(root), "--base", "HEAD"]),
        plan_conformance.main(["--root", str(root), "--all"]),
        decomposition.main(["--root", str(root)]),
    ]
    failing = [
        line for line in capsys.readouterr().out.splitlines() if "widget-cache" in line and not line.startswith("ADV")
    ]
    return max(codes), failing


def test_a_filled_new_family_passes_the_spec_gates(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # spec: PIPE-READINESS-R006.1
    assert scaffold.main(["new", *EXAMPLE, *PART, "--root", str(repo)]) == 0
    spec = (repo / "specs" / "widget-cache" / "spec.md").read_text(encoding="utf-8")
    assert spec.count("\nComponent: ") == 1 and spec.count("\nPart: pipelines.widgets — Widgets") == 1
    assert "](widget-cache/spec.md)" in (repo / "specs" / "README.md").read_text(encoding="utf-8")
    _fill(repo / "specs" / "widget-cache")
    assert _gates(repo, capsys) == (0, [])


def test_added_rows_keep_the_rollup_and_pass_the_spec_gates(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # spec: PIPE-READINESS-R006.2
    scaffold.main(["new", *EXAMPLE, *PART, "--root", str(repo)])
    for parent in ("R001", "PIPE-WIDGETS-R001.1", "PIPE-WIDGETS"):
        assert scaffold.main(["add-row", "widget-cache", parent, "--root", str(repo)]) == 0
    rows = (repo / "specs" / "widget-cache" / "requirements.md").read_text(encoding="utf-8")
    assert "Depends: PIPE-WIDGETS-R001.1, PIPE-WIDGETS-R001.2." in rows
    assert "Depends: PIPE-WIDGETS-R001.1.1." in rows and "| `PIPE-WIDGETS-R002` |" in rows
    _fill(repo / "specs" / "widget-cache")
    assert _gates(repo, capsys) == (0, [])


def test_an_unfilled_family_fails_on_its_markers_and_names_the_fix(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-READINESS-R006.3
    scaffold.main(["new", *EXAMPLE, *PART, "--root", str(repo)])
    code, failing = _gates(repo, capsys)
    markers = [line for line in failing if line.startswith("spec-standard:") and "NEEDS CLARIFICATION" in line]
    assert code == 1 and markers
    assert all(howto.CHECK_COMMAND in line and line.endswith(howto.HOWTO_URL) for line in markers)
    _fill(repo / "specs" / "widget-cache", check=False)
    code, failing = _gates(repo, capsys)
    assert code == 1 and failing and all("has an unchecked item" in line for line in failing)


def test_a_leaf_parent_hands_its_prerequisites_to_its_first_child() -> None:
    # spec: PIPE-READINESS-R006.2
    leaf = scaffold.leaf_row("FOO-R001").replace("Depends: none.", "Depends: BAR-R007.")
    text, child, notes = scaffold.add_row(f"| ID | Requirement | Acceptance |\n|---|---|---|\n{leaf}\n", "R001")
    lines = text.splitlines()
    assert child == "FOO-R001.1" and notes
    assert "Depends: FOO-R001.1." in lines[2] and "Depends: BAR-R007." in lines[3]


def test_a_rollup_with_relative_children_gains_the_new_child() -> None:
    # spec: PIPE-READINESS-R006.2
    files = scaffold.new_family("FOO-X", "T", "foo", "C", "foo.x", "X", "")
    text = files["requirements.md"].replace("Depends: FOO-X-R001.1.", "Depends: .1.")
    out, child, notes = scaffold.add_row(text, "R001")
    assert child == "FOO-X-R001.2" and not notes and "Depends: .1, FOO-X-R001.2." in out
    out, child, _ = scaffold.add_row(out, "R001")
    assert child == "FOO-X-R001.3"


def test_the_grandchild_goes_after_the_last_descendant_and_an_unwritten_parent_loses_its_lines() -> None:
    # spec: PIPE-READINESS-R006.2
    files = scaffold.new_family("FOO-X", "T", "foo", "C", "foo.x", "X", "")
    text, child, notes = scaffold.add_row(files["requirements.md"], "FOO-X-R001.1")
    ids = re.findall(r"^\| `([^`]+)`", text, re.M)
    assert ids == ["FOO-X-R001", "FOO-X-R001.1", child] and "unwritten" in notes[0]


@pytest.mark.parametrize(
    ("part", "label", "wanted"),
    [
        (None, None, "pass --part"),
        ("Pipelines.X", "X", "dotted lowercase"),
        ("eg.query", "Q", "top-level part 'pipelines'"),
        ("pipelines.gates", "Other", "already labelled"),
        ("pipelines.new", None, "pass --label"),
    ],
)
def test_the_part_choice_says_what_to_pass(part: str | None, label: str | None, wanted: str) -> None:
    # spec: PIPE-READINESS-R006.1
    with pytest.raises(ValueError, match=wanted):
        scaffold.choose_part("pipelines", part, label, {"pipelines.gates": "Gates"})
    assert scaffold.choose_part("pipelines", "pipelines.gates", None, {"pipelines.gates": "Gates"}) == (
        "pipelines.gates",
        "Gates",
    )


@pytest.mark.parametrize(
    "finding",
    [
        "spec-standard: specs/x/spec.md:1: PART_MISSING the spec declares no Part: line",
        "spec-standard: specs/x: analyze: FOO-R001 has no bound test and no test-spec.md entry",
        "spec-standard: specs/x: READY-TEST-ENTRY FOO-R001 test-spec.md: no test-spec entry",
        "spec-standard: specs/x: tasks.md has no task line for FOO-R001",
    ],
)
def test_each_refusal_names_its_fix_the_command_and_the_section(finding: str) -> None:
    # spec: PIPE-READINESS-R006.3
    fixed = howto.with_fix(finding)
    assert fixed.startswith(finding) and "fix: " in fixed
    assert howto.CHECK_COMMAND in fixed and fixed.endswith(howto.HOWTO_URL)
