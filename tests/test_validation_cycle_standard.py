"""PIPE-VALIDATION-R003: the validation cycle is a written rule, not a habit."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def section(path: str, heading: str) -> str:
    text = (ROOT / path).read_text(encoding="utf-8")
    start = text.index(heading)
    level = heading.split(" ", 1)[0]
    rest = text[start + len(heading) :]
    ends = [i for i in (rest.find(f"\n{level} "), rest.find("\n## ")) if i >= 0]
    return rest[: min(ends)] if ends else rest


@pytest.mark.spec("PIPE-VALIDATION-R003")
def test_ci_standard_states_the_validation_cycle_rule() -> None:
    text = section("reference/ci-standard.md", "## Validation cycle")
    for required in (
        "PIPE-VALIDATION-R003",
        "MEDULLA-CONTRACT-R083",
        "scripts/validate.py",
        "targeted-first",
        "affected-only",
        "measured full suite",
        "`targeted`",
        "`affected`",
        "`full`",
        "reruns only what failed in the last recorded run",
        "by test id",
        "by node id",
        "exits green only when every rerun passes",
        "prints the command for the one full run",
        "reverse dependencies",
        "test-to-method map",
        "every changed test file",
        "escalates to the full run",
        "never under-selects",
        "keyed by the tree SHA",
        "gitignored store",
        "archived once per tree SHA",
        "slowest tests",
        "fixture setup costs",
        "sized by the host's memory",
        "deterministic shard",
        "inside its budget on one host before sharding",
    ):
        assert required in text, required


@pytest.mark.spec("PIPE-VALIDATION-R003")
def test_the_row_binds_this_test() -> None:
    # The row's acceptance names this test; the gate computes the binding.
    row = (ROOT / "specs/shared-validation/requirements.md").read_text(encoding="utf-8")
    assert "PIPE-VALIDATION-R003" in row
    assert "test_ci_standard_states_the_validation_cycle_rule" in row
