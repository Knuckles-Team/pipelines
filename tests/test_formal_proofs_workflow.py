# spec: PIPE-CONNSPEC-R191.2
"""The reusable formal-proofs workflow: provisioning belongs to the verified gate; the gate never writes."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/formal_proofs.yml"


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _job() -> dict:
    return _workflow()["jobs"]["formal-proofs"]


def test_the_workflow_is_reusable_and_read_only() -> None:
    document = _workflow()
    triggers = document.get("on", document.get(True))
    assert "workflow_call" in triggers
    assert "workflow_dispatch" in triggers
    assert document["permissions"] == {"contents": "read"}


def test_the_workflow_runs_no_unpinned_installer() -> None:
    job = _job()
    assert job["timeout-minutes"] == 30
    # The workflow runs no installer of its own: every byte the mechanism
    # downloads is pinned and verified by the gate, so no step may fetch or
    # execute an unpinned installer script or binary.
    runs = [step.get("run", "") for step in job["steps"]]
    assert runs
    for script in runs:
        assert "elan-init" not in script
        assert "curl" not in script
        assert "wget" not in script


def test_the_checkout_carries_no_credentials() -> None:
    checkout = next(step for step in _job()["steps"] if "actions/checkout" in str(step.get("uses", "")))
    assert checkout["with"]["persist-credentials"] is False


def test_both_invocations_run_the_gate_without_writing() -> None:
    steps = _job()["steps"]
    caller = next(step for step in steps if step.get("name") == "formal-proofs (reusable caller)")
    own = next(step for step in steps if step.get("name") == "formal-proofs (this repository)")
    assert "--no-write" in caller["run"]
    assert "--no-write" in own["run"]
    assert "pipelines-hook formal-proofs" in caller["run"]
    assert "pipelines-hook formal-proofs" in own["run"]
    # The caller resolves the gate from the workflow's own pipelines source.
    assert "job.workflow_repository" in caller["env"]["PIPELINES_SOURCE"]
    assert "job.workflow_sha" in caller["env"]["PIPELINES_SOURCE"]
