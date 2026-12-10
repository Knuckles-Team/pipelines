"""spec-readiness: a thick spec has grounding, row shape, a failure-mode matrix and a closed review."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from pipelines_hooks.specs import narrative, readiness, standard
from scripts.spec_dashboard_render import readiness_debt_text
from tests.spec_dashboard_fixtures import run

ROW = (
    "| `X-A-R001` | **Answer.** Trigger: When a caller asks. Outcome: the answer is returned. Refuses: BAD_INPUT. "
    "Caller chain: `a.py:run` to `b.py:answer`. Shape: add `answer` in `b.py`. Depends: none. | `tests/t.py::test_a` |\n"
)
CELL = "n/a: nothing to do here"
MATRIX = (
    "## Failure modes\n\n| " + " | ".join(readiness.FM_COLUMNS) + " |\n|" + "---|" * 9 + "\n"
    "| `X-A-R001` | X-A-R001 | " + " | ".join([CELL] * 7) + " |\n"
)
RESEARCH = (
    """# X-A — Research

## Grounding

- Caller: `a.py:12` calls it.

## Assumptions

- A-1: It works. Status: resolved-by-fact `a.py:12`. Decision: use it.
- A-2: Callers retry. Status: decided D-1. Decision: idempotent.

## Gap sweep

"""
    + "".join(f"- {k}: X-A-R001\n" for k in readiness.GAP_ITEMS)
    + """
## Contradictions

"""
    + "".join(f"- {s}: none found\n" for s in readiness.CONTRADICTION_SCOPES)
    + """- C-1: Two rows differ. Resolution: decided D-2.

## Alternatives

- Another store. Rejected: it adds a second owner.

## Review

- Author: agent-one
- Reviewer: agent-two
- R-1: a gap. Closed by: X-A-R001
"""
)
FILES = {
    "requirements.md": "| ID | Requirement | Acceptance |\n|---|---|---|\n" + ROW,
    "test-spec.md": "# Test contract\n\n| T-1 | X-A-R001 | Unit | in | out |\n\n" + MATRIX,
    "research.md": RESEARCH,
    "data-model.md": "# Data model\n",
}


def _spec(tmp: Path, **change: str) -> Path:
    spec = tmp / "specs" / "a"
    spec.mkdir(parents=True)
    for name, text in {**FILES, **change}.items():
        (spec / name).write_text(text)
    return spec


def _ids(spec: Path) -> list[str]:
    return [f.split()[0] for f in readiness.check_readiness(spec)]


def test_a_conforming_spec_is_clean(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.1
    # spec: PIPE-READINESS-R001
    assert readiness.check_readiness(_spec(tmp_path)) == []


def test_missing_section_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.1
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("## Alternatives", "## Other")})
    found = readiness.check_readiness(spec)
    assert any(f.startswith("READY-SECTION research.md: missing section '## Alternatives'") for f in found)
    empty = _spec(tmp_path / "e", **{"research.md": ""})
    assert sum(f.startswith("READY-SECTION") for f in readiness.check_readiness(empty)) == 6


def test_grounding_entry_without_citation_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.2
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("`a.py:12` calls it", "somebody calls it")})
    assert _ids(spec) == ["READY-GROUNDING-CITE"]


def test_open_assumption_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.3
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("Status: decided D-1", "Status: open")})
    assert _ids(spec) == ["READY-ASSUMPTION-OPEN"]
    nocite = _spec(
        tmp_path / "n", **{"research.md": RESEARCH.replace("resolved-by-fact `a.py:12`", "resolved-by-fact")}
    )
    assert _ids(nocite) == ["READY-ASSUMPTION-SHAPE"]


def test_gap_sweep_item_missing_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.4
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("- deploy: X-A-R001\n", "")})
    assert _ids(spec) == ["READY-GAP-ITEM"]
    unknown = _spec(tmp_path / "u", **{"research.md": RESEARCH.replace("- docs: X-A-R001", "- docs: X-A-R999")})
    assert _ids(unknown) == ["READY-GAP-ROW"]
    bare = _spec(tmp_path / "b", **{"research.md": RESEARCH.replace("- docs: X-A-R001", "- docs: n/a")})
    assert _ids(bare) == ["READY-GAP-ITEM"]


def test_unresolved_contradiction_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.5
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("Resolution: decided D-2", "Resolution: later")})
    assert _ids(spec) == ["READY-CONTRA-OPEN"]
    scope = _spec(tmp_path / "s", **{"research.md": RESEARCH.replace("- constitution: none found\n", "")})
    assert _ids(scope) == ["READY-CONTRA-SCOPE"]


def test_alternative_without_rejection_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.6
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("Rejected: it adds", "Because it adds")})
    assert _ids(spec) == ["READY-ALT"]


def test_review_open_and_same_reviewer_fail(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.7
    spec = _spec(tmp_path, **{"research.md": RESEARCH.replace("Closed by: X-A-R001", "")})
    assert _ids(spec) == ["READY-REVIEW-OPEN"]
    same = _spec(tmp_path / "s", **{"research.md": RESEARCH.replace("agent-two", "agent-one")})
    assert _ids(same) == ["READY-REVIEW-REVIEWER"]
    pending = _spec(tmp_path / "p", **{"research.md": RESEARCH.replace("agent-two", "pending")})
    assert _ids(pending) == ["READY-REVIEW-REVIEWER"]


def test_failure_mode_matrix_gaps_fail(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.8
    missing = _spec(
        tmp_path,
        **{"test-spec.md": FILES["test-spec.md"].replace("| `X-A-R001` | X-A-R001 |", "| `X-A-R002` | X-A-R001 |")},
    )
    assert "READY-FM-MISSING" in _ids(missing)
    empty = _spec(tmp_path / "e", **{"test-spec.md": FILES["test-spec.md"].replace(CELL, "", 1)})
    found = readiness.check_readiness(empty)
    assert found == [
        "READY-FM-CELL X-A-R001 test-spec.md: column 'Missing dependency' needs a row ID or 'n/a: <reason>'"
    ]
    unknown = _spec(
        tmp_path / "u", **{"test-spec.md": FILES["test-spec.md"].replace("| X-A-R001 | n/a", "| X-A-R777 | n/a", 1)}
    )
    assert _ids(unknown) == ["READY-FM-REF"]
    none = _spec(tmp_path / "n", **{"test-spec.md": "# Test contract\n\n| T-1 | X-A-R001 | Unit | in | out |\n"})
    assert "READY-FM-MISSING" in _ids(none)


def test_row_without_test_spec_entry_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.9
    spec = _spec(
        tmp_path, **{"test-spec.md": FILES["test-spec.md"].replace("| T-1 | X-A-R001 | Unit | in | out |\n", "")}
    )
    assert _ids(spec) == ["READY-TEST-ENTRY"]


@pytest.mark.parametrize(
    ("old", "new", "hook"),
    [
        ("Trigger: When a caller asks. ", "", "READY-ROW-TRIGGER"),
        ("Outcome: the answer is returned. ", "", "READY-ROW-OUTCOME"),
        ("Outcome: the answer is returned.", "Outcome: it returns; and it logs.", "READY-ROW-OUTCOME"),
        ("Outcome: the answer is returned.", "Outcome: it returns. It also logs.", "READY-ROW-OUTCOME"),
        ("Refuses: BAD_INPUT.", "Refuses: bad.", "READY-ROW-REFUSES"),
        ("Refuses: BAD_INPUT.", "Refuses: Unavailable.", "READY-ROW-REFUSES"),
    ],
)
def test_row_shape_fails(tmp_path: Path, old: str, new: str, hook: str) -> None:
    # spec: PIPE-READINESS-R001.10
    spec = _spec(tmp_path, **{"requirements.md": FILES["requirements.md"].replace(old, new)})
    assert _ids(spec) == [hook]


def test_a_one_word_refusal_code_passes(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.10
    one_word = FILES["requirements.md"].replace("Refuses: BAD_INPUT.", "Refuses: UNAVAILABLE.")
    mixed = FILES["requirements.md"].replace("Refuses: BAD_INPUT.", "Refuses: BAD_INPUT, UNAVAILABLE.")
    assert _ids(_spec(tmp_path / "one", **{"requirements.md": one_word})) == []
    assert _ids(_spec(tmp_path / "mixed", **{"requirements.md": mixed})) == []


def test_lifecycle_without_state_machine_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.11
    row = FILES["requirements.md"].replace("Shape:", "Lifecycle: order. Shape:")
    spec = _spec(tmp_path, **{"requirements.md": row})
    assert _ids(spec) == ["READY-LIFECYCLE"]
    machine = (
        "## State machine: order\n\n| From | Event | To |\n|---|---|---|\n| new | pay | paid |\n\n"
        "Initial: new\nTerminal: paid\nRefusal: ILLEGAL_EDGE\nIllegal pairs: paid to new\n"
    )
    ok = _spec(tmp_path / "ok", **{"requirements.md": row, "data-model.md": machine})
    assert readiness.check_readiness(ok) == []
    partial = _spec(
        tmp_path / "p", **{"requirements.md": row, "data-model.md": machine.replace("Illegal pairs: paid to new\n", "")}
    )
    assert _ids(partial) == ["READY-LIFECYCLE"]


def test_row_without_depends_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.12
    spec = _spec(tmp_path, **{"requirements.md": FILES["requirements.md"].replace("Depends: none. ", "")})
    assert _ids(spec) == ["READY-DEPENDS"]


ROW2 = (
    "| `X-A-R002` | **Log it.** Outcome: the call is logged. Refuses: none. "
    "Caller chain: `a.py:run` to `c.py:log`. Shape: add `log` in `c.py`. Depends: none. | `tests/t.py::test_b` |\n"
)


def test_edited_row_blocks_and_untouched_row_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # spec: PIPE-READINESS-R002
    monkeypatch.setattr(standard, "readiness_blocking", lambda: True)
    row1 = ROW.replace("Refuses: BAD_INPUT.", "Refuses: BAD_INPUT. Per A-1.")
    research = RESEARCH.replace("Status: resolved-by-fact `a.py:12`", "Status: open")
    spec = _spec(
        tmp_path, **{"requirements.md": FILES["requirements.md"].replace(ROW, row1 + ROW2), "research.md": research}
    )
    edited_r002 = standard.check_readiness(spec, tmp_path, set(), edited=({"X-A-R002"}, set(), False))
    blocking = [f for f in edited_r002 if standard.DEBT_TAG not in f]
    assert blocking and all("X-A-R002" in f for f in blocking)
    assert any(f.startswith("READY-ASSUMPTION-OPEN") and standard.DEBT_TAG in f for f in edited_r002)
    edited_r001 = standard.check_readiness(spec, tmp_path, set(), edited=({"X-A-R001"}, set(), False))
    reached = [f for f in edited_r001 if standard.DEBT_TAG not in f]
    assert [f.split()[0] for f in reached] == ["READY-ASSUMPTION-OPEN"]
    item = standard.check_readiness(spec, tmp_path, set(), edited=(set(), {"A-1"}, False))
    assert [f.split()[0] for f in item if standard.DEBT_TAG not in f] == ["READY-ASSUMPTION-OPEN"]
    untouched = standard.check_readiness(spec, tmp_path, set(), edited=(set(), set(), False))
    assert untouched and all(standard.DEBT_TAG in f for f in untouched)
    new = standard.check_readiness(spec, tmp_path, set(), edited=(set(), set(), True))
    assert new and not any(standard.DEBT_TAG in f for f in new)
    monkeypatch.setattr(standard, "readiness_blocking", lambda: False)
    staged = standard.check_readiness(spec, tmp_path, set(), edited=({"X-A-R002"}, set(), False))
    assert all((standard.STAGED_TAG in f) != (standard.DEBT_TAG in f) for f in staged)
    assert standard.READINESS_BLOCKING_FROM == datetime.date(2026, 12, 15)


def _commit_all(root: Path) -> None:
    run(root, "init", "-q", "-b", "main")
    run(root, "config", "user.name", "Fixture")
    run(root, "config", "user.email", "fixture@example.com")
    run(root, "add", "specs")
    run(root, "commit", "-q", "-m", "base")


def test_edited_rows_and_items_come_from_the_diff(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R002
    spec = _spec(tmp_path, **{"requirements.md": FILES["requirements.md"] + ROW2})
    _commit_all(tmp_path)
    req = spec / "requirements.md"
    req.write_text(
        req.read_text()
        .replace("**Answer.**", "**Answer now.**")
        .replace("Shape: add `log` in `c.py`. Depends: none.", "Shape: add `log` in `c.py`. Depends: X-A-R001.")
    )
    research = spec / "research.md"
    research.write_text(
        research.read_text().replace(
            "- A-2: Callers", "- A-3: New one. Status: decided D-1. Decision: x.\n- A-2: Callers"
        )
    )
    touched = {"specs/a/requirements.md", "specs/a/research.md"}
    rows, items, new = narrative.edited_readiness(tmp_path, spec, touched, "HEAD")
    # A Depends:-only edit (X-A-R002) is an edit of the row too (owner decision D23).
    assert (rows, items, new) == ({"X-A-R001", "X-A-R002"}, {"A-3"}, False)
    lines = req.read_text().splitlines(keepends=True)
    moved = [line for line in lines if "X-A-R002" not in line]
    moved.insert(moved.index(next(line for line in moved if "X-A-R001" in line)), lines[-1])
    req.write_text("".join(moved))
    run(tmp_path, "add", "specs")
    run(tmp_path, "commit", "-q", "-m", "edit")
    req.write_text("".join(lines))
    # A row line that only moved is no edit.
    assert narrative.edited_readiness(tmp_path, spec, touched, "HEAD")[0] == set()
    fresh = tmp_path / "specs" / "b"
    fresh.mkdir()
    (fresh / "requirements.md").write_text(FILES["requirements.md"])
    assert narrative.edited_readiness(tmp_path, fresh, {"specs/b/requirements.md"}, "HEAD")[2] is True
    assert narrative.edited_readiness(tmp_path, spec, set(), "HEAD") == (set(), set(), False)


def test_row_citing_missing_research_item_fails(tmp_path: Path) -> None:
    # spec: PIPE-READINESS-R001.13
    row = ROW.replace("Refuses: BAD_INPUT.", "Refuses: BAD_INPUT. See A-7 and D-1.")
    spec = _spec(tmp_path, **{"requirements.md": FILES["requirements.md"].replace(ROW, row)})
    found = readiness.check_readiness(spec)
    assert found == ["READY-RESEARCH-REF X-A-R001 requirements.md: cites A-7, which research.md does not hold"]
    assert readiness.subject(found[0]) == ("row", "X-A-R001")
    assert readiness.subject("READY-CONTRA-OPEN research.md: C-1 has no resolution") == ("item", "C-1")
    assert readiness.subject("READY-SECTION research.md: missing section '## Review'") == ("spec", "")
    # An item-shaped literal inside a code span is no citation.
    assert readiness.cited_items("Refuses: none. See A-2 for `order=A-1001`.") == {"A-2"}


def test_summary_prints_debt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # spec: PIPE-READINESS-R004
    monkeypatch.setattr(standard, "readiness_blocking", lambda: True)
    spec = _spec(tmp_path, **{"requirements.md": FILES["requirements.md"] + ROW2})
    found = [
        f"spec-standard: specs/a: {m}"
        for m in standard.check_readiness(spec, tmp_path, set(), edited=(set(), set(), False))
    ]
    line = standard.readiness_summary(tmp_path, [spec], found)
    assert "1 of 1 spec(s) non-conforming; debt 1 row(s) and 0 spec-level finding(s); 0 finding(s)" in line
    found = [
        f"spec-standard: specs/a: {m}"
        for m in standard.check_readiness(spec, tmp_path, set(), edited=({"X-A-R002"}, set(), False))
    ]
    assert "debt 0 row(s)" in standard.readiness_summary(tmp_path, [spec], found)


def test_debt_report_feeds_the_dashboard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # spec: PIPE-READINESS-R005
    _spec(tmp_path, **{"requirements.md": FILES["requirements.md"] + ROW2})
    (tmp_path / "specs" / "a" / "spec.md").write_text("# X-A — A\n")
    debt = standard.readiness_debt(tmp_path)
    assert (debt["specs"], debt["non_conforming"], debt["rows"]) == (1, 1, 1)
    assert debt["by_spec"]["a"]["rows"] == 1
    assert readiness_debt_text(debt) == "1 rows and 0 spec-level findings in 1 of 1 specs"
    assert readiness_debt_text(None) == "not measured"
    out = tmp_path / "out" / "debt.json"
    _commit_all(tmp_path)
    assert standard.main(["--root", str(tmp_path), "--readiness-debt", str(out)]) == 0
    assert json.loads(out.read_text())["rows"] == 1
    from argparse import Namespace

    from scripts import spec_dashboard
    from scripts.spec_dashboard_render import render

    monkeypatch.setattr(spec_dashboard, "github_snapshot", lambda *_: {})
    args = Namespace(repository="a/b", readiness_debt=out)
    snapshot = spec_dashboard.create_snapshot(args, tmp_path, {"sources": [{"glob": "specs/*/status.json"}]})
    assert snapshot["readiness_debt"]["rows"] == 1
    assert "1 rows and 0 spec-level findings in 1 of 1 specs" in render(snapshot)


def test_skeleton_has_every_section() -> None:
    # spec: PIPE-READINESS-R003
    text = (Path(__file__).resolve().parent.parent / "templates" / "spec" / "research.md").read_text()
    assert all(f"## {name}" in text for name in readiness.SECTIONS)
    assert all(f"- {k}:" in text for k in readiness.GAP_ITEMS)
