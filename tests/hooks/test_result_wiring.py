"""The result runner is a hook command and the shared workflows restore and save its store (PIPE-GATES-R110.5)."""

from __future__ import annotations

from pipelines_hooks.cli import GATES, main
from tests.hooks.conftest import HOOK_REPOSITORY

COMMANDS = ("run-check", "result-lookup", "result-record", "result-prune", "stage-time", "stage-budget")
ACTION = "Knuckles-Team/pipelines/.github/actions/result-reuse@main"


def test_the_six_commands_are_registered_and_the_light_gates_workflow_uses_the_action() -> None:
    # spec: PIPE-GATES-R110.5
    assert all(name in GATES for name in COMMANDS)
    assert main(["--version"]) == 0  # a declared command folds the gates' code into a key
    action = (HOOK_REPOSITORY / ".github/actions/result-reuse/action.yml").read_text(encoding="utf-8")
    assert (
        "pipelines-results-v1-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('.config/check-inputs.toml') }}"
        in action
    )
    assert "actions/cache/restore@" in action and "actions/cache/save@" in action
    assert "result-prune" in action
    assert "timeout-minutes" not in action.replace("takes no timeout-minutes", "")  # a composite step rejects it
    for workflow in ("medulla_light_gates.yml", "gates_pipeline.yml"):
        text = (HOOK_REPOSITORY / ".github/workflows" / workflow).read_text(encoding="utf-8")
        assert text.count(f"uses: {ACTION}") == 2 and "phase: restore" in text and "phase: save" in text
        save = text[text.index("phase: save") - 400 : text.index("phase: save")]
        assert "if: success()" in save
    light = (HOOK_REPOSITORY / ".github/workflows/medulla_light_gates.yml").read_text(encoding="utf-8")
    assert "pipelines-hook stage-time --stage lint-and-architecture" in light
    assert "pipelines-hook stage-budget" in light
    gates = (HOOK_REPOSITORY / ".github/workflows/gates_pipeline.yml").read_text(encoding="utf-8")
    assert 'pipelines-hook stage-time --stage "pre-commit-$stage"' in gates
    assert "pipelines-hook stage-budget --file .config/stage-budgets.toml" in gates
