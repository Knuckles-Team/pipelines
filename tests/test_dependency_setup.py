"""PIPE-GATES-R136: every dependency fixture fails naming its setup command when the dependency is missing.

Each test monkeypatches the one probe its fixture reads, calls the fixture body and
observes the failure: the message names the setup command, and the test never skips.
The ``layout_engine`` fixture carries its proof beside the layout tests it guards
(``tests/test_architecture_explorer.py::test_a_missing_layout_engine_fails_with_the_setup_step_instead_of_skipping``).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.core import browser
from pipelines_hooks.core.errors import SCANNERS_REMEDY, Unavailable
from pipelines_hooks.privacy.identity_catalog import load_identity_catalog
from tests import conftest, dependency_setup


@pytest.mark.spec("PIPE-GATES-R136")
def test_a_missing_node_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_node_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.node_engine._get_wrapped_function()()
    assert "node is not installed" in str(refusal.value)
    assert dependency_setup.NODE_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R136")
def test_a_missing_browser_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "find_chromium", lambda: None)
    with pytest.raises(Failed) as refusal:
        conftest.headless_chromium._get_wrapped_function()()
    assert "no headless Chromium found" in str(refusal.value)
    assert dependency_setup.BROWSER_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R136")
def test_a_missing_codespell_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_codespell_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.codespell_tool._get_wrapped_function()()
    assert "codespell is not installed" in str(refusal.value)
    assert dependency_setup.CODESPELL_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R136")
def test_a_missing_ruff_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_ruff_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.ruff_tool._get_wrapped_function()()
    assert "neither ruff nor uvx" in str(refusal.value)
    assert dependency_setup.RUFF_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R136")
def test_a_missing_uv_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_uv_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.uv_tool._get_wrapped_function()()
    assert "uv is not installed" in str(refusal.value)
    assert dependency_setup.UV_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R136")
def test_a_missing_scanner_fails_naming_the_install_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    class _Marker:
        args = ("jscpd",)

    class _Node:
        def iter_markers(self, name: str) -> list[_Marker]:
            return [_Marker()] if name == "scanner" else []

    class _Request:
        node = _Node()

    def refuse(tool: str) -> str:
        raise Unavailable(f"{tool} is not installed", remedy=SCANNERS_REMEDY)

    monkeypatch.setattr(dependency_setup, "resolve", refuse)
    with pytest.raises(Failed) as refusal:
        conftest.pinned_scanners._get_wrapped_function()(_Request(), monkeypatch)
    assert "jscpd is not installed" in str(refusal.value)
    assert dependency_setup.SCANNERS_SETUP in str(refusal.value)


ROOT = Path(__file__).resolve().parents[1]


def _install(root: Path, build: int, *, complete: bool = True) -> Path:
    install = root / f"chromium_headless_shell-{build}"
    binary = install / browser.SHELL
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/sh\n")
    binary.chmod(0o755)
    if complete:
        (install / "INSTALLATION_COMPLETE").touch()
    return binary


@pytest.mark.spec("PIPE-GATES-R136")
def test_the_browser_search_takes_the_newest_complete_install_of_the_first_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    configured, cache = tmp_path / "configured", tmp_path / "cache"
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(configured))
    monkeypatch.setenv("CI_CACHE_ROOT", str(cache))
    cached = _install(cache / "ms-playwright", 1000)
    assert browser.find_browser() == str(cached)
    _install(configured, 999)
    newest = _install(configured, 1001)
    _install(configured, 1002, complete=False)
    assert browser.find_browser() == str(newest)


def _ensure(tmp_path: Path, *, ldd: str = "") -> subprocess.CompletedProcess[str]:
    """Run the setup step with a stand-in installer on a machine that has no browser."""
    tools = tmp_path / "bin"
    tools.mkdir()
    # The real tools, without the directory that can hold a system browser.
    for name in ("bash", "dirname", "awk", "sort", "python3", "mkdir", "touch", "chmod"):
        (tools / name).symlink_to(next(p for d in os.defpath.split(":") if (p := Path(d or ".") / name).exists()))
    shell = f"$PLAYWRIGHT_BROWSERS_PATH/chromium_headless_shell-7/{browser.SHELL}"
    (tools / "uvx").write_text(
        f'#!/bin/bash\n[[ "$PLAYWRIGHT_SKIP_BROWSER_GC" == 1 ]] || exit 9\nmkdir -p "$(dirname "{shell}")"\n'
        f': > "{shell}"\ntouch "$PLAYWRIGHT_BROWSERS_PATH/chromium_headless_shell-7/INSTALLATION_COMPLETE"\n'
    )
    (tools / "ldd").write_text(f"#!/bin/bash\nprintf '{ldd}'\n")
    for name in ("uvx", "ldd"):
        (tools / name).chmod(0o755)
    (tmp_path / "cache").mkdir()
    env = {
        "PATH": str(tools),
        "HOME": str(tmp_path / "home"),
        "CI_CACHE_ROOT": str(tmp_path / "cache"),
        "GITHUB_ENV": str(tmp_path / "github-env"),
    }
    script = str(ROOT / "scripts/ensure_browser.sh")
    return subprocess.run([str(tools / "bash"), script], env=env, capture_output=True, text=True, check=False)


@pytest.mark.spec("PIPE-GATES-R136")
def test_the_setup_installs_the_pinned_browser_in_the_runner_cache(tmp_path: Path) -> None:
    done = _ensure(tmp_path)
    assert done.returncode == 0, done.stderr
    cache = tmp_path / "cache/ms-playwright"
    assert (cache / "chromium_headless_shell-7" / browser.SHELL).is_file()
    assert (tmp_path / "github-env").read_text() == f"PLAYWRIGHT_BROWSERS_PATH={cache}\n"


@pytest.mark.spec("PIPE-GATES-R136")
def test_the_setup_names_each_missing_system_library(tmp_path: Path) -> None:
    done = _ensure(
        tmp_path, ldd="\\tlibnss3.so => not found\\n\\tlibc.so.6 => /lib/libc.so.6\\n\\tlibgbm.so.1 => not found\\n"
    )
    assert done.returncode == 2
    assert done.stderr.splitlines()[-2:] == ["  libgbm.so.1", "  libnss3.so"]


def _jobs(workflow: str) -> dict:
    return yaml.safe_load((ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8"))["jobs"]


def _setup_steps() -> list[dict]:
    found = []
    for name in ("gates_pipeline.yml", "main_pipeline.yml"):
        steps = [s for job in _jobs(name).values() for s in job.get("steps", ()) if s.get("name") == "Caller setup"]
        assert len(steps) == 2, name
        found += steps
    return found


@pytest.mark.spec("PIPE-GATES-R016.42")
@pytest.mark.parametrize("given", ["true", "false"])
def test_the_callers_setup_gets_a_random_stand_in_and_only_where_a_list_exists(tmp_path: Path, given: str) -> None:
    seen = set()
    for step in _setup_steps():
        assert step["env"]["LIST_GIVEN"] == "${{ secrets.PROHIBITED_IDENTITY_CATALOG != '' }}"
        assert "PROHIBITED_IDENTITY_CATALOG" not in step["env"]
        env = {
            "PATH": os.environ["PATH"],
            "LIST_GIVEN": given,
            "SETUP_COMMAND": 'printf %s "${PROHIBITED_IDENTITY_CATALOG:-}"',
        }
        done = subprocess.run(["bash", "-c", step["run"]], env=env, capture_output=True, text=True, check=True)
        if given == "false":
            assert done.stdout == ""
            continue
        path = tmp_path / "names.json"
        path.write_text(done.stdout, encoding="utf-8")
        (word,) = load_identity_catalog(path)
        assert len(word) == 32
        seen.add(word)
    assert len(seen) == (4 if given == "true" else 0)


@pytest.mark.spec("PIPE-GATES-R016.42")
def test_only_the_privacy_job_holds_the_list_and_it_starts_nothing_of_the_tree() -> None:
    value = "${{ secrets.PROHIBITED_IDENTITY_CATALOG }}"
    (job,) = _jobs("privacy_pipeline.yml").values()
    assert job["runs-on"] == "ubuntu-latest" and job["permissions"] == {"contents": "read"}
    checkout, uv, check = job["steps"]
    assert checkout["with"] == {"path": "candidate", "persist-credentials": False}
    outside = "${{ runner.temp }}"
    assert uv["with"]["working-directory"] == check["working-directory"] == outside
    assert "uvx --no-config --from" in check["run"] and "python -I -c" in check["run"]
    # The hook command would first read the declarations of the tree.
    assert "pipelines-hook" not in check["run"]
    assert check["run"].count("candidate") == 1 and '--root "$GITHUB_WORKSPACE/candidate"' in check["run"]
    # A pull request and a push run the same job, and no other job gets the value.
    for name in ("gates_pipeline.yml", "main_pipeline.yml"):
        jobs = _jobs(name)
        assert [key for key, body in jobs.items() if value in str(body)] == ["privacy"], name
        assert jobs["privacy"] == {
            "name": "privacy",
            "permissions": {"contents": "read"},
            "uses": "Knuckles-Team/pipelines/.github/workflows/privacy_pipeline.yml@main",
            "secrets": {"PROHIBITED_IDENTITY_CATALOG": value},
        }
    # Callers require the gates job: it fails when the privacy job did not pass.
    gates = _jobs("gates_pipeline.yml")["gates"]
    assert gates["needs"] == "privacy" and gates["if"] == "${{ !cancelled() }}"
    assert gates["steps"][0]["if"] == "needs.privacy.result != 'success'" and "exit 1" in gates["steps"][0]["run"]


@pytest.mark.spec("PIPE-GATES-R016.42")
def test_every_reusable_workflow_hands_the_identity_catalog_on_as_an_optional_secret() -> None:
    name = "PROHIBITED_IDENTITY_CATALOG"
    carriers = (
        "connector_pipeline.yml",
        "connector_pr_pipeline.yml",
        "gates_pipeline.yml",
        "main_pipeline.yml",
        "privacy_pipeline.yml",
    )
    for carrier in carriers:
        workflow = yaml.safe_load((ROOT / ".github/workflows" / carrier).read_text(encoding="utf-8"))
        assert workflow[True]["workflow_call"]["secrets"][name] == {"required": False}, carrier
        for job, body in workflow["jobs"].items():
            if str(body.get("uses", "")).split("@")[0].rsplit("/", 1)[-1] in carriers:
                assert body["secrets"][name] == f"${{{{ secrets.{name} }}}}", f"{carrier}:{job}"
