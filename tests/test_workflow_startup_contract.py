"""A shared workflow must start in every caller: no dangling `needs`, no permission its callers withhold."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

WORKFLOW_DIR = Path(__file__).parents[1] / ".github/workflows"
WORKFLOWS = sorted(WORKFLOW_DIR.glob("*.yml"))
#: Jobs that publish or deploy and are reached only from callers that grant the write scope in the same file.
#: `npm` requests `id-token: write` for trusted publishing (PIPE-RELEASE-R033); its callers grant it beside the call.
PUBLISHING_JOBS = {
    "complete", "deploy", "npm", "publish", "publish-pages", "publish-pypi", "publish-release", "services",
}  # fmt: skip
CALLER_GRANT = {"contents": "read"}


def _called(path: Path) -> dict:
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    triggers = doc.get(True) or doc.get("on") or {}
    return doc if isinstance(triggers, dict) and "workflow_call" in triggers else {}


# spec: PIPE-GATES-R105
@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_needs_entry_names_a_defined_job(path: Path) -> None:
    jobs = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("jobs") or {}
    for name, job in jobs.items():
        needs = job.get("needs") or []
        for target in [needs] if isinstance(needs, str) else needs:
            assert target in jobs, f"{path.name}: job {name} needs undefined job {target}"


# spec: PIPE-GATES-R105
@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_a_nested_job_requests_no_permission_its_callers_withhold(path: Path) -> None:
    for name, job in (_called(path).get("jobs") or {}).items():
        permissions = job.get("permissions")
        if name in PUBLISHING_JOBS or not isinstance(permissions, dict):
            continue
        for scope, level in permissions.items():
            assert CALLER_GRANT.get(scope) == level, (
                f"{path.name}: job {name} requests {scope}: {level}, which a caller that grants "
                "only `contents: read` withholds, so GitHub would refuse to start the caller"
            )


# spec: PIPE-GATES-R107.3
def test_the_release_workflow_gates_and_uploads_the_first_try_report() -> None:
    """The shared Python release workflow runs the first-try gate before publish and ships the report."""
    document = yaml.safe_load((WORKFLOW_DIR / "python_pipeline.yml").read_text(encoding="utf-8"))
    inputs = (document.get("on", document.get(True)))["workflow_call"]["inputs"]
    assert inputs["first-try-gate"]["type"] == "boolean"
    assert inputs["first-try-gate"]["default"] is False
    jobs = document["jobs"]
    gate = jobs["first-try"]
    assert gate["if"] == "inputs.first-try-gate"
    assert gate["permissions"] == {"contents": "read"}
    steps = gate["steps"]
    checkout = next(step for step in steps if step.get("name") == "Checkout Repository")
    assert checkout["with"]["ref"] == "${{ github.sha }}"  # the report is read from the released commit itself
    runs = "\n".join(str(step.get("run", "")) for step in steps)
    assert "pipelines-hook mcp-first-try" in runs
    assert "--digest-out mcp-first-try-digest.json" in runs
    uploads = [step for step in steps if "upload-artifact" in str(step.get("uses", ""))]
    assert any("mcp-first-try" in str(step["with"].get("name", "")) for step in uploads)
    # publish is refused when the gate fails, and the report ships as a release asset.
    assert "first-try" in jobs["publish-pypi"]["needs"]
    assert jobs["publish-pypi"]["with"]["first-try-gate"] == "${{ inputs.first-try-gate }}"
    package = yaml.safe_load((WORKFLOW_DIR / "package_release.yml").read_text(encoding="utf-8"))["jobs"]
    publisher = next(step for step in package["publish"]["steps"] if step.get("name") == "Publish and release")
    assert publisher["with"]["release-assets"] == "${{ inputs.first-try-gate && 'mcp-first-try-*' || '' }}"


# spec: PIPE-GATES-R107.6
def test_the_first_try_job_installs_the_product_and_the_release_downloads_the_report() -> None:
    jobs = yaml.safe_load((WORKFLOW_DIR / "python_pipeline.yml").read_text(encoding="utf-8"))["jobs"]
    first = {step.get("name"): step for step in jobs["first-try"]["steps"]}
    names = [step.get("name") for step in jobs["first-try"]["steps"]]
    assert "uv sync --frozen" in first["Install the product that publishes arbora-evals"]["run"]
    assert names.index("Install the product that publishes arbora-evals") < names.index("Run mcp-first-try")
    assert first["Run mcp-first-try"]["env"]["GITHUB_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    package = yaml.safe_load((WORKFLOW_DIR / "package_release.yml").read_text(encoding="utf-8"))["jobs"]
    publish = [step.get("name") for step in package["publish"]["steps"]]
    download = next(step for step in package["publish"]["steps"] if step.get("name") == "Download the first-try report")
    assert download["with"] == {"name": "mcp-first-try", "path": "."}
    assert publish.index("Download the first-try report") < publish.index("Publish and release")
