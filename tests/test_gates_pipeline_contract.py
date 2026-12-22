"""Contracts for the shared gates workflow, require-tag and the fast-tests hook (PIPE-RELEASE-R007)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.cli import GATES
from tests.hooks.conftest import HOOK_REPOSITORY

WORKFLOWS = Path(__file__).parents[1] / ".github/workflows"
GATES_WORKFLOW = WORKFLOWS / "gates_pipeline.yml"
PYTHON_WORKFLOW = WORKFLOWS / "python_pipeline.yml"
PACKAGE_WORKFLOW = PYTHON_WORKFLOW.with_name("package_release.yml")
SKIP_TEMPLATE = Path(__file__).parents[1] / "templates/workflows/gates-skip.yml"

EXPECTED_INPUTS = {
    "python-version", "config", "ci-config", "test-scope", "src-root", "runner", "rust",
    "rust-manifest-path", "all-files",
    "extra-manual-hooks", "stages", "skip-hooks", "setup-command", "uv-cache-local-path", "spec-hooks", "timeout-minutes", "scanners", "pr-text-strict", "test-shards",
}  # fmt: skip


def _on(path: Path) -> dict:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    return document.get(True, document.get("on"))


def _require_tag_script() -> str:
    steps = yaml.safe_load(PACKAGE_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
    return next(step for step in steps if step.get("name") == "Require a release tag")["run"]


def _run_guard(ref: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "-c", _require_tag_script()],
        env={"REF": ref, "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )


# spec: PIPE-RELEASE-R007.1
def test_gates_workflow_inputs_all_default() -> None:
    inputs = _on(GATES_WORKFLOW)["workflow_call"]["inputs"]
    assert set(inputs) == EXPECTED_INPUTS
    assert all(not spec["required"] and "default" in spec for spec in inputs.values())
    # The identity catalog is the one secret of the gate workflow (PIPE-GATES-R016.42), and it is optional.
    assert _on(GATES_WORKFLOW)["workflow_call"]["secrets"] == {"PROHIBITED_IDENTITY_CATALOG": {"required": False}}


# spec: PIPE-RELEASE-R007.1
def test_gates_workflow_forwards_optional_uv_cache_path() -> None:
    inputs = _on(GATES_WORKFLOW)["workflow_call"]["inputs"]
    cache_input = inputs["uv-cache-local-path"]
    assert cache_input["required"] is False
    assert cache_input["type"] == "string" and cache_input["default"] == ""
    steps = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gates"]["steps"]
    install = next(step for step in steps if step.get("name") == "Install uv")
    assert install["with"]["cache-local-path"] == "${{ steps.persist.outputs.uv-cache || inputs.uv-cache-local-path }}"
    assert install["with"]["enable-cache"] == "${{ steps.persist.outputs.enabled != 'true' }}"
    assert "uv.lock" in install["with"]["cache-dependency-glob"]


# spec: PIPE-RELEASE-R007.2
def test_gates_workflow_scopes_to_the_diff_and_caps_time() -> None:
    text = GATES_WORKFLOW.read_text(encoding="utf-8")
    document = yaml.safe_load(text)
    job = document["jobs"]["gates"]
    assert job["timeout-minutes"] == "${{ inputs.timeout-minutes }}"
    assert _on(GATES_WORKFLOW)["workflow_call"]["inputs"]["timeout-minutes"]["default"] == 15
    assert "--from-ref" in text and "--to-ref" in text and "--all-files" in text
    assert "for stage in $STAGES" in text and '--hook-stage "$stage"' in text
    assert "pr-test-scope" in text and "fetch-depth: 0" in text
    assert "pipelines-hook" in text and "job.workflow_sha" in text
    # The copyable caller block cancels only superseded pull request runs; a
    # main run is never cancelled mid-build, so every landed train gets a verdict.
    assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in text
    assert "cancel-in-progress: true" not in text


# spec: PIPE-RELEASE-R007.3
def test_require_tag_defaults_off_and_guards_the_publish_step() -> None:
    document = yaml.safe_load(PACKAGE_WORKFLOW.read_text(encoding="utf-8"))
    spec = _on(PYTHON_WORKFLOW)["workflow_call"]["inputs"]["require-tag"]
    assert spec["default"] is False and spec["required"] is False
    steps = document["jobs"]["build"]["steps"]
    first = next(step for step in steps if step.get("name") == "Require a release tag")
    assert steps.index(first) < next(
        i for i, step in enumerate(steps) if "uses" in step and "build-python-package" in step["uses"]
    )
    assert first["name"] == "Require a release tag" and first["if"] == "inputs.require-tag"
    # existing inputs unchanged
    assert {"runtime-profiles", "web-assets"} <= set(_on(PYTHON_WORKFLOW)["workflow_call"]["inputs"])


# spec: PIPE-RELEASE-R007.4
def test_require_tag_refuses_a_branch_ref_and_names_it() -> None:
    refused = _run_guard("refs/heads/main")
    assert refused.returncode == 1
    assert "refs/heads/main" in refused.stdout
    assert _run_guard("refs/tags/v1.2.3").returncode == 0
    nightly = _run_guard("refs/tags/nightly")
    assert nightly.returncode == 1
    assert "refs/tags/nightly" in nightly.stdout


# spec: PIPE-RELEASE-R007.5
def test_gates_logs_scope_before_running_tests() -> None:
    text = GATES_WORKFLOW.read_text(encoding="utf-8")
    scope = text.index('scope="$(uvx')
    evidence = text.index('echo "pr-test-scope: $scope"', scope)
    dispatch = text.index('case "$scope"', evidence)
    assert scope < evidence < dispatch


def test_skip_template_is_the_inverse_of_the_documented_ignore_list() -> None:
    skip = yaml.safe_load(SKIP_TEMPLATE.read_text(encoding="utf-8"))
    paths = set(_on(SKIP_TEMPLATE)["pull_request"]["paths"])
    header = GATES_WORKFLOW.read_text(encoding="utf-8")
    assert all(path.strip("'") in header for path in paths)
    assert skip["jobs"]["gates"]["name"] == "gates / gates"


def test_fast_tests_is_a_pre_push_published_gate() -> None:
    assert GATES["fast-tests"] == "pipelines_hooks.ci_replica.fast_tests"
    hooks = {
        hook["id"]: hook
        for hook in yaml.safe_load((HOOK_REPOSITORY / ".pre-commit-hooks.yaml").read_text(encoding="utf-8"))
    }
    assert hooks["fast-tests"]["stages"] == ["pre-push"]
    assert hooks["fast-tests"]["entry"] == "pipelines-hook fast-tests"


def test_spec_trailers_is_skipped_on_push_only() -> None:
    steps = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gates"]["steps"]
    hooks = [step for step in steps if str(step.get("name", "")).startswith("pre-commit")]
    assert hooks
    for step in hooks:
        assert 'EVENT_NAME" == "push"' in step["run"]
        assert "spec-trailers" in step["run"]


def _gates_steps() -> list[dict]:
    return yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gates"]["steps"]


#: Steps that build, test or scan code: a spec or docs only change never runs them.
_CODE_ONLY_STEPS = (
    "Install the pinned jscpd compiler", "Fetch the scanner recipes", "Restore the scanner toolchain",
    "Build the pinned scanners and put them on PATH", "Caller setup", "pre-commit (extra manual hooks)",
    "Affected tests",
)  # fmt: skip


# spec: PIPE-RELEASE-R007.9
def test_gates_workflow_routes_each_change_scope_to_its_gates() -> None:
    steps = _gates_steps()
    names = [step.get("name") for step in steps]
    scope = next(step for step in steps if step.get("id") == "scope")
    assert names.index("Install uv") < names.index("Classify the change") < names.index("Install Rust toolchain")
    assert "pipelines-hook change-scope" in scope["run"] and "--force-full" in scope["run"]
    assert 'EVENT_NAME" != "pull_request"' in scope["run"] and 'ALL_FILES" == "true"' in scope["run"]
    by_name = {step.get("name"): step for step in steps}
    for name in _CODE_ONLY_STEPS:
        assert "steps.scope.outputs.scope != 'spec'" in by_name[name]["if"], name
    rust = by_name["Install Rust toolchain"]["if"]
    assert "steps.scope.outputs.scope == 'full'" in rust and "steps.scope.outputs.rust == 'true'" in rust
    for name in ("pre-commit (commit and pre-push stages)", "CI-only gates"):
        step = by_name[name]
        assert "if" not in step, name
        assert step["env"]["SCOPE_SKIP"] == "${{ steps.scope.outputs.skip-hooks }}"
        assert 'SKIP="${SKIP:+$SKIP,}$SCOPE_SKIP"' in step["run"]


# spec: PIPE-RELEASE-R007.11
def test_docs_only_paths_is_removed_for_the_default_scope() -> None:
    inputs = _on(GATES_WORKFLOW)["workflow_call"]["inputs"]
    assert "docs-only-paths" not in inputs
    assert inputs["spec-hooks"]["default"] == ""
    assert "docs-only-paths" not in GATES_WORKFLOW.read_text(encoding="utf-8")
    template = (Path(__file__).parents[1] / "templates/workflows/ci.yml").read_text(encoding="utf-8")
    assert "docs-only-paths" not in template and "change_scope.yml@main" in template
    assert 'case "$r" in failure|cancelled)' in template
    outputs = _on(WORKFLOWS / "change_scope.yml")["workflow_call"]["outputs"]
    assert set(outputs) == {"scope", "code", "spec", "docs", "python", "rust", "frontend", "ci", "deps"}


# spec: PIPE-RELEASE-R007.12
def test_gates_workflow_names_each_not_applicable_gate() -> None:
    report = next(step for step in _gates_steps() if step.get("name") == "Report gates not applicable to this change")
    assert report["if"] == "steps.scope.outputs.scope == 'spec'"
    for gate in ("build", "tests", "scanners"):
        assert f"{gate}: not applicable: spec/docs-only change" in report["run"]


def test_ci_only_gates_run_from_their_own_file_and_skip_when_absent() -> None:
    inputs = _on(GATES_WORKFLOW)["workflow_call"]["inputs"]
    assert inputs["ci-config"]["default"] == ".config/ci-gates.yaml"
    steps = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gates"]["steps"]
    step = next(step for step in steps if step.get("name") == "CI-only gates")
    assert '--config "$CI_CONFIG" $PRE_COMMIT_RANGE' in step["run"]
    assert 'if [[ ! -f "$CI_CONFIG" ]]' in step["run"]


def test_no_workflow_grants_write_all() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        for line in path.read_text(encoding="utf-8").splitlines():
            assert line.split("#")[0].strip() != "permissions: write-all", path.name


def test_reusable_workflows_default_to_the_environment_python() -> None:
    workflows = GATES_WORKFLOW.parent
    for name in ("gates_pipeline.yml", "main_pipeline.yml", "desktop_release_pipeline.yml"):
        inputs = _on(workflows / name)["workflow_call"]["inputs"]
        assert inputs["python-version"]["default"] == "3.14", name
    main = _on(workflows / "main_pipeline.yml")["workflow_call"]["inputs"]
    assert main["backward-python"]["default"] == ""


@pytest.mark.spec("PIPE-RELEASE-R007.13")
def test_hook_cache_saves_are_bounded_and_never_fail_the_gates() -> None:
    for workflow in (GATES_WORKFLOW, WORKFLOWS / "medulla_light_gates.yml"):
        jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
        saves = [
            step
            for job in jobs.values()
            for step in job.get("steps", [])
            if str(step.get("uses", "")).startswith("actions/cache/save@")
            and "pre-commit" in str(step.get("with", {}).get("path", ""))
        ]
        assert len(saves) == 2, workflow.name
        for step in saves:
            assert step["timeout-minutes"] == 3, step["name"]
            assert step["continue-on-error"] is True, step["name"]


@pytest.mark.spec("PIPE-RELEASE-R007.14")
def test_uv_cache_save_is_bounded_and_runs_last() -> None:
    steps = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gates"]["steps"]
    setup = next(step for step in steps if str(step.get("uses", "")).startswith("astral-sh/setup-uv@"))
    assert setup["id"] == "uv"
    assert setup["with"]["save-cache"] is False
    save = steps[-1]
    assert save["name"] == "Save the uv cache"
    assert str(save["uses"]).startswith("actions/cache/save@")
    assert save["timeout-minutes"] == 3
    assert save["continue-on-error"] is True
    assert "steps.uv.outputs.cache-hit != 'true'" in save["if"]
    assert save["with"] == {"path": "${{ env.UV_CACHE_DIR }}", "key": "${{ steps.uv.outputs.cache-key }}"}


DEFAULT_BRANCH_PUSH = (
    "github.event_name == 'push' && github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
)


@pytest.mark.spec("PIPE-RELEASE-R007.13")
def test_hook_cache_saves_run_only_on_the_default_branch_and_restore_is_bounded() -> None:
    for workflow in (GATES_WORKFLOW, WORKFLOWS / "medulla_light_gates.yml"):
        jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
        steps = [step for job in jobs.values() for step in job.get("steps", [])]
        saves = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache/save@")]
        assert saves, workflow.name
        for step in saves:
            assert step["if"].endswith(f"&& {DEFAULT_BRANCH_PUSH}"), (workflow.name, step["name"])
        (restore,) = [s for s in steps if s.get("name") == "Restore pre-commit environments"]
        assert restore["timeout-minutes"] == 3 and restore["continue-on-error"] is True, workflow.name


@pytest.mark.spec("PIPE-RELEASE-R007.15")
def test_self_hosted_runner_keeps_hook_and_uv_caches_on_the_host() -> None:
    steps = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gates"]["steps"]
    by_name = {step.get("name"): step for step in steps}
    persist = by_name["Use the runner's persistent caches"]
    assert persist["id"] == "persist"
    assert persist["if"] == "runner.environment == 'self-hosted'"
    assert 'root="${CI_CACHE_ROOT:-}"' in persist["run"]
    for line in ("PRE_COMMIT_HOME=$root/pre-commit", "UV_CACHE_DIR=$root/uv", "enabled=false", "enabled=true"):
        assert line in persist["run"], line
    names = [step.get("name") for step in steps]
    assert names.index("Use the runner's persistent caches") < names.index("Install uv")
    # Every actions/cache transfer of the hook store or the uv cache is off on a persistent runner.
    transfers = [
        s for s in steps if str(s.get("uses", "")).startswith("actions/cache") and s.get("id") != "scanner-cache"
    ]
    assert len(transfers) == 4
    for step in transfers:
        assert step["if"].startswith("steps.persist.outputs.enabled != 'true'"), step["name"]
    refresh = by_name["Refresh the shared hooks in the persistent store"]
    assert refresh["if"] == "steps.persist.outputs.enabled == 'true'"
    assert "flock" in refresh["run"] and ".pipelines-main" in refresh["run"] and ".stale" in refresh["run"]
    assert (
        names.index("Resolve the shared hook revision")
        < names.index(refresh["name"])
        < names.index("Install pre-commit environments")
    )


# spec: PIPE-RELEASE-R007.17
def test_full_suite_shards_run_every_shard_under_the_caller_grants() -> None:
    document = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))
    shards = _on(GATES_WORKFLOW)["workflow_call"]["inputs"]["test-shards"]
    assert shards["required"] is False and shards["default"] == 1
    job = document["jobs"]["tests"]
    assert job["needs"] == "gates" and job["permissions"] == {"contents": "read"}
    assert job["timeout-minutes"] == "${{ inputs.timeout-minutes }}"
    assert job["strategy"]["fail-fast"] is False
    assert job["strategy"]["matrix"]["shard"] == "${{ fromJSON(needs.gates.outputs.shard-matrix) }}"
    assert document["jobs"]["gates"]["outputs"]["shard-matrix"] == "${{ steps.affected.outputs.shard-matrix }}"
    run = next(step for step in job["steps"] if step.get("name") == "Test shard")["run"]
    assert '--shards "$TEST_SHARDS" --shard "$SHARD"' in run and 'pytest -q "${tests[@]}"' in run
    affected = next(step for step in document["jobs"]["gates"]["steps"] if step.get("id") == "affected")["run"]
    assert "TEST_SHARDS > 1" in affected and 'pytest -q "$TEST_SCOPE"' in affected
    assert 'pytest -q "${tests[@]}"' in affected  # a subset of affected tests still runs inside gates


# spec: PIPE-RELEASE-R007.19
@pytest.mark.spec("PIPE-RELEASE-R007.19")
def test_persistent_runner_prunes_its_cache_root_and_keeps_scanners_under_it() -> None:
    workflow = yaml.safe_load(GATES_WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["gates"]["steps"]
    by_name = {step.get("name"): step for step in steps}
    prune = by_name["Prune the runner's persistent caches"]
    assert prune["if"] == "always() && steps.persist.outputs.enabled == 'true'"
    assert 'prune_ci_cache.sh" "$CI_CACHE_ROOT"' in prune["run"]
    # Tidying is no check, so a busy disk cannot turn a green run red.
    assert prune["timeout-minutes"] == 2 and prune["continue-on-error"] is True
    assert steps[-2] is prune and steps[-1]["name"] == "Save the uv cache"
    # Each test shard finds the scanners the gates job built; compiling them again takes a shard's whole time cap.
    recipes = {}
    for job in ("gates", "tests"):
        by_name = {step.get("name"): step for step in workflow["jobs"][job]["steps"]}
        source = by_name["Fetch the scanner recipes"]
        assert source["env"]["PERSIST"] == "${{ steps.persist.outputs.enabled }}"
        assert by_name["Restore the scanner toolchain"]["if"].startswith("steps.persist.outputs.enabled != 'true'")
        recipes[job] = [line for line in source["run"].splitlines() if "key=" in line or "root=" in line]
    assert '  root="$CI_CACHE_ROOT/scanners/$key"' in recipes["gates"]
    assert recipes["tests"] == recipes["gates"]


@pytest.mark.spec("PIPE-RELEASE-R007.2")
def test_no_workflow_that_runs_on_main_cancels_a_run_on_push() -> None:
    """A bare cancel-in-progress true is allowed only in a workflow that runs on pull requests alone."""
    for path in sorted([*WORKFLOWS.glob("*.yml"), *SKIP_TEMPLATE.parent.glob("*.yml")]):
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("#")]
        if "cancel-in-progress: true" not in "\n".join(lines):
            continue
        triggers = set(_on(path) or {})
        assert triggers <= {"pull_request", "pull_request_target"}, f"{path.name} cancels runs on a push to main"
