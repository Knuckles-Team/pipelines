"""Focused workflow contracts for Spec: PIPE-PAGES-R043."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import networkx
import pytest
import yaml


WORKFLOW = Path(__file__).parents[1] / ".github/workflows/pages_pipeline.yml"
CLIENT_CALLER_FIXTURE = Path(__file__).parents[1] / "tests/fixtures/pages_client_callers.json"
CLIENT_CALLER_EXPECTATIONS = {
    "overstory": {
        "repository": "Knuckles-Team/overstory",
        "source_sha": "b14d0215fd71614286448ba23411de41dc889bcc",
        "sha256": "27b9620de2ada001dfd8a3cfc0d66a5c83ce62f6f9658642e0e9bc0b5ff1c765",
    },
    "tuig": {
        "repository": "Knuckles-Team/tuig",
        "source_sha": "4f53111e53f6179312995883f4f62c8bb584d502",
        "sha256": "da9eac532c8826ac1dfb57c9e1cc64cd68fd592ab849fd5cc9b53648ea94878f",
    },
    "axil": {
        "repository": "Knuckles-Team/axil",
        "source_sha": "cc2995d8f3a13aab2d534835befdc3ff5ac9157b",
        "sha256": "da9eac532c8826ac1dfb57c9e1cc64cd68fd592ab849fd5cc9b53648ea94878f",
    },
}
PAGES_WORKFLOW = "Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@main"


def _workflow() -> dict:
    parsed = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    # YAML 1.1 loaders treat the unquoted workflow key ``on`` as boolean.
    value = parsed.get("on", parsed.get(True))
    assert isinstance(value, dict)
    return {"document": parsed, "on": value}


def _client_caller_rows() -> dict[str, dict]:
    payload = json.loads(CLIENT_CALLER_FIXTURE.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    rows = {row["name"]: row for row in payload["callers"]}
    assert set(rows) == set(CLIENT_CALLER_EXPECTATIONS)
    return rows


def _assert_client_caller(name: str, row: dict) -> None:
    expected = CLIENT_CALLER_EXPECTATIONS[name]
    assert row["repository"] == expected["repository"]
    assert row["source_sha"] == expected["source_sha"]
    assert row["path"] == ".github/workflows/pages.yml"
    content = row["content"]
    assert hashlib.sha256(content.encode()).hexdigest() == row["sha256"]
    assert row["sha256"] == expected["sha256"]

    document = yaml.safe_load(content)
    assert isinstance(document, dict)
    jobs = document.get("jobs")
    assert isinstance(jobs, dict)
    pages_calls = [
        job
        for job in jobs.values()
        if isinstance(job, dict) and job.get("uses", "").startswith(PAGES_WORKFLOW.rsplit("@", 1)[0] + "@")
    ]
    assert len(pages_calls) == 1, f"{name} must have exactly one Pages reusable-workflow call"
    pages_call = pages_calls[0]
    assert pages_call["uses"] == PAGES_WORKFLOW, f"{name} must pin the caller pattern at @main"
    assert pages_call.get("with", {}).get("spec_dashboard_enabled") is True, (
        f"{name} must enable the shared spec dashboard"
    )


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
def test_client_callers_use_reusable_workflow():
    """Pinned current consumer workflows use the common Pages caller contract."""
    for name, row in _client_caller_rows().items():
        _assert_client_caller(name, row)


@pytest.mark.parametrize(
    ("replacement", "expected"),
    [
        ("Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@main", "@deadbeef"),
        ("spec_dashboard_enabled: true", "spec_dashboard_enabled: false"),
    ],
)
def test_client_caller_rejects_wrong_ref_or_missing_dashboard(replacement, expected):
    """The adoption check fails closed when a caller loses either contract input."""
    row = dict(_client_caller_rows()["tuig"])
    row["content"] = row["content"].replace(replacement, expected, 1)
    row["sha256"] = hashlib.sha256(row["content"].encode()).hexdigest()
    with pytest.raises(AssertionError):
        _assert_client_caller("tuig", row)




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
    for gone in ("mkdocs build", "spec_dashboard.py", "site/spec-delivery", "architecture_explorer/build.py", "render_repo_video"):
        assert gone not in text
    assert "--kind" in text and "front_site_kind.py" in text
    # a caller that still passes an old input must validate
    inputs = contract["on"]["workflow_call"]["inputs"]
    for old in ("spec_dashboard_enabled", "shared_theme_enabled", "connector_hub_enabled", "content_source"):
        assert old in inputs
