"""PIPE-RELEASE-R034.4: the release-train lane refuses red, batches no week, and tags only on green."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows" / "release_train.yml"
STRING_INPUTS = {
    "branch",
    "ci-workflow",
    "version-config",
    "contract-ref",
    "max-unreleased-days",
    "ci-timeout-minutes",
    "build-command",
    "publish-command",
}


def _load() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


# spec: PIPE-RELEASE-R034.4
def test_the_lane_declares_its_inputs_and_runs_only_when_called() -> None:
    # spec: PIPE-RELEASE-R034.4
    document = _load()
    triggers = document[True] if True in document else document["on"]
    assert set(triggers) == {"workflow_call"}
    assert document["permissions"] == {}
    inputs = triggers["workflow_call"]["inputs"]
    assert set(inputs) == STRING_INPUTS | {"manage-version", "publish"}
    assert all(inputs[name]["type"] == "string" for name in STRING_INPUTS)
    assert inputs["manage-version"]["type"] == "boolean" and inputs["manage-version"]["default"] is True
    assert inputs["publish"]["type"] == "boolean" and inputs["publish"]["default"] is False
    assert inputs["branch"]["default"] == "main"
    assert inputs["ci-workflow"]["default"] == "ci.yml"
    assert inputs["version-config"]["default"] == ".config/bumpversion.cfg"
    assert inputs["max-unreleased-days"]["default"] == "8"


# spec: PIPE-RELEASE-R034.3
def test_select_refuses_a_red_tip_and_a_batch_older_than_one_week() -> None:
    # spec: PIPE-RELEASE-R034.3
    document = _load()
    select = document["jobs"]["select"]
    # Select reads git only; the green verdict belongs to the publishing job, which the
    # startup contract keeps inside the caller's contents: read grant.
    assert select["permissions"] == {"contents": "read"}
    runs = "\n".join(step.get("run", "") for step in select["steps"])
    # The batch invariant, in the lane's own words.
    assert "a release never batches more than one week of main" in runs
    assert "max-unreleased-days" in runs
    assert "REFUSING the cut" in runs
    outputs = select["outputs"]
    assert set(outputs) == {"sha", "last-tag", "unreleased", "empty"}
    # A red or unconcluded tip is refused, never released around: the publish job reads the
    # verdict before its first write step.
    publish = document["jobs"]["publish"]
    steps = {step["name"]: step for step in publish["steps"]}
    order = list(steps)
    assert order.index("Refuse a red or moved tip") < order.index("Bump the version with bump2version")
    guard = steps["Refuse a red or moved tip"]["run"]
    assert 'select(.head_branch == $b and .conclusion == "success")' in guard
    assert "REFUSING the cut" in guard
    assert "moved to $tip after the train selected" in guard


# spec: PIPE-RELEASE-R034.2
def test_plan_computes_the_kind_the_version_and_the_notes() -> None:
    # spec: PIPE-RELEASE-R034.2
    document = _load()
    plan = document["jobs"]["plan"]
    assert plan["needs"] == "select"
    runs = "\n".join(step.get("run", "") for step in plan["steps"])
    assert "release_train_version.py kind" in runs
    assert "release_train_version.py next" in runs
    assert "release_train_notes.py" in runs
    # The lane records no state: the index decides what was already released.
    assert "https://pypi.org/pypi/" in runs
    assert plan["outputs"]["skip"].startswith("${{ steps.plan.outputs.skip }}")
    uploads = [step for step in plan["steps"] if step.get("uses", "").startswith("actions/upload-artifact")]
    assert uploads and uploads[0]["with"]["name"] == "release-notes"


# spec: PIPE-RELEASE-R034.2
def test_the_cut_tags_only_after_the_bump_commit_is_green() -> None:
    # spec: PIPE-RELEASE-R034.2
    # spec: PIPE-RELEASE-R034.5
    document = _load()
    cut = document["jobs"]["publish"]
    assert cut["needs"] == ["select", "plan"]
    assert cut["permissions"] == {"contents": "write", "actions": "write"}
    steps = {step["name"]: step for step in cut["steps"]}
    order = list(steps)
    assert order.index("Bump the version with bump2version") < order.index("Push the bump commit")
    assert order.index("Push the bump commit") < order.index("Wait for the bump commit's CI")
    assert order.index("Wait for the bump commit's CI") < order.index("Push the release tag")
    assert order.index("Push the release tag") < order.index("Publish the cut")
    bump = steps["Bump the version with bump2version"]["run"]
    assert "bump2version" in bump and "--new-version" in bump and '--tag-name "v$VERSION"' in bump
    wait = steps["Wait for the bump commit's CI"]["run"]
    assert "the tag is not pushed" in wait
    tag = steps["Push the release tag"]["run"]
    assert "refs/tags/v$VERSION" in tag
    publish = steps["Publish the cut"]
    assert publish["if"] == "inputs.publish && inputs.publish-command != ''"
    env = publish["env"]
    assert {"PUBLISH_COMMAND", "TRAIN_VERSION", "TRAIN_KIND", "GH_TOKEN"} <= set(env)
    assert env["GH_TOKEN"] == "${{ github.token }}"


# spec: PIPE-RELEASE-R034
def test_the_train_composes_the_three_jobs_in_order() -> None:
    # spec: PIPE-RELEASE-R034
    document = _load()
    jobs = document["jobs"]
    # The rollup is the composed lane: select feeds plan, plan and select feed publish.
    assert list(jobs) == ["select", "plan", "publish"]
    assert jobs["plan"]["needs"] == "select"
    assert jobs["publish"]["needs"] == ["select", "plan"]
    # The batch limit is the lane's own invariant, declared once and refused in the lane's words.
    runs = "\n".join(step.get("run", "") for step in jobs["select"]["steps"])
    assert "max-unreleased-days" in runs
    assert "REFUSING the cut" in runs
    # The green verdict is read before the publish job's first write step.
    steps = [step["name"] for step in jobs["publish"]["steps"]]
    assert steps.index("Refuse a red or moved tip") < steps.index("Bump the version with bump2version")


# spec: PIPE-RELEASE-R034.4
def test_manage_version_false_hands_the_whole_record_to_the_caller() -> None:
    # spec: PIPE-RELEASE-R034.4
    document = _load()
    cut = document["jobs"]["publish"]
    gated = {step["name"]: step.get("if", "") for step in cut["steps"] if step.get("if")}
    for name in (
        "Bump the version with bump2version",
        "Push the bump commit",
        "Wait for the bump commit's CI",
        "Push the release tag",
    ):
        assert gated[name] == "inputs.manage-version", name
    assert "inputs.manage-version || (inputs.publish && inputs.publish-command != '')" in cut["if"]
    # The train never merges a pull request and never bypasses main integrity.
    runs = "\n".join(step.get("run", "") for step in cut["steps"])
    assert "gh pr merge" not in runs
    assert "never bypasses main integrity" in runs
