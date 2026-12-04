"""Stage times are recorded and a stage over its budget fails; budgets only fall (PIPE-GATES-R110.6)."""

from __future__ import annotations

import json
import sys

import pytest

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.results.stage_budget import main as stage_budget
from pipelines_hooks.results.stage_time import main as stage_time
from tests.hooks.conftest import Repo


def _record(repo: Repo, stage: str, seconds: float) -> None:
    """Record a real run of the stage, then pin its time so the budgets below do not depend on process start."""
    assert stage_time(["--root", str(repo.root), "--stage", stage, "--", sys.executable, "-c", "pass"]) == 0
    path = repo.root / ".pipelines-results" / "stage-times.json"
    document = json.loads(path.read_text())
    document["stages"][-1]["seconds"] = seconds
    path.write_text(json.dumps(document))


def _budget(repo: Repo, text: str) -> list[str]:
    repo.commit({".config/stage-budgets.toml": text}, "budget")
    return ["--root", str(repo.root)]


def test_a_stage_over_budget_fails_within_the_margin_passes_and_a_raised_budget_is_refused(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-GATES-R110.6
    _record(repo, "lint", 10.0)
    assert stage_time(["--root", str(repo.root), "--cache-hit", "hook-env=0.75"]) == 0
    assert (
        stage_time(["--root", str(repo.root), "--stage", "failing", "--", sys.executable, "-c", "raise SystemExit(4)"])
        == 4
    )
    times = json.loads((repo.root / ".pipelines-results" / "stage-times.json").read_text())
    assert [row["stage"] for row in times["stages"]] == ["lint", "failing"]
    assert times["stages"][1]["exit"] == 4 and times["cache_hits"] == {"hook-env": 0.75}
    root = _budget(repo, "[lint]\nseconds = 9\n")
    capsys.readouterr()
    assert stage_budget([*root, "--margin", "20"]) == 0  # 10 is within 9 x 1.2
    assert stage_budget([*root, "--margin", "5"]) == 1
    assert "STAGE_OVER_BUDGET: lint " in capsys.readouterr().out
    # lowering is free; raising is refused against the base revision
    base = repo.git("rev-parse", "HEAD").strip()
    _budget(repo, "[lint]\nseconds = 8\n")
    assert stage_budget([*root, "--margin", "100", "--base", base]) == 0
    base = repo.git("rev-parse", "HEAD").strip()
    _budget(repo, "[lint]\nseconds = 50\n")
    assert stage_budget([*root, "--margin", "100", "--base", base]) == 1
    assert "STAGE_BUDGET_RAISED: lint 8 -> 50" in capsys.readouterr().out
    with pytest.raises(CannotRun):
        stage_budget([*root, "--margin", "1"])
    assert stage_budget(["--root", str(repo.root), "--file", "absent.toml"]) == 0
