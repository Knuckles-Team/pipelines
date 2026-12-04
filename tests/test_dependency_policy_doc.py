"""PIPE-GATES-R109.8: the dependency policy is one reference document."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.supply_chain import centralized

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.spec("PIPE-GATES-R109.8")
def test_the_policy_names_every_code_the_date_and_the_exception_path() -> None:
    text = (ROOT / "reference" / "dependency-policy.md").read_text(encoding="utf-8")
    for code in ("DEP_NOT_CENTRALIZED", "DEP_VERSION_DIVERGED", "DEP_NOT_NEWEST", "DEP_EXTRAS_STALE"):
        assert code in text
    assert centralized.CENTRALIZED_BLOCKING_FROM.isoformat() in text
    assert centralized.BLOCKING_ENV in text
    assert "## Dependency exceptions" in text
    assert "scion-sdk[" in text and "pnpm-lock.yaml" in text
    assert "(a)" in text and "(b)" in text and "(c)" in text
