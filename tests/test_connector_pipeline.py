"""The central connector pipeline and its one caller template (PIPE-RELEASE-R018)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
CENTRAL = ROOT / ".github/workflows/connector_pipeline.yml"
CALLER = ROOT / "templates/workflows/connector.yml"
TAG = "github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')"
MAIN = "github.event_name == 'push' && github.ref == 'refs/heads/main'"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _on(document: dict) -> dict:
    return document.get(True, document.get("on"))


def _jobs() -> dict:
    return _load(CENTRAL)["jobs"]


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_central_pipeline_routes_each_event_to_its_jobs() -> None:
    jobs = _jobs()
    assert jobs["pr"]["if"] == "github.event_name == 'pull_request'"
    assert jobs["pr"]["uses"].endswith("/connector_pr_pipeline.yml@main")
    for name, workflow in (("org-site", "notify_org_site"), ("main", "main_pipeline")):
        assert jobs[name]["if"] == MAIN
        assert jobs[name]["uses"].endswith(f"/{workflow}.yml@main")
    assert jobs["main"]["with"]["backward-python"] == "${{ inputs.backward-python }}"
    assert _on(_load(CENTRAL))["workflow_call"]["inputs"]["backward-python"]["default"] == "3.12"
    rebuild = jobs["sdk-rebuild"]
    assert rebuild["uses"].endswith("/connector_sdk_rebuild_pipeline.yml@main")
    for event in ("schedule", "repository_dispatch", "workflow_dispatch"):
        assert f"github.event_name == '{event}'" in rebuild["if"]


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_a_main_push_publishes_only_a_planned_release_and_a_v_tag_publishes() -> None:
    jobs = _jobs()
    publishers = {
        "publish-pypi": "python_pipeline",
        "publish-docker": "container_pipeline",
        "publish-pages": "pages_pipeline",
    }
    for name, workflow in publishers.items():
        assert jobs[name]["uses"].endswith(f"/{workflow}.yml@main")
        condition = jobs[name]["if"]
        assert TAG in condition, name
        # The only other route is a tag the green main run created. The Pages job also runs on a manual dispatch from
        # main, because it publishes redirects only and no package (PIPE-PAGES-R123).
        if name == "publish-pages":
            assert "github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'" in condition
        else:
            assert "refs/heads/main" not in condition
        assert "needs.release-plan.outputs.tag != ''" in condition, name
    assert jobs["publish-pypi"]["with"]["require-tag"] is True
    assert jobs["publish-docker"]["needs"] == ["publish-pypi", "release-plan"]
    assert "needs.publish-pypi.result == 'success'" in jobs["publish-docker"]["if"]
    for name in ("pr", "org-site", "main", "sdk-rebuild"):
        assert jobs[name]["uses"].split("/")[-1].split("@")[0] not in {f"{w}.yml" for w in publishers.values()}


def _ancestors(jobs: dict, name: str) -> set[str]:
    needs = jobs[name].get("needs", [])
    needs = [needs] if isinstance(needs, str) else list(needs)
    found = set(needs)
    for parent in needs:
        found |= _ancestors(jobs, parent)
    return found


@pytest.mark.spec("PIPE-RELEASE-R018.2")
def test_every_publish_needs_the_full_gate_on_the_tagged_commit() -> None:
    jobs = _jobs()
    gate = jobs["release-gate"]
    assert gate["if"] == TAG
    assert gate["uses"].endswith("/main_pipeline.yml@main")
    assert gate["with"] == jobs["main"]["with"]
    assert not any(scope == "write" for scope in gate["permissions"].values())
    publishers = {name for name in jobs if name.startswith("publish-")}
    assert publishers == {"publish-pypi", "publish-docker", "publish-pages"}
    for name in publishers:
        assert {"release-gate", "release-plan", "main"} <= _ancestors(jobs, name), name
        # A publish never runs past a failed gate: no always()/failure() override in its condition.
        assert "always()" not in jobs[name]["if"] and "failure()" not in jobs[name]["if"], name
    for name in ("publish-pypi", "publish-pages"):
        condition = jobs[name]["if"]
        assert f"{TAG} && needs.release-gate.result == 'success'" in condition, name
        assert "needs.release-plan.result == 'success'" in condition, name
    # A refused image blocks the release before its tag, and Pages follow a planned release once it is published.
    assert "image-required" in jobs["publish-pypi"]["needs"]
    assert jobs["publish-pypi"]["if"].count("needs.image-required.result != 'failure'") == 2
    assert (
        "needs.release-plan.outputs.tag != '' && needs.publish-pypi.result == 'success'" in jobs["publish-pages"]["if"]
    )
    main_tests = _load(ROOT / ".github/workflows/main_pipeline.yml")["jobs"]
    assert {"tests", "backward", "supply-chain"} <= set(main_tests)
    for job in main_tests.values():
        assert "refs/tags" not in str(job.get("if", "")), "the main suite runs on the tag too"


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_container_pipeline_publishes_on_main_or_a_v_tag_ref() -> None:
    text = (ROOT / ".github/workflows/container_pipeline.yml").read_text(encoding="utf-8")
    assert "startsWith(github.ref, 'refs/tags/v')" in text
    assert "github.ref == 'refs/heads/main' && " not in text.replace("(github.ref == 'refs/heads/main' ||", "")


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_central_pipeline_has_ci_required_and_read_only_workflow_permissions() -> None:
    document = _load(CENTRAL)
    assert document["permissions"] == {"contents": "read"}
    required = document["jobs"]["ci-required"]
    assert required["name"] == "CI required"
    assert required["if"] == "always()"
    routed = set(document["jobs"]) - {"ci-required"}
    assert set(required["needs"]) == routed
    writers = {
        name
        for name, job in document["jobs"].items()
        if any(scope == "write" for scope in job.get("permissions", {}).values())
    }
    assert writers == {"publish-pypi", "publish-pages"}
    assert document["jobs"]["release-plan"]["permissions"] == {"contents": "read"}
    text = CENTRAL.read_text(encoding="utf-8")
    assert "pull_request_target" not in text and "secrets: inherit" not in text


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_one_caller_template_triggers_every_route_without_top_level_write() -> None:
    document = _load(CALLER)
    triggers = _on(document)
    assert set(triggers) == {"pull_request", "push", "schedule", "repository_dispatch", "workflow_dispatch"}
    assert triggers["push"]["branches"] == ["main"] and triggers["push"]["tags"] == ["v*"]
    assert triggers["repository_dispatch"]["types"] == ["sdk-release"]
    assert document["permissions"] == {}
    pipeline = document["jobs"]["pipeline"]
    assert pipeline["uses"] == "Knuckles-Team/pipelines/.github/workflows/connector_pipeline.yml@main"
    assert pipeline["permissions"] == {
        "contents": "write",
        "pages": "write",
        "id-token": "write",
    }
    assert "pull_request_target" not in CALLER.read_text(encoding="utf-8")
    assert "inherit" not in CALLER.read_text(encoding="utf-8")
    required = document["jobs"]["ci-required"]
    assert required["name"] == "CI required" and required["needs"] == ["pipeline"]


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_caller_passes_exactly_the_secrets_the_central_workflow_declares() -> None:
    declared = set(_on(_load(CENTRAL))["workflow_call"]["secrets"])
    passed = set(_load(CALLER)["jobs"]["pipeline"]["secrets"])
    assert passed == declared
    inputs = set(_on(_load(CENTRAL))["workflow_call"]["inputs"])
    assert set(_load(CALLER)["jobs"]["pipeline"]["with"]) <= inputs


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_no_release_job_no_git_token_and_no_branch_push() -> None:
    document = _load(CENTRAL)
    assert {"release", "release-sync"}.isdisjoint(document["jobs"])
    workflow_call = _on(document)["workflow_call"]
    assert "release" not in workflow_call["inputs"] and "GIT_TOKEN" not in workflow_call["secrets"]
    assert "GIT_TOKEN" not in CENTRAL.read_text(encoding="utf-8")
    assert "GIT_TOKEN" not in CALLER.read_text(encoding="utf-8")
    caller = _load(CALLER)
    assert "release" not in _on(caller)["workflow_dispatch"]["inputs"]
    assert "release" not in caller["jobs"]["pipeline"]["with"]
    for job in document["jobs"].values():
        for step in job.get("steps", []):
            assert "git push" not in step.get("run", "")


@pytest.mark.spec("PIPE-RELEASE-R018")
def test_publish_stamps_the_tag_version_before_any_release_check() -> None:
    jobs = _jobs()
    assert jobs["publish-pypi"]["with"]["stamp-version-from-tag"] is True
    assert jobs["publish-docker"]["with"]["stamp_version_from_tag"] is True
    for workflow, key, anchor in (
        ("package_release.yml", "build", "Verify release version"),
        ("container_pipeline.yml", "publish-docker", "Validate reviewed release repair request"),
    ):
        steps = _load(ROOT / ".github/workflows" / workflow)["jobs"][key]["steps"]
        names = [step.get("name") for step in steps]
        stamp = steps[names.index("Stamp the tag version")]
        assert names.index("Stamp the tag version") < names.index(anchor)
        assert "startsWith(github.ref, 'refs/tags/v')" in stamp["if"]
        assert 'pipelines-connector version --root . set "$version"' in stamp["run"]


@pytest.mark.spec("PIPE-RELEASE-R012.2")
def test_a_container_deployed_connector_cannot_release_without_an_image() -> None:
    jobs = _jobs()
    guard = jobs["image-required"]
    assert (
        guard["if"]
        == f"${{{{ !cancelled() && !inputs.container-enabled && ({TAG} || needs.release-plan.outputs.tag != '') }}}}"
    )
    assert "&& inputs.container-enabled &&" in jobs["publish-docker"]["if"]
    run = guard["steps"][0]["run"]
    assert "hub.docker.com/v2/repositories/${DOCKER_USER}/${REPO_NAME}/" in run
    assert "200)" in run and "exit 1" in run
    assert "image-required" in jobs["ci-required"]["needs"]


@pytest.mark.spec("PIPE-RELEASE-R018.3")
def test_a_green_version_bump_tags_and_publishes_in_the_same_run() -> None:
    jobs = _jobs()
    tag = jobs["release-plan"]
    # Only a main push, only after the full main suite passed on that exact commit.
    assert tag["if"].startswith(MAIN) and "main" in tag["needs"]
    assert tag["permissions"] == {"contents": "read"}
    assert tag["outputs"]["tag"] == "${{ steps.tag.outputs.tag }}"
    steps = {step["name"]: step for step in tag["steps"]}
    assert steps["Checkout the pushed commit"]["with"]["ref"] == "${{ github.sha }}"
    assert steps["Checkout the tag script"]["with"]["ref"] == "${{ job.workflow_sha }}"
    run = steps["Plan the tag of a new green version"]
    assert run["env"]["GH_TOKEN"] == "${{ github.token }}" and run["env"]["SHA"] == "${{ github.sha }}"
    assert "scripts/release_autotag.py" in run["run"]
    # The run publishes the planned tag: it stands in for github.ref downstream.
    assert jobs["publish-pypi"]["with"]["release-tag"] == "${{ needs.release-plan.outputs.tag }}"
    assert jobs["publish-docker"]["with"]["release_tag"] == "${{ needs.release-plan.outputs.tag }}"
    python = _load(ROOT / ".github/workflows/python_pipeline.yml")
    assert _on(python)["workflow_call"]["inputs"]["release-tag"]["default"] == ""
    package = _load(ROOT / ".github/workflows/package_release.yml")
    assert python["jobs"]["publish-pypi"]["with"]["release-tag"] == "${{ inputs.release-tag }}"
    steps = {step.get("name"): step for step in package["jobs"]["build"]["steps"]}
    assert "inputs.release-tag" in steps["Require a release tag"]["env"]["REF"]
    assert steps["Stamp the tag version"]["env"]["REF_NAME"] == "${{ inputs.release-tag || github.ref_name }}"
    assert "inputs.release-tag" in steps["Verify release version"]["with"]["ref"]
    action = _load(ROOT / ".github/actions/verify-release-version/action.yml")
    assert action["inputs"]["ref"]["default"] == ""
    assert action["runs"]["steps"][0]["env"]["RELEASE_REF"] == "${{ inputs.ref || github.ref }}"


@pytest.mark.spec("PIPE-RELEASE-R018.4")
def test_release_plan_runs_only_after_every_check_of_the_commit_succeeded() -> None:
    jobs = _jobs()
    tag = jobs["release-plan"]
    # Every main-push job of the run is a need; the condition is the implicit success() of all
    # needs, never always()/failure()/cancelled() and never a skipped need.
    assert set(tag["needs"]) == {"org-site", "main"}
    for token in ("always()", "failure()", "cancelled()"):
        assert token not in tag["if"]
    assert tag["if"].startswith(MAIN)
    for need in ("org-site", "main"):
        assert f"needs.{need}.result == 'success'" in tag["if"]
    assert tag["permissions"] == {"contents": "read"}
    # Checks of other workflows on the same commit are refused by the script, never tagged red.
    script = (ROOT / "scripts/release_autotag.py").read_text(encoding="utf-8")
    assert "check-runs" in script


@pytest.mark.spec("PIPE-RELEASE-R018.4")
def test_no_job_asks_for_a_permission_the_caller_does_not_grant() -> None:
    caller = yaml.safe_load((ROOT / "templates/workflows/connector.yml").read_text(encoding="utf-8"))
    order = {"none": 0, "read": 1, "write": 2}
    deepest = 0

    def check(workflow: str, granted: dict[str, str], depth: int) -> None:
        # GitHub refuses the whole run at its start when any nested job asks for more than its caller has,
        # also a job whose condition is false.
        nonlocal deepest
        deepest = max(deepest, depth)
        document = yaml.safe_load((ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8"))
        for name, job in document["jobs"].items():
            asked = job.get("permissions", document.get("permissions", granted))
            for scope, level in asked.items():
                assert order[level] <= order[granted.get(scope, "none")], f"{workflow} {name} asks {scope}: {level}"
            nested = re.fullmatch(r"Knuckles-Team/pipelines/\.github/workflows/([\w-]+\.yml)@main", job.get("uses", ""))
            assert nested or "uses" not in job, f"{workflow} {name} calls {job.get('uses')}"
            if nested:
                check(nested[1], asked, depth + 1)

    check("connector_pipeline.yml", caller["jobs"]["pipeline"]["permissions"], 2)
    # Caller, connector_pipeline, connector_pr_pipeline, gates_pipeline, privacy_pipeline; GitHub allows ten levels.
    assert deepest == 5


@pytest.mark.spec("PIPE-RELEASE-R018.4")
def test_every_release_needs_the_full_gates_on_its_files() -> None:
    jobs = _jobs()
    judge, gates = jobs["release-judge"], jobs["release-gates"]
    # Both ways to a release are judged: a pushed tag and the planned tag of a main push.
    assert TAG in judge["if"] and "needs.release-plan.outputs.tag != ''" in judge["if"]
    assert judge["outputs"]["gated"] == "${{ steps.judge.outputs.gated }}"
    assert judge["steps"][0]["with"]["ref"] == "${{ job.workflow_sha }}"
    assert "release_autotag.py --gated" in judge["steps"][1]["run"]
    # The gates of a pull request, on every file, with the caller's own settings; the suite ran already.
    assert gates["needs"] == ["release-judge"] and "outputs.gated == 'false'" in gates["if"]
    assert gates["uses"] == jobs["pr"]["uses"] and gates["secrets"] == jobs["pr"]["secrets"]
    assert gates["with"] == {**jobs["pr"]["with"], "test-scope": "", "all-files": True}
    called = _load(ROOT / ".github/workflows/connector_pr_pipeline.yml")
    assert _on(called)["workflow_call"]["inputs"]["all-files"]["default"] is False
    assert called["jobs"]["gates"]["with"]["all-files"] == "${{ inputs.all-files }}"
    # The script looks for the names these jobs give their check.
    assert called["jobs"]["gates"]["name"] == "gates"
    assert _load(ROOT / ".github/workflows/gates_pipeline.yml")["jobs"]["gates"]["name"] == "gates"
    assert gates["name"] == "release-gates"
    # Neither package nor pages go out without a green answer; the image follows the package.
    passed = (
        "needs.release-judge.result == 'success' && "
        "(needs.release-judge.outputs.gated == 'true' || needs.release-gates.result == 'success')"
    )
    for name, routes in (("publish-pypi", 2), ("publish-pages", 1)):
        assert {"release-judge", "release-gates"} <= set(jobs[name]["needs"]), name
        assert jobs[name]["if"].count(passed) == routes, name
    assert "needs.publish-pypi.result == 'success'" in jobs["publish-docker"]["if"]
