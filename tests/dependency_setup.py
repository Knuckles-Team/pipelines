"""The probes and setup commands behind the suite's dependency fixtures (PIPE-GATES-R136).

Every external dependency a test needs outside the locked Python environment is probed
here: a missing dependency fails the test naming its setup command, never skips. The
fixtures in ``tests/conftest.py`` are thin delegates to the ``require_*`` functions
below, and ``tests/test_dependency_setup.py`` proves each one fails. The setup commands
are the repository's real install steps: ``scripts/bootstrap.sh`` runs them, the pre-push
setup hooks and the CI workflows that run the suite provision them too.
"""

from __future__ import annotations

import glob
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.tools import resolve

# --- the setup commands each failure names -------------------------------------

#: The repository's node dependency step (also the Canopy layout engine install).
NODE_SETUP = "npm ci --prefix scripts/architecture_explorer --ignore-scripts"
#: bootstrap.sh provisions uv, ruff via uvx, the locked environment and the browser.
BROWSER_SETUP = "scripts/bootstrap.sh"
#: codespell is a locked dev dependency; bootstrap.sh (uv sync) installs it.
CODESPELL_SETUP = "scripts/bootstrap.sh"
#: A bare ruff install, for hosts that prefer it over the uvx fallback.
RUFF_SETUP = "uv tool install ruff"
#: bootstrap.sh installs uv >= 0.9 and syncs the locked environment.
UV_SETUP = "scripts/bootstrap.sh"
#: The pinned native scanners (cccc, the kiss fork, dupehound, jscpd).
SCANNERS_SETUP = "scripts/bootstrap.sh --scanners"

# --- the probes (each proof test monkeypatches one) ----------------------------


def _which(name: str) -> str | None:
    """One ``shutil.which`` lookup; every PATH probe reads the environment through it."""
    return shutil.which(name)


def _node_present() -> bool:
    return _which("node") is not None


def find_chromium() -> str | None:
    """The one headless-Chromium search order: playwright-managed browsers, then system ones."""
    for pattern in (
        "/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
        str(
            Path.home()
            / ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
        ),
    ):
        found = sorted(glob.glob(pattern))
        if found:
            return found[-1]
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        found = _which(name)
        if found:
            return found
    return None


def _codespell_present() -> bool:
    probe = subprocess.run([sys.executable, "-m", "codespell_lib", "--version"], capture_output=True, check=False)
    return probe.returncode == 0


def _ruff_present() -> bool:
    return _which("ruff") is not None or _which("uvx") is not None


def _uv_present() -> bool:
    return _which("uv") is not None


# --- the require functions: probe, then fail naming the setup step --------------


def require_node() -> None:
    """The Node toolchain the explorer's JavaScript tests and the layout engine run on."""
    if not _node_present():
        pytest.fail(
            "node is not installed: the explorer's JavaScript tests and the Canopy layout engine run on it "
            "(install Node.js, then run `" + NODE_SETUP + "` from the repository root)"
        )


def require_chromium() -> str:
    """The headless Chromium binary the browser-driven tests open the page with."""
    path = find_chromium()
    if path is None:
        pytest.fail(
            "no headless Chromium found: run `" + BROWSER_SETUP + "` (it installs the pinned headless Chromium "
            "when no browser is present), or install Google Chrome or Chromium yourself"
        )
    return path


def require_codespell() -> None:
    """The codespell member of the locked environment the spelling rules drive."""
    if not _codespell_present():
        pytest.fail(
            "codespell is not installed in the locked environment: run `" + CODESPELL_SETUP + "` "
            "(codespell is a locked dev dependency; `uv sync` installs it)"
        )


def require_ruff() -> None:
    """ruff itself or the uvx that runs the pinned ruff: the tidy rule's linter and formatter."""
    if not _ruff_present():
        pytest.fail(
            "neither ruff nor uvx is on PATH: run `" + RUFF_SETUP + "`, or `" + BROWSER_SETUP + "` "
            "(it installs uv, whose uvx runs the pinned ruff)"
        )


def require_uv() -> None:
    """uv: the uv-lock-check tests run the real lock command."""
    if not _uv_present():
        pytest.fail(
            "uv is not installed: run `" + UV_SETUP + "` (it installs uv >= 0.9 and syncs the locked environment)"
        )


def require_scanners(*tools: str) -> None:
    """The pinned native scanners a ``scanner``-marked test runs; a missing one fails."""
    missing: list[str] = []
    for tool in tools:
        try:
            resolve(tool)
        except CannotRun as exc:
            missing.append(str(exc))
    if missing:
        pytest.fail("; ".join(missing) + "; run " + SCANNERS_SETUP)


# --- the stand-in builders: dependencies that cannot exist everywhere ----------

#: A stand-in sibling SDK checkout's mapping module. ``ext_id`` is structurally the
#: SDK helper the central connector's i6 rule compares against: same arguments,
#: same body, so the normalization in ``ingest._norm_helper`` is equal and the
#: rule's "equal helper becomes its import" path runs for real.
SDK_MAPPING = '''"""Stand-in mapping module of the sibling SDK checkout (PIPE-GATES-R136)."""

from typing import Any


def ext_id(record: dict[str, Any], *keys: str) -> str | None:
    """First non-empty key."""
    for k in keys:
        v = record.get(k)
        if v is not None and v != "":
            return str(v)
    return None
'''


def build_sdk_checkout(tmp_path: Path) -> Path:
    """A stand-in sibling SDK checkout under ``tmp_path``.

    The real checkout is an operator-owned sibling of this repository; a test that
    compares against it is self-contained with this stand-in instead (PIPE-GATES-R136).
    """
    root = tmp_path / "agent-connector-sdk"
    mapping = root / "scion_sdk" / "ingest" / "mapping.py"
    mapping.parent.mkdir(parents=True)
    mapping.write_text(SDK_MAPPING, encoding="utf-8")
    return root


#: A stand-in workspace manifest: GitHub repository URLs the name reader picks up.
WORKSPACE_MANIFEST = """repositories:
- url: https://github.com/Org/leanix-agent.git
  description: x
- url: https://github.com/Org/air-quality-connector.git
"""


def build_workspace_manifest(tmp_path: Path) -> Path:
    """A stand-in workspace manifest under ``tmp_path``.

    The fleet workspace manifest sits next to a checkout and cannot exist everywhere;
    the IRI tests that need one are self-contained with this stand-in instead
    (PIPE-GATES-R136).
    """
    manifest = tmp_path / "workspace.yml"
    manifest.write_text(WORKSPACE_MANIFEST, encoding="utf-8")
    return manifest
