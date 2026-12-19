"""Focused workflow contracts for Spec: PIPE-PAGES-R043."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml


WORKFLOW = Path(__file__).parents[1] / ".github/workflows/pages_pipeline.yml"
PAGES_WORKFLOW = "Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@main"


def _workflow() -> dict:
    parsed = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    # YAML 1.1 loaders treat the unquoted workflow key ``on`` as boolean.
    value = parsed.get("on", parsed.get(True))
    assert isinstance(value, dict)
    return {"document": parsed, "on": value}


def _undeclared(caller: dict, declared: set[str]) -> set[str]:
    """The inputs a caller passes that the shared workflow does not declare."""
    shared = "Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml"
    local = "./.github/workflows/pages_pipeline.yml"
    jobs = [j for j in caller["jobs"].values() if str(j.get("uses", "")).split("@")[0] in (shared, local)]
    assert len(jobs) == 1, "a caller has exactly one Pages reusable-workflow call"
    assert jobs[0]["uses"] in (PAGES_WORKFLOW, local), "a caller pins the shared workflow at @main"
    return set(jobs[0].get("with", {})) - declared


def test_content_source_declares_the_authority_and_defaults_to_pages() -> None:
    contract = _workflow()
    inputs = contract["on"]["workflow_call"]["inputs"]
    assert inputs["content_source"]["default"] == "pages"
    assert inputs["content_source"]["required"] is False
    assert inputs["content_source"]["type"] == "string"


def test_write_scopes_are_held_only_by_the_deploy_job() -> None:
    document = _workflow()["document"]
    assert document["permissions"] == {"contents": "read"}
    assert document["jobs"]["deploy"]["permissions"] == {
        "contents": "read",
        "pages": "write",
        "id-token": "write",
    }


@pytest.mark.spec("PIPE-PAGES-R015.2")
def test_the_callers_in_this_repository_pass_only_inputs_the_workflow_declares():
    declared = set(_workflow()["on"]["workflow_call"]["inputs"])
    own = yaml.safe_load((WORKFLOW.parent / "pages.yml").read_text(encoding="utf-8"))
    assert _undeclared(own, declared) == set()
    connector = yaml.safe_load((WORKFLOW.parent / "connector_pipeline.yml").read_text(encoding="utf-8"))
    assert _undeclared({"jobs": {"p": connector["jobs"]["publish-pages"]}}, declared) == set()


def test_a_caller_that_passes_a_removed_input_or_a_moving_ref_is_refused():
    declared = {"content_source"}
    old = {"jobs": {"p": {"uses": PAGES_WORKFLOW, "with": {"content_source": "docs", "spec_dashboard_enabled": True}}}}
    assert _undeclared(old, declared) == {"spec_dashboard_enabled"}
    pinned = {"jobs": {"p": {"uses": PAGES_WORKFLOW.replace("@main", "@deadbeef")}}}
    with pytest.raises(AssertionError):
        _undeclared(pinned, declared)


NOTIFY = Path(__file__).parents[1] / ".github/workflows/notify_org_site.yml"


def _run(script: str, env: dict) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)


@pytest.mark.spec("PIPE-PAGES-R042")
def test_notify_org_site_is_the_single_app_dispatch_and_exits_zero_without_the_app(tmp_path) -> None:
    """One dispatch, authenticated as a pinned GitHub App; every missing or failing part only warns."""
    contract = yaml.safe_load(NOTIFY.read_text(encoding="utf-8"))
    secrets = contract[True]["workflow_call"]["secrets"]
    assert set(secrets) == {"org_site_app_id", "org_site_app_private_key"}
    assert all(v["required"] is False for v in secrets.values())
    job = contract["jobs"]["notify"]
    assert job["runs-on"] == "ubuntu-latest"
    skip, mint, send = job["steps"]
    assert skip["if"] == mint["if"].replace("==", "!=") == send["if"].replace("==", "!=")
    assert re.fullmatch(r"actions/create-github-app-token@[0-9a-f]{40}", mint["uses"])
    assert mint["with"]["owner"] == "Knuckles-Team" and mint["with"]["repositories"] == ".github"
    assert "/repos/Knuckles-Team/.github/dispatches" in send["run"] and "specs-changed" in send["run"]
    base = {"PATH": os.environ["PATH"], "SOURCE_REPOSITORY": "o/r", "SOURCE_SHA": "abc"}
    notice = _run(skip["run"], base)
    assert notice.returncode == 0 and "::notice::" in notice.stdout
    nomint = _run(send["run"], {**base, "DISPATCH_TOKEN": ""})
    assert nomint.returncode == 0 and "::warning::" in nomint.stdout
    fake = tmp_path / "curl"
    fake.write_text("#!/bin/sh\nexit 22\n")
    fake.chmod(0o755)
    failed = _run(send["run"], {**base, "DISPATCH_TOKEN": "x", "PATH": f"{tmp_path}:{base['PATH']}"})
    assert failed.returncode == 0 and "::warning::" in failed.stdout


@pytest.mark.spec("PIPE-PAGES-R123")
def test_the_workflow_writes_redirects_only_and_builds_no_documentation_or_delivery_pages() -> None:
    contract = _workflow()
    steps = [step["name"] for step in contract["document"]["jobs"]["deploy"]["steps"]]
    assert "Write the redirects" in steps
    text = WORKFLOW.read_text(encoding="utf-8")
    for gone in (
        "mkdocs build",
        "spec_dashboard.py",
        "site/spec-delivery",
        "architecture_explorer/build.py",
        "render_repo_video",
    ):
        assert gone not in text
    assert "--kind" in text and "front_site_kind.py" in text
    inputs = contract["on"]["workflow_call"]["inputs"]
    assert set(inputs) == {"content_source"}
