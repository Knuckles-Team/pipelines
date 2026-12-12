"""formal provision: establish the pinned toolchain, or refuse with a reason.

The formal gate never passes by absence (PIPE-CONNSPEC-R191.2). When the
pinned release is not installed, provisioning establishes it: elan itself
first — the official installer, downloaded from its canonical URL and run
under the first elan home (the XDG data-dir home by default) — then the
pinned release through ``elan toolchain install``. The pin verifies what
landed: the release digest is checked when the pin loads, and the installed
toolchain must report the pinned version before any build runs. A step that
cannot complete — offline, no writable home, a failed installer — raises
:class:`ProvisionError` carrying the reason, and the caller refuses with
``FORMAL_PROVISION_FAILED``; the gate never exits zero without having
checked.
"""

from __future__ import annotations

import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from pipelines_hooks.core.settings import process_environment
from pipelines_hooks.formal.toolchain import Pin, elan_roots, find_toolchain, load_pin

#: The official elan installer: the same URL the reusable workflow installs from.
BOOTSTRAP_URL = "https://elan.lean-lang.org/elan-init.sh"

#: The refusal code of a provisioning that cannot complete.
PROVISION_FAILED = "FORMAL_PROVISION_FAILED"

#: Wall-clock budgets: the installer is small, a toolchain release is not.
INSTALLER_TIMEOUT_S = 120
TOOLCHAIN_TIMEOUT_S = 1800


class ProvisionError(RuntimeError):
    """A provisioning step cannot complete; the caller refuses with the reason."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def find_elan() -> Path | None:
    """The elan executable under a known elan home, or None when no home carries one."""
    for root in elan_roots():
        candidate = root / "bin" / "elan"
        if candidate.is_file():
            return candidate
    return None


def download_installer(dest: Path) -> Path:
    """Download the official installer to ``dest``; an unreachable source refuses by reason."""
    try:
        with urllib.request.urlopen(BOOTSTRAP_URL, timeout=INSTALLER_TIMEOUT_S) as response:
            payload = response.read()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ProvisionError(
            f"the elan installer could not be downloaded ({exc}); the host cannot reach {BOOTSTRAP_URL}"
        ) from exc
    if not payload:
        raise ProvisionError("the elan installer download was empty")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(payload)
    return dest


def install_elan(home: Path, installer: Path) -> Path:
    """Run the official installer under ``home``; return the installed elan executable."""
    env = process_environment()
    env["ELAN_HOME"] = str(home)
    try:
        result = subprocess.run(
            ["sh", str(installer), "-y", "--default-toolchain", "none"],
            env=env,
            capture_output=True,
            text=True,
            timeout=INSTALLER_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProvisionError(f"the elan installer could not run ({exc})") from exc
    if result.returncode != 0:
        raise ProvisionError(f"the elan installer failed: {(result.stderr or result.stdout).strip()[-300:]}")
    elan = home / "bin" / "elan"
    if not elan.is_file():
        raise ProvisionError(f"the elan installer completed without an executable under {home / 'bin'}")
    return elan


def install_toolchain(elan: Path, release: str) -> None:
    """Install exactly the pinned release through ``elan``; the install never widens the pin."""
    env = process_environment()
    env["ELAN_HOME"] = str(elan.parent.parent)
    try:
        result = subprocess.run(
            [str(elan), "toolchain", "install", release],
            env=env,
            capture_output=True,
            text=True,
            timeout=TOOLCHAIN_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProvisionError(f"elan could not run the toolchain install ({exc})") from exc
    if result.returncode != 0:
        raise ProvisionError(f"elan could not install {release}: {(result.stderr or result.stdout).strip()[-300:]}")


def ensure_pin(root: Path) -> tuple[Pin, Path]:
    """Verify the pin, provisioning the toolchain when the pinned release is absent.

    Returns the verified pin and the pinned toolchain's bin directory. A
    missing, malformed or drifted pin file refuses with :class:`PinError`:
    provisioning never widens a pin. A step that cannot complete raises
    :class:`ProvisionError`. The pinned release must report its version
    before the caller builds anything.
    """
    pin = load_pin(root)
    toolchain = find_toolchain(pin)
    if toolchain is None:
        _provision(pin)
        toolchain = find_toolchain(pin)
    if toolchain is None:
        raise ProvisionError(
            f"{pin.release} is still absent after provisioning; no elan home reports the pinned version"
        )
    return pin, toolchain


def _provision(pin: Pin) -> None:
    """Establish the pinned release: elan first, downloaded when no home carries one."""
    elan = find_elan()
    if elan is None:
        home = elan_roots()[0]
        installer = download_installer(home / "elan-init.sh")
        elan = install_elan(home, installer)
    install_toolchain(elan, pin.release)
