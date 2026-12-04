"""The hot path through the real hook command: a check runs once per key (PIPE-GATES-R110.7)."""

from __future__ import annotations

import sys

import pytest

from pipelines_hooks.cli import run_gate
from tests.hooks.conftest import Repo
from tests.hooks.result_support import declared, runs, sentinel_command


def test_one_check_runs_once_per_key_and_trust_and_the_stage_budget_hold_through_the_real_command(
    repo: Repo, tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-GATES-R110.7
    monkeypatch.delenv("CI")
    declared(repo)
    sentinel = tmp_path / "sentinel"
    root = ["--root", str(repo.root)]

    def check(*extra: str, name: str = "probe", code: int = 0) -> int:
        return repo.run("run-check", name, *extra, "--", *sentinel_command(sentinel, exit_code=code))

    assert check("--mode", "local") == 0 and runs(sentinel) == 1
    assert check("--mode", "local") == 0 and runs(sentinel) == 1
    assert "REUSED probe key=" in capsys.readouterr().out
    # editing a declared file misses; an undeclared file does not
    repo.write("other/b.txt", "unrelated\n")
    assert check("--mode", "local") == 0 and runs(sentinel) == 1
    repo.write("src/a.txt", "edited\n")
    assert check("--mode", "local") == 0 and runs(sentinel) == 2
    # CI mode ignores the local record and runs
    monkeypatch.setenv("CI", "true")
    assert check("--mode", "ci") == 0 and runs(sentinel) == 3
    assert check("--mode", "ci") == 0 and runs(sentinel) == 3
    monkeypatch.delenv("CI")
    # a failing command leaves nothing stored
    repo.write("src/a.txt", "again\n")
    assert check("--mode", "local", code=5) == 5 and check("--mode", "local", code=5) == 5
    assert runs(sentinel) == 5
    assert check("--mode", "local") == 0 and runs(sentinel) == 6
    # a volatile check always runs
    repo.commit({".config/check-inputs.toml": '[checks."probe"]\nfiles = ["src/**"]\nvolatile = true\n'}, "volatile")
    assert check("--mode", "local") == 0 and check("--mode", "local") == 0 and runs(sentinel) == 8
    # a stage that sleeps past its budget makes stage-budget exit 1
    repo.commit({".config/stage-budgets.toml": "[slow]\nseconds = 0.1\n"}, "budget")
    code = "import time; time.sleep(0.6)"
    assert run_gate("stage-time", [*root, "--stage", "slow", "--", sys.executable, "-c", code]) == 0
    assert run_gate("stage-budget", [*root, "--margin", "5"]) == 1
    assert "STAGE_OVER_BUDGET: slow" in capsys.readouterr().out
