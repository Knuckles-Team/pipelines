"""A connector is not released when the checks of its SDK are red (PIPE-RELEASE-R019.10)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from pipelines_hooks.connector import cli, release_check

ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.spec("PIPE-RELEASE-R019.10")


def _connector(root: Path, *, sdk: str = "0.18.0", check: int | None = 0, pack: int | None = 0) -> Path:
    """A repository whose environment holds stand-in programs that end with these codes."""
    folder = root / ".venv" / "bin"
    folder.mkdir(parents=True)
    programs = {
        "python": f"echo '\"{sdk}\"'" if sdk else "exit 1",
        "scion-connector": None if check is None else f'echo "check $*" >> ran; exit {check}',
        "connector-release-pack": None if pack is None else f'echo "pack $*" >> ran; exit {pack}',
    }
    for name, body in programs.items():
        if body is not None:
            (folder / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
            (folder / name).chmod(0o755)
    return root


def _ran(root: Path) -> list[str]:
    found = root / "ran"
    return found.read_text(encoding="utf-8").splitlines() if found.is_file() else []


def test_a_green_connector_passes_and_the_pack_goes_last(tmp_path: Path) -> None:
    assert cli.main(["release-check", "--root", str(_connector(tmp_path))]) == 0
    assert _ran(tmp_path) == ["check check .", "pack ."]


@pytest.mark.parametrize(
    ("given", "code", "ran"),
    [
        ({"check": 1}, "RELEASE_CHECK_FAILED: scion-connector", 1),
        ({"pack": 2}, "RELEASE_CHECK_FAILED: connector-release-pack", 2),
        ({"check": None}, "RELEASE_CHECK_MISSING: scion-connector", 0),
        ({"pack": None}, "RELEASE_CHECK_MISSING: connector-release-pack", 1),
        ({"sdk": "0.17.1"}, "RELEASE_SDK_TOO_OLD", 0),
        ({"sdk": "0.18.0rc1"}, "RELEASE_SDK_TOO_OLD", 0),
        ({"sdk": "no version"}, "RELEASE_CHECK_MISSING", 0),
        ({"sdk": ""}, "RELEASE_CHECK_MISSING", 0),
    ],
)
def test_each_fault_stops_the_release(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], given: dict[str, Any], code: str, ran: int
) -> None:
    assert cli.main(["release-check", "--root", str(_connector(tmp_path, **given))]) == 1
    assert f"::error::{code}" in capfd.readouterr().err
    assert len(_ran(tmp_path)) == ran


def test_a_check_that_does_not_finish_and_no_environment_stop_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert release_check.release_fault(tmp_path).startswith("RELEASE_CHECK_MISSING")
    root = _connector(tmp_path)
    (root / ".venv/bin/scion-connector").write_text("#!/bin/sh\nexec sleep 20\n", encoding="utf-8")
    monkeypatch.setattr(release_check, "TIMEOUT_SECONDS", 0.2)
    assert "did not finish: TimeoutExpired" in release_check.release_fault(root)


def _jobs() -> dict[str, Any]:
    text = (ROOT / ".github/workflows/connector_pipeline.yml").read_text(encoding="utf-8")
    jobs: dict[str, Any] = yaml.safe_load(text)["jobs"]
    return jobs


def _runs(condition: str, results: dict[str, str], *, tag_push: bool) -> bool:
    """Whether GitHub would start a job with this condition."""
    text = condition.removeprefix("${{").removesuffix("}}")
    text = re.sub(r"needs\.([\w-]+)\.result", lambda m: repr(results[m[1]]), text)
    text = text.replace("needs.release-plan.outputs.tag", repr("" if tag_push else "v1.0.0"))
    text = text.replace("needs.release-judge.outputs.gated", "'true'")
    text = text.replace("github.event_name", "'push'")
    text = text.replace("startsWith(github.ref, 'refs/tags/v')", str(tag_push))
    text = text.replace("github.ref", repr("refs/tags/v1.0.0" if tag_push else "refs/heads/main"))
    text = re.sub(r"inputs\.[\w-]+", "True", text).replace("cancelled()", "False")
    text = text.replace("&&", " and ").replace("||", " or ")
    text = re.sub(r"!(?!=)", " not ", text)
    return bool(eval(text.strip(), {"__builtins__": {}}))


@pytest.mark.parametrize("tag_push", [True, False])
@pytest.mark.parametrize("answer", ["success", "failure", "cancelled", "skipped"])
def test_nothing_is_published_unless_the_check_is_green(tag_push: bool, answer: str) -> None:
    jobs = _jobs()
    results = dict.fromkeys(jobs, "success") | {"release-answers": answer}
    assert _runs(jobs["release-answers"]["if"], results, tag_push=tag_push)
    for name in ("publish-pypi", "publish-docker", "publish-pages"):
        started = _runs(jobs[name]["if"], results, tag_push=tag_push)
        assert started is (answer == "success"), name
        results[name] = "success" if started else "skipped"
    assert {"release-answers"} <= set(jobs["publish-pypi"]["needs"]) & set(jobs["publish-pages"]["needs"])
    assert "release-answers" in jobs["ci-required"]["needs"]


def test_the_job_holds_no_secret_and_no_wider_permission() -> None:
    job = _jobs()["release-answers"]
    assert job["permissions"] == {"contents": "read"}
    assert "secrets." not in yaml.safe_dump(job) and "continue-on-error" not in yaml.safe_dump(job)
    install, check = job["steps"][-2:]
    assert install["env"]["PIPELINES_SHA"] == "${{ job.workflow_sha }}"
    assert check["run"] == ".venv/bin/pipelines-connector release-check --root ."
    assert subprocess.run(["bash", "-n", "-c", install["run"]], check=False).returncode == 0
