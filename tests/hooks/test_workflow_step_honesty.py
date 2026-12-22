"""workflow-step-honesty refuses a masked test or check step and accepts honest ones (PIPE-GATES-R060)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.code import workflow_secrets
from tests.hooks.conftest import Repo


def _workflow(command: str) -> dict[str, str]:
    body = f"on: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - name: run\n        run: |\n          {command}\n"
    return {".github/workflows/ci.yml": body}


@pytest.mark.spec("PIPE-GATES-R060")
@pytest.mark.parametrize(
    "command",
    ["pytest -q || true", "cargo test --all-features ; true", "uv run mypy src || exit 0", "ruff check . || :"],
)
def test_a_masked_test_or_check_step_fails(repo: Repo, command: str) -> None:
    repo.commit(_workflow(command))
    assert repo.run("workflow-step-honesty") == 1


@pytest.mark.spec("PIPE-GATES-R060")
def test_a_mask_on_a_continued_command_fails(repo: Repo) -> None:
    repo.commit(_workflow("cargo nextest run \\\n            --all-features || true"))
    assert repo.run("workflow-step-honesty") == 1


@pytest.mark.spec("PIPE-GATES-R060")
@pytest.mark.parametrize(
    "command",
    ["pytest -q", "cargo test --all-features -p core", "rm -rf build || true", "git fetch origin main || true"],
)
def test_an_honest_step_and_a_masked_cleanup_pass(repo: Repo, command: str) -> None:
    repo.commit(_workflow(command))
    assert repo.run("workflow-step-honesty") == 0


HELD = "${{ secrets.NAME_LIST }}"


def _job(*, on: str = "pull_request", condition: str = "true", value: str = HELD, run: str = "uv sync") -> str:
    return f"""on: [{on}]
jobs:
  t:
    if: {condition}
    runs-on: ubuntu-latest
    steps:
      - name: setup
        env:
          LIST: {value}
        run: echo list
      - name: tree
        run: {run}
"""


@pytest.mark.spec("PIPE-GATES-R060")
@pytest.mark.parametrize("on", ["pull_request", "pull_request_target", "push, workflow_call"])
@pytest.mark.parametrize("run", ["uv sync --frozen", 'bash -c "$SETUP_COMMAND"', "pre-commit run", "bash scripts/x.sh"])
def test_a_job_that_holds_a_secret_and_runs_the_tree_is_refused(
    repo: Repo, capsys: pytest.CaptureFixture[str], on: str, run: str
) -> None:
    repo.commit({".github/workflows/ci.yml": _job(on=on, run=run)})
    assert repo.run("workflow-step-honesty") == 1
    assert "job 't' holds NAME_LIST and runs code of the tree in step 'tree'" in capsys.readouterr().out


@pytest.mark.spec("PIPE-GATES-R060")
@pytest.mark.parametrize(
    "workflow",
    [
        _job(on="push"),
        _job(on="schedule, workflow_dispatch"),
        _job(condition="github.event_name != 'pull_request'"),
        _job(on="workflow_call", condition="startsWith(github.ref, 'refs/tags/v')"),
        _job(value="${{ secrets.NAME_LIST != '' }}"),
        _job(value="${{ secrets.GITHUB_TOKEN }}"),
        _job(run="python -I check.py"),
    ],
)
def test_a_job_without_the_value_or_out_of_reach_of_a_pull_request_passes(repo: Repo, workflow: str) -> None:
    repo.commit({".github/workflows/ci.yml": workflow})
    assert repo.run("workflow-step-honesty") == 0


@pytest.mark.spec("PIPE-GATES-R060")
def test_no_shared_workflow_hands_a_secret_to_code_of_the_tree() -> None:
    workflows = sorted((Path(__file__).parents[2] / ".github/workflows").glob("*.yml"))
    assert workflows
    assert [row for path in workflows for row in workflow_secrets.scan_text(path.name, path.read_text("utf-8"))] == []
