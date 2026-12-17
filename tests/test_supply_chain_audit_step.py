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


def _script() -> str:
    jobs = yaml.safe_load((ROOT / ".github/workflows/main_pipeline.yml").read_text(encoding="utf-8"))["jobs"]
    return next(step["run"] for step in jobs["supply-chain"]["steps"] if step.get("name") == STEP)


def _program(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _run(tmp_path: Path, export: str, audit_exit: int = 0) -> tuple[subprocess.CompletedProcess[str], Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    called = tmp_path / "audit-called"
    _program(bin_dir, "uv", f"printf '%s' '{export}'\n")
    _program(bin_dir, "uvx", f"echo \"$@\" > '{called}'\nexit {audit_exit}\n")
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path)}
    done = subprocess.run(["bash", "-e", "-c", _script()], env=env, capture_output=True, text=True, check=False)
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
