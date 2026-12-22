"""The supply-chain audit step of the main pipeline, run for real with stand-in ``uv`` and ``uvx`` programs."""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
STEP = "Audit Python dependencies (pip-audit)"


def _step() -> dict:
    jobs = yaml.safe_load((ROOT / ".github/workflows/main_pipeline.yml").read_text(encoding="utf-8"))["jobs"]
    return next(step for step in jobs["supply-chain"]["steps"] if step.get("name") == STEP)


def _program(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _run(
    tmp_path: Path, export: str, audit_exit: int = 0, *, today: str = "", exceptions: str | None = None
) -> tuple[subprocess.CompletedProcess[str], Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    called = tmp_path / "audit-called"
    _program(bin_dir, "uv", f"printf '%s' '{export}'\n")
    _program(bin_dir, "uvx", f"echo \"$@\" > '{called}'\nexit {audit_exit}\n")
    if today:
        _program(bin_dir, "date", f"echo {today}\n")
    listed = _step()["env"]["AUDIT_EXCEPTIONS"] if exceptions is None else exceptions
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path), "AUDIT_EXCEPTIONS": listed}
    done = subprocess.run(["bash", "-e", "-c", _step()["run"]], env=env, capture_output=True, text=True, check=False)
    return done, called


# spec: PIPE-GATES-R001.1
def test_an_empty_export_is_not_audited_and_a_dependency_is(tmp_path: Path) -> None:
    done, called = _run(tmp_path / "empty", "")
    assert done.returncode == 0 and "nothing to audit" in done.stdout
    assert not called.exists()
    with_dependency = "idna==3.11 \\\n    --hash=sha256:aa\n"
    done, called = _run(tmp_path / "one", with_dependency)
    assert done.returncode == 0 and called.exists()
    assert "pip-audit@2.10.1 --disable-pip -r" in called.read_text()
    failed, _ = _run(tmp_path / "bad", with_dependency, audit_exit=1)
    assert failed.returncode == 1


DEPENDENCY = "idna==3.11 \\\n    --hash=sha256:aa\n"


# spec: PIPE-GATES-R001.2
@pytest.mark.parametrize(("today", "accepted"), [("2026-12-22", True), ("2027-01-09", True), ("2027-01-10", False)])
def test_an_accepted_finding_is_reported_again_after_its_last_day(tmp_path: Path, today: str, accepted: bool) -> None:
    done, called = _run(tmp_path, DEPENDENCY, today=today)
    assert done.returncode == 0
    assert called.read_text().rstrip().endswith("--ignore-vuln CVE-2026-137940") is accepted
    assert ("accepted until 2027-01-09" if accepted else "ended on 2027-01-09") in done.stdout


# spec: PIPE-GATES-R001.2
def test_an_accepted_finding_hides_no_other_finding(tmp_path: Path) -> None:
    done, called = _run(tmp_path, DEPENDENCY, audit_exit=1, today="2026-12-22")
    assert done.returncode == 1
    assert called.read_text().count("--ignore-vuln") == 1


# spec: PIPE-GATES-R001.2
@pytest.mark.parametrize(
    "entry", ["CVE-2026-1", "CVE-2026-1 2027-01-09", "CVE-2026-1 soon why", "pillow 2027-01-09 why"]
)
def test_an_exception_without_a_day_or_a_reason_stops_the_audit(tmp_path: Path, entry: str) -> None:
    done, called = _run(tmp_path, DEPENDENCY, exceptions=entry)
    assert done.returncode == 1 and "needs a CVE, a last day and a reason" in done.stdout
    assert not called.exists()
