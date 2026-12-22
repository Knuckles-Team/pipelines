"""The connector PR workflow and the post-release verification (PIPE-RELEASE-R011, R012)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).parents[1] / ".github/workflows"


def _on(document: dict) -> dict:
    return document.get(True, document.get("on"))


# spec: PIPE-RELEASE-R011
@pytest.mark.spec("PIPE-RELEASE-R011")
def test_connector_pr_workflow_is_fast_commit_stage_and_never_publishes() -> None:
    document = yaml.safe_load((WORKFLOWS / "connector_pr_pipeline.yml").read_text(encoding="utf-8"))
    inputs = _on(document)["workflow_call"]["inputs"]
    assert set(inputs) == {"runner", "test-scope", "sync-args", "skip-hooks", "all-files"}
    # A pull request looks at the changed files; only the release gates ask for all of them (PIPE-RELEASE-R018.4).
    assert inputs["all-files"]["default"] is False
    assert document["permissions"] == {"contents": "read"}
    job = document["jobs"]["gates"]
    assert job["uses"] == "Knuckles-Team/pipelines/.github/workflows/gates_pipeline.yml@main"
    assert job["with"]["stages"] == "pre-commit"
    assert job["with"]["skip-hooks"] == "${{ inputs.skip-hooks }}"
    assert _on(document)["workflow_call"]["inputs"]["skip-hooks"]["default"] == "docker-compose-check"
    setup = job["with"]["setup-command"]
    assert "uv sync --frozen ${{ inputs.sync-args }}" in setup
    assert 'npm install --global --prefix "$HOME/.npm-global" bun' in setup
    assert "PYTHONPATH=" in setup and '>> "$GITHUB_ENV"' in setup
    assert "bump2version" not in setup and '.venv/bin" >> "$GITHUB_PATH"' in setup
    assert job["with"]["config"] == ".pre-commit-config.yaml"
    assert job["with"]["timeout-minutes"] <= 10
    text = (WORKFLOWS / "connector_pr_pipeline.yml").read_text(encoding="utf-8")
    # The identity catalog is the one secret it may name (PIPE-GATES-R016.42): no release credential, no inherited set.
    optional = {"PROHIBITED_IDENTITY_CATALOG": {"required": False}}
    assert _on(document)["workflow_call"]["secrets"] == optional
    assert job["secrets"] == {name: f"${{{{ secrets.{name} }}}}" for name in optional}
    assert set(re.findall(r"secrets[.\[]\W*(\w+)", text)) == set(optional)
    assert "pypi" not in text.lower()


# spec: PIPE-RELEASE-R011
@pytest.mark.spec("PIPE-RELEASE-R011")
def test_gates_stage_loop_reads_the_stages_input() -> None:
    document = yaml.safe_load((WORKFLOWS / "gates_pipeline.yml").read_text(encoding="utf-8"))
    inputs = _on(document)["workflow_call"]["inputs"]
    assert inputs["stages"]["default"] == "pre-commit pre-push"
    steps = document["jobs"]["gates"]["steps"]
    step = next(s for s in steps if s.get("name") == "pre-commit (commit and pre-push stages)")
    assert step["env"]["STAGES"] == "${{ inputs.stages }}"
    assert "for stage in $STAGES" in step["run"]


def _verify_script() -> str:
    steps = yaml.safe_load((WORKFLOWS / "container_pipeline.yml").read_text(encoding="utf-8"))["jobs"][
        "publish-docker"
    ]["steps"]
    step = next(s for s in steps if s.get("name") == "Verify the release artifacts")
    assert "refs/heads/main" in step["if"]
    return step["run"]


DIGEST = "sha256:" + "a" * 64


def _run_verify(tmp_path: Path, missing: str, **overrides: str) -> subprocess.CompletedProcess[str]:
    """Run the step with a fake curl that fails for URLs containing ``missing``.

    Registry URLs answer with the tag JSON carrying ``REGISTRY_DIGEST``; every
    requested URL is logged to ``urls.log``.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(
        "#!/bin/bash\n"
        f'for a in "$@"; do [[ -n "{missing}" && "$a" == *"{missing}"* ]] && exit 22; done\n'
        f'for a in "$@"; do case "$a" in https://*) echo "$a" >> "{tmp_path}/urls.log";; esac; done\n'
        'for a in "$@"; do [[ "$a" == *hub.docker.com* ]] && printf \'{"digest": "%s"}\' "$REGISTRY_DIGEST"; done\n'
        "exit 0\n"
    )
    curl.chmod(0o755)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo-mcp"\nversion = "1.2.3"\n')
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "VERSION": "1.2.3", "BUILD_CONTEXT": ".", "DOCKER_USER": "knucklessg1",
        "REPO_NAME": "demo-mcp", "VERIFY_ATTEMPTS": "1", "VERIFY_DELAY": "0",
        "PUSHED_DIGEST": DIGEST, "REGISTRY_DIGEST": DIGEST, "SDK_VERSION": "", "IMAGE_SUFFIX": "",
    }  # fmt: skip
    env.update(overrides)
    return subprocess.run(
        ["bash", "-c", _verify_script()], cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )


# spec: PIPE-RELEASE-R012
@pytest.mark.spec("PIPE-RELEASE-R012")
def test_verification_passes_when_both_artifacts_exist(tmp_path: Path) -> None:
    result = _run_verify(tmp_path, "")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"knucklessg1/demo-mcp:1.2.3@{DIGEST} is published" in result.stdout


# spec: PIPE-RELEASE-R001.15
@pytest.mark.spec("PIPE-RELEASE-R001.15")
def test_verification_checks_the_named_image_target_tag(tmp_path: Path) -> None:
    """An additional named image target publishes as <version>-<name> and is verified at that tag."""
    result = _run_verify(tmp_path, "", IMAGE_SUFFIX="-gui")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"knucklessg1/demo-mcp:1.2.3-gui@{DIGEST} is published" in result.stdout


# spec: PIPE-RELEASE-R012
@pytest.mark.spec("PIPE-RELEASE-R012")
@pytest.mark.parametrize(
    ("missing", "message"),
    [("hub.docker.com", "knucklessg1/demo-mcp:1.2.3 is missing"), ("pypi.org", "demo-mcp==1.2.3 is missing")],
)
def test_verification_fails_naming_the_missing_artifact(tmp_path: Path, missing: str, message: str) -> None:
    result = _run_verify(tmp_path, missing)
    assert result.returncode == 1
    assert message in result.stdout + result.stderr


@pytest.mark.spec("PIPE-RELEASE-R012.2")
@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"PUSHED_DIGEST": ""}, "did not push an image"),
        ({"VERSION": ""}, "No version was resolved"),
        ({"REGISTRY_DIGEST": "sha256:" + "b" * 64}, "not the pushed " + DIGEST),
    ],
)
def test_a_green_publish_that_published_nothing_fails(tmp_path: Path, overrides: dict, message: str) -> None:
    result = _run_verify(tmp_path, "", **overrides)
    assert result.returncode == 1
    assert message in result.stdout + result.stderr


@pytest.mark.spec("PIPE-RELEASE-R012.2")
def test_sdk_rebuild_verifies_its_sdk_tag(tmp_path: Path) -> None:
    result = _run_verify(tmp_path, "", SDK_VERSION="0.8.2")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "/tags/1.2.3-sdk-scion-sdk-0.8.2" in (tmp_path / "urls.log").read_text()


@pytest.mark.spec("PIPE-RELEASE-R012.2")
def test_every_publishing_run_builds_pushes_and_verifies() -> None:
    document = yaml.safe_load((WORKFLOWS / "container_pipeline.yml").read_text(encoding="utf-8"))
    steps = {s.get("name"): s for s in document["jobs"]["publish-docker"]["steps"]}
    verify = steps["Verify the release artifacts"]
    # The verification runs on every publishing event, never conditioned on the build having run.
    assert "steps." not in verify["if"]
    for event in ("refs/tags/v", "refs/heads/main", "inputs.release_repair == true", "inputs.sdk_version != ''"):
        assert event in verify["if"]
    assert "inputs.sdk_version != ''" in steps["Build and push Docker image (attempt 1)"]["with"]["push"]
    target = steps["Detect build target"]["run"]
    assert "skipping this leg" not in target and 'exists=false\' >> "$GITHUB_OUTPUT"\n          fi' not in target
    assert "refusing to publish without building an image" in target
    assert "PUBLISHING" in steps["Resolve package version"]["env"]
    action = yaml.safe_load(
        (WORKFLOWS.parent / "actions/publish-python-package/action.yml").read_text(encoding="utf-8")
    )
    names = [s.get("name") for s in action["runs"]["steps"]]
    assert names.index("Verify the PyPI release") == names.index("Publish package") + 1
    check = action["runs"]["steps"][names.index("Verify the PyPI release")]["run"]
    assert "https://pypi.org/pypi/${name}/${BUILD_VERSION}/json" in check and "exit 1" in check


@pytest.mark.spec("PIPE-GATES-R016.35")
def test_connector_pr_workflow_forwards_skip_hooks_and_the_webarchiver_patch_skips_the_scanner_hook() -> None:
    document = yaml.safe_load((WORKFLOWS / "connector_pr_pipeline.yml").read_text(encoding="utf-8"))
    assert _on(document)["workflow_call"]["inputs"]["skip-hooks"]["default"] == "docker-compose-check"
    assert document["jobs"]["gates"]["with"]["skip-hooks"] == "${{ inputs.skip-hooks }}"
    patch = (Path(__file__).parents[1] / "scripts/connector_migrate_patches/webarchiver.patch").read_text(
        encoding="utf-8"
    )
    assert "+      skip-hooks: docker-compose-check,scanner-versions" in patch


# spec: PIPE-RELEASE-R017
@pytest.mark.spec("PIPE-RELEASE-R017")
def test_connector_pr_builds_the_image_only_when_a_container_input_changes(tmp_path: Path) -> None:
    document = yaml.safe_load((WORKFLOWS / "connector_pr_pipeline.yml").read_text(encoding="utf-8"))
    assert document["jobs"]["container-build"]["needs"] == "container-inputs"
    assert document["jobs"]["container-build"]["if"] == "needs.container-inputs.outputs.build == 'true'"
    assert document["jobs"]["container-build"]["uses"].endswith("/container_build_check.yml@main")
    steps = document["jobs"]["container-inputs"]["steps"]
    script = next(step for step in steps if step.get("id") == "changed")["run"]
    for pattern in (
        "docker/*",
        "Dockerfile*",
        ".dockerignore",
        "pyproject.toml",
        "uv.lock",
        "package.json",
        "pnpm-lock.yaml",
        "patches/*",
    ):
        assert pattern in script

    def git(*args: str) -> None:
        clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        subprocess.run(["git", *args], cwd=tmp_path, env=clean, check=True, capture_output=True)

    def run_detect(base: str = "main") -> str:
        output = tmp_path / "out"
        output.unlink(missing_ok=True)
        env = {"PATH": "/usr/bin:/bin", "BASE_REF": base, "GITHUB_OUTPUT": str(output)}
        subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, check=True, capture_output=True)
        return output.read_text().strip()

    git("init", "-b", "main")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    (tmp_path / "README.md").write_text("x")
    git("add", "README.md")
    git("commit", "-m", "base")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("checkout", "-b", "change")
    (tmp_path / "README.md").write_text("y")
    git("commit", "-am", "docs")
    assert run_detect() == "build=false"  # no Dockerfile: skips cleanly

    (tmp_path / "docker").mkdir()
    (tmp_path / "docker/Dockerfile").write_text("FROM scratch\n")
    git("add", "docker/Dockerfile")
    git("commit", "-m", "dockerfile")
    assert run_detect() == "build=true"

    git("update-ref", "refs/remotes/origin/main", "HEAD")
    (tmp_path / "README.md").write_text("z")
    git("commit", "-am", "docs only")
    assert run_detect() == "build=false"  # Dockerfile present, no container input changed

    (tmp_path / "patches").mkdir()
    (tmp_path / "patches/a.patch").write_text("p")
    git("add", "patches/a.patch")
    git("commit", "-m", "patch")
    assert run_detect() == "build=true"


def test_container_build_check_installs_the_branch_wheel(tmp_path: Path) -> None:
    document = yaml.safe_load((WORKFLOWS / "container_build_check.yml").read_text(encoding="utf-8"))
    steps = document["jobs"]["build-check"]["steps"]
    wheel = next(step for step in steps if step["name"] == "Build this branch's wheel")
    assert wheel["if"] == "hashFiles('pyproject.toml') != ''"
    assert 'uv build --wheel --out-dir "$RUNNER_TEMP/localwheels"' in wheel["run"]
    build = next(step for step in steps if step["name"] == "Build the image without pushing")
    script = build["run"]
    assert '--build-context "localwheels=$wheels"' in script

    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "Dockerfile").write_text(
        "FROM python:3.14-slim AS mcp\nRUN pip install --only-binary :all: demo[mcp]==1.2.3 \\\n    && true\n"
    )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "docker").write_text('#!/bin/bash\necho "$@" > "$RUNNER_TEMP/args"\n')
    (bin_dir / "docker").chmod(0o755)
    runner_temp = tmp_path / "rt"
    runner_temp.mkdir()
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "RUNNER_TEMP": str(runner_temp),
        "DOCKERFILE": "docker/Dockerfile",
        "BUILD_CONTEXT": ".",
        "BUILD_TARGET": "",
    }
    subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, check=True, capture_output=True)
    rewritten = (runner_temp / "Dockerfile.pr").read_text()
    assert (
        "RUN --mount=type=bind,from=localwheels,target=/localwheels pip install --find-links /localwheels "
        "--only-binary :all: demo[mcp]==1.2.3" in rewritten
    )
    args = (runner_temp / "args").read_text()
    assert f"--file {runner_temp}/Dockerfile.pr" in args
    assert f"--build-context localwheels={runner_temp}/localwheels" in args


# spec: PIPE-RELEASE-R011.1
@pytest.mark.spec("PIPE-RELEASE-R011.1")
def test_default_branch_warms_the_scanner_cache_the_pr_gate_restores() -> None:
    caller = yaml.safe_load((WORKFLOWS / "connector_pipeline.yml").read_text(encoding="utf-8"))["jobs"]["scanner-cache"]
    assert caller["if"] == "github.event_name == 'push' && github.ref == 'refs/heads/main'"
    assert caller["uses"].endswith("/scanner_cache_pipeline.yml@main")
    warm = yaml.safe_load((WORKFLOWS / "scanner_cache_pipeline.yml").read_text(encoding="utf-8"))
    steps = {step.get("name"): step for step in warm["jobs"]["warm"]["steps"]}
    gate = yaml.safe_load((WORKFLOWS / "gates_pipeline.yml").read_text(encoding="utf-8"))
    gate_steps = {step.get("name"): step for step in gate["jobs"]["gates"]["steps"]}
    assert steps["Restore the scanner toolchain"]["with"] == gate_steps["Restore the scanner toolchain"]["with"]
    assert warm[True]["workflow_call"]["inputs"]["scanners"]["default"] == "dupehound cccc kiss jscpd"
    pr = yaml.safe_load((WORKFLOWS / "connector_pr_pipeline.yml").read_text(encoding="utf-8"))
    assert pr["jobs"]["gates"]["with"]["scanners"] == "dupehound cccc kiss jscpd"
