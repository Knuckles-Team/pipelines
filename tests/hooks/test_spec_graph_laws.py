"""spec-graph-laws: the decidable spec-graph laws over planted spec trees.

The model side (``st/spec_graph_laws`` and its battery) lives in
``tests/formal/test_spec_graph_laws.py``; these tests plant the gate's own
findings over fixture trees.
"""

from __future__ import annotations

import pytest

from tests.hooks.conftest import Repo

_HEADER = "# demo\n\n| ID | Requirement |\n|---|---|\n"


def test_the_laws_hold_over_a_clean_spec_tree(repo: Repo) -> None:
    """A single row without clauses satisfies every law: nothing to cycle, roll up or contradict."""
    repo.commit({"specs/demo/requirements.md": _HEADER + "| `TEST-R060` | **A requirement.** |\n"}, "add spec")
    assert repo.run("spec-graph-laws") == 0


def test_a_planted_dependency_cycle_is_refused(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    """Law A: two rows depending on each other form the cycle the gate must name."""
    rows = (
        _HEADER
        + "| `TEST-R050` | **First.** Depends: `TEST-R051`. |\n"
        + "| `TEST-R051` | **Second.** Depends: `TEST-R050`. |\n"
    )
    repo.commit({"specs/demo/requirements.md": rows}, "add spec")
    assert repo.run("spec-graph-laws") == 1
    assert "the dependency graph has a cycle" in capsys.readouterr().out


def test_rows_sharing_an_outcome_subject_must_agree_on_refuses(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    """Law D: the same Outcome subject with different Refuses codes is a contradiction."""
    rows = (
        _HEADER + "| `TEST-R070` | **First.** Outcome: the gate refuses a malformed clause."
        " Refuses: FORMAL_CHECK_FAILED. |\n"
        + "| `TEST-R071` | **Second.** Outcome: the gate refuses a malformed clause."
        " Refuses: FORMAL_TOOLCHAIN_MISMATCH. |\n"
    )
    repo.commit({"specs/demo/requirements.md": rows}, "add spec")
    assert repo.run("spec-graph-laws") == 1
    assert "share the Outcome subject" in capsys.readouterr().out
