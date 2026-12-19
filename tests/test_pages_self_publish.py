"""The pipeline provider publishes redirects through its single Pages caller (PIPE-PAGES-R123)."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]


@pytest.mark.spec("PIPE-PAGES-R123")
def test_provider_calls_the_redirect_workflow_with_the_least_privileges_and_no_retired_input():
    workflow = yaml.safe_load((ROOT / ".github/workflows/pages.yml").read_text())
    job = workflow["jobs"]["deploy"]
    assert workflow["name"] == "Pages"
    assert job["uses"] == "./.github/workflows/pages_pipeline.yml"
    assert job["with"] == {"content_source": "pages"}
    assert job["permissions"] == {"contents": "read", "pages": "write", "id-token": "write"}


@pytest.mark.spec("PIPE-PAGES-R123")
def test_provider_deploys_on_version_tags():
    workflow = yaml.safe_load((ROOT / ".github/workflows/pages.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    assert triggers["push"] == {"tags": ["v*"]}
    assert "workflow_dispatch" in triggers


@pytest.mark.spec("PIPE-PAGES-R123")
def test_provider_retains_one_pages_publisher():
    workflows = list((ROOT / ".github/workflows").glob("*.yml"))
    callers = [path.name for path in workflows if "uses: ./.github/workflows/pages_pipeline.yml" in path.read_text()]
    deployers = [path.name for path in workflows if "uses: actions/deploy-pages@" in path.read_text()]
    assert callers == ["pages.yml"]
    assert deployers == ["pages_pipeline.yml"]


@pytest.mark.spec("PIPE-PAGES-R059")
def test_a_rerun_deploy_uploads_and_deploys_its_own_attempt_artifact():
    workflow = yaml.safe_load((ROOT / ".github/workflows/pages_pipeline.yml").read_text())
    steps = [step for job in workflow["jobs"].values() for step in job.get("steps", [])]
    upload = next(s for s in steps if "actions/upload-pages-artifact@" in s.get("uses", ""))
    deploy = next(s for s in steps if "actions/deploy-pages@" in s.get("uses", ""))
    assert upload["with"]["name"] == "github-pages-${{ github.run_attempt }}"
    assert deploy["with"]["artifact_name"] == upload["with"]["name"]


@pytest.mark.spec("PIPE-PAGES-R060")
def test_the_deploy_retries_once_and_fails_only_when_the_retry_fails():
    workflow = yaml.safe_load((ROOT / ".github/workflows/pages_pipeline.yml").read_text())
    job = next(
        j for j in workflow["jobs"].values() if any("deploy-pages@" in s.get("uses", "") for s in j.get("steps", []))
    )
    steps = job["steps"]
    deploys = [s for s in steps if "actions/deploy-pages@" in s.get("uses", "")]
    assert len(deploys) == 2
    first, retry = deploys
    assert first["continue-on-error"] is True
    assert "continue-on-error" not in retry
    assert retry["if"] == f"steps.{first['id']}.outcome == 'failure'"
    assert retry["with"] == first["with"]
    wait = next(s for s in steps if s.get("run") == "sleep 20")
    assert steps.index(first) < steps.index(wait) < steps.index(retry)
    assert wait["if"] == retry["if"]
    url = job["environment"]["url"]
    assert f"steps.{first['id']}.outputs.page_url" in url
    assert f"steps.{retry['id']}.outputs.page_url" in url
