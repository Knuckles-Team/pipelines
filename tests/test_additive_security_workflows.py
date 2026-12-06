"""The advisory security scans never block (PIPE-GATES-R111): pinned, least-privilege
workflows outside every release lane and gate set."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
WORKFLOWS = ROOT / ".github/workflows"
CODEQL = WORKFLOWS / "codeql.yml"
DEPENDENCY_REVIEW = WORKFLOWS / "dependency-review.yml"
SECURITY_WORKFLOWS = (CODEQL, DEPENDENCY_REVIEW)

#: The release and publish lanes of PIPE-GATES-R111. None of them may reference an advisory
#: security workflow, and the list fails loudly when a lane is renamed.
RELEASE_LANES = (
    "python_pipeline.yml",
    "npm_pipeline.yml",
    "container_pipeline.yml",
    "maturin_pipeline.yml",
    "pages.yml",
    "pages_pipeline.yml",
    "services_pipeline.yml",
    "release_bundle.yml",
    "release_drift.yml",
    "manage_pipelines.yml",
    "desktop_release_pipeline.yml",
    "org-site.yml",
    "consumer_import.yml",
    "connector_sdk_rebuild_pipeline.yml",
)

#: The eight blocking gates of PIPE-GATES-R001; an advisory workflow joins none of them.
BLOCKING_GATES = {"format", "hygiene", "secrets", "types", "tests-fast", "spec", "tests", "supply-chain"}

SHA = re.compile(r"^[0-9a-f]{40}$")
USE_LINE = re.compile(r"uses:\s*([^\s#]+)(?:\s*#\s*(.+?))?\s*$")


def _document(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _triggers(doc: dict) -> dict:
    # PyYAML reads the YAML 1.1 `on:` key as the boolean True.
    return doc.get(True) or doc.get("on") or {}


def _assert_pinned(path: Path) -> None:
    # The `# vX.Y.Z` comment is a YAML comment, so the pin is proved on the raw line.
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if "uses:" in line]
    assert lines, "a security workflow without steps proves nothing"
    for line in lines:
        match = USE_LINE.match(line.strip())
        assert match, f"an unparsable uses: entry: {line.strip()}"
        ref, comment = match.group(1), match.group(2)
        sha = ref.rsplit("@", 1)[-1]
        assert SHA.match(sha), f"an action is not pinned to a full commit SHA: {line.strip()}"
        assert comment and comment.startswith("v"), f"a pinned action has no version comment: {line.strip()}"


# spec: PIPE-GATES-R111.1
@pytest.mark.spec("PIPE-GATES-R111.1")
def test_the_codeql_workflow_is_pinned_least_privilege_and_scheduled() -> None:
    doc = _document(CODEQL)
    triggers = _triggers(doc)
    assert "pull_request" in triggers
    assert (triggers.get("push") or {}).get("branches") == ["main"]
    schedules = triggers.get("schedule") or []
    assert schedules and all("cron" in entry for entry in schedules)
    assert doc.get("permissions") == {"contents": "read"}
    job = next(iter((doc.get("jobs") or {}).values()))
    assert job["permissions"] == {"contents": "read", "security-events": "write"}
    languages = {item["language"] for item in job["strategy"]["matrix"]["include"]}
    assert languages == {"python", "javascript-typescript"}
    _assert_pinned(CODEQL)


# spec: PIPE-GATES-R111.2
@pytest.mark.spec("PIPE-GATES-R111.2")
def test_the_dependency_review_workflow_is_pinned_least_privilege_and_pr_only() -> None:
    doc = _document(DEPENDENCY_REVIEW)
    assert set(_triggers(doc)) == {"pull_request"}
    assert doc.get("permissions") == {"contents": "read", "pull-requests": "write"}
    job = next(iter((doc.get("jobs") or {}).values()))
    assert job["permissions"] == {"contents": "read", "pull-requests": "write"}
    reviews = [step for step in job.get("steps") or [] if "dependency-review-action" in str(step.get("uses", ""))]
    assert len(reviews) == 1, "the workflow must run the dependency review action exactly once"
    assert reviews[0]["with"]["warn-only"] is True, "the advisory review must always complete"
    _assert_pinned(DEPENDENCY_REVIEW)


# spec: PIPE-GATES-R111
@pytest.mark.spec("PIPE-GATES-R111")
def test_no_release_lane_or_gate_set_references_the_advisory_workflows() -> None:
    for name in RELEASE_LANES:
        path = WORKFLOWS / name
        assert path.exists(), f"the release-lane list is stale: {name} is missing"
        text = path.read_text(encoding="utf-8")
        for workflow in SECURITY_WORKFLOWS:
            assert workflow.name not in text, f"{name} references the advisory workflow {workflow.name}"
    gate_sets = tomllib.loads((ROOT / "pipelines_hooks" / "gate_sets.toml").read_text(encoding="utf-8"))
    assert set(gate_sets["blocking"]) == BLOCKING_GATES
    for key in ("blocking", "fast", "full"):
        assert not any("codeql" in gate or "dependency-review" in gate for gate in gate_sets[key])


# spec: PIPE-GATES-R111.3
@pytest.mark.spec("PIPE-GATES-R111.3")
def test_the_security_workflows_are_not_reusable_and_not_required() -> None:
    for path in SECURITY_WORKFLOWS:
        assert "workflow_call" not in _triggers(_document(path)), f"{path.name} must not be a reusable workflow"
    ci = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    for path in SECURITY_WORKFLOWS:
        assert path.name not in ci, f"ci.yml must not wire {path.name} into the required checks"
