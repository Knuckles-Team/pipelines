"""PIPE-GATES-R114.3: both query-security gates are registered, published, self-run and documented."""

from __future__ import annotations

import pytest
import yaml

from pipelines_hooks.cli import ALIASES, GROUPS, GATES
from tests.hooks.conftest import HOOK_REPOSITORY

pytestmark = pytest.mark.spec("PIPE-GATES-R114.3")

#: The two gate ids the rollup delivers; neither enters a gate set.
GATE_IDS = ("sql-interpolation", "select-star")


def _catalogue() -> dict[str, dict]:
    hooks = yaml.safe_load((HOOK_REPOSITORY / ".pre-commit-hooks.yaml").read_text(encoding="utf-8"))
    return {hook["id"]: hook for hook in hooks}


def _self_run() -> dict[str, dict]:
    config = yaml.safe_load((HOOK_REPOSITORY / ".config" / "pre-commit.yaml").read_text(encoding="utf-8"))
    local = {hook["id"]: hook for repo in config["repos"] if repo["repo"] == "local" for hook in repo["hooks"]}
    return {hook_id: hook for hook_id, hook in local.items() if hook_id in GATE_IDS}


def test_both_gates_are_registered_published_and_self_run() -> None:
    catalogue = _catalogue()
    self_run = _self_run()
    members = {member for group in GROUPS.values() for member in group}
    for gate_id in GATE_IDS:
        assert gate_id in GATES, gate_id
        hook = catalogue[gate_id]
        assert hook["entry"] == f"pipelines-hook {gate_id}", gate_id
        assert hook["stages"] == ["pre-push", "manual"], gate_id
        assert hook["always_run"] is True and hook["pass_filenames"] is False, gate_id
        # Neither hook enters a gate set or an alias: a consumer wires it by id.
        assert gate_id not in members, gate_id
        assert gate_id not in ALIASES.values(), gate_id
        assert self_run[gate_id]["entry"].endswith(catalogue[gate_id]["entry"]), gate_id


def test_the_readme_documents_both_gates() -> None:
    readme = (HOOK_REPOSITORY / "README.md").read_text(encoding="utf-8")
    for gate_id in GATE_IDS:
        assert f"`pipelines-hook {gate_id}` (pre-push, manual)" in readme, gate_id
    assert "[tool.pipelines_hooks.sql_interpolation] exclude" in readme
    assert "[tool.pipelines_hooks.select_star] exclude" in readme
