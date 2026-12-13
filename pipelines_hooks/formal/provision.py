"""formal provision: establish the pinned toolchain from verified archives, or refuse.

The formal gate never passes by absence (PIPE-CONNSPEC-R191.2). When the
pinned release is not installed, provisioning establishes it from the
archives the pin declares for this host platform: every archive is
downloaded and its sha256 verified against the pin before anything is
executed or extracted — an archive whose bytes do not match refuses the run
with ``FORMAL_TOOLCHAIN_MISMATCH``. The verified bootstrap archive's
installer binary installs the launcher under the first elan home (the XDG
data-dir home by default) when no home carries one; the verified toolchain
archive is extracted and linked as the pinned release through the
launcher's own ``toolchain link``; the installed binary must report the
pinned version before any build runs. A step that cannot complete — an
unreachable source, an unsupported platform, a failed installer — raises
:class:`ProvisionError` carrying the reason, and the caller refuses with
``FORMAL_PROVISION_FAILED``; the gate never exits zero without having
checked.
"""

from __future__ import annotations

import hashlib
import os
import platform as host_platform
import shutil
import subprocess
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from pipelines_hooks.core.settings import process_environment
from pipelines_hooks.formal.toolchain import (
    PLATFORMS,
    TOOLCHAIN_MISMATCH,
    Pin,
    PinError,
    elan_roots,
    find_toolchain,
    load_pin,
)

#: The refusal code of a provisioning that cannot complete.
PROVISION_FAILED = "FORMAL_PROVISION_FAILED"

#: Wall-clock budgets: a download read, the installer run and the link each stay bounded.
DOWNLOAD_TIMEOUT_S = 600
INSTALLER_TIMEOUT_S = 120
LINK_TIMEOUT_S = 120

_CHUNK = 1 << 20


class ProvisionError(RuntimeError):
    """A provisioning step cannot complete; the caller refuses with the reason."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def platform_key() -> str:
    """The pinned platform key of this host; an unpinned host refuses by reason."""
    system = host_platform.system()
    machine = host_platform.machine().lower()
    if system == "Linux" and machine == "x86_64":
        return "linux-x86_64"
    if system == "Linux" and machine == "aarch64":
        return "linux-aarch64"
    if system == "Darwin" and machine == "arm64":
        return "macos-arm64"
    if system == "Windows" and machine in ("amd64", "x86_64"):
        return "windows-x86_64"
    raise ProvisionError(
        f"the host platform {system} {machine} is not one of the pinned platforms ({', '.join(PLATFORMS)})"
    )


def find_elan() -> Path | None:
    """The elan executable under a known elan home, or None when no home carries one."""
    for root in elan_roots():
        for name in ("elan", "elan.exe"):
            candidate = root / "bin" / name
            if candidate.is_file():
                return candidate
    return None


def download_verified(url: str, archive: str, digest: str, dest_dir: Path) -> Path:
    """Download ``url`` as ``archive`` and verify the bytes against the pinned digest.

    The download lands in ``dest_dir``; a byte mismatch deletes it and refuses
    with ``FORMAL_TOOLCHAIN_MISMATCH`` — unverified bytes are never executed
    or extracted — and an unreachable source refuses by reason.
    """
    dest = dest_dir / archive
    try:
        stream = urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_S)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ProvisionError(
            f"the archive {archive} could not be downloaded ({exc}); the host cannot reach the declared source"
        ) from exc
    hasher = hashlib.sha256()
    try:
        dest_dir.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as output:
            while chunk := stream.read(_CHUNK):
                output.write(chunk)
                hasher.update(chunk)
    except (urllib.error.URLError, OSError) as exc:
        dest.unlink(missing_ok=True)
        raise ProvisionError(f"the download of {archive} failed ({exc})") from exc
    finally:
        stream.close()
    if hasher.hexdigest() != digest:
        dest.unlink(missing_ok=True)
        raise PinError(
            TOOLCHAIN_MISMATCH,
            f"the downloaded archive {archive} does not match its pinned digest "
            f"(expected {digest}, got {hasher.hexdigest()})",
        )
    return dest


def extract_archive(archive: Path, dest: Path) -> Path:
    """Extract a verified archive into ``dest``; the archive name picks the reader."""
    dest.mkdir(parents=True, exist_ok=True)
    name = archive.name
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(dest)
    elif name.endswith(".tar.gz") or name.endswith(".tgz"):
        with tarfile.open(archive) as bundle:
            bundle.extractall(dest, filter="data")
    else:
        raise ProvisionError(f"the archive {name} has no known format; the pin declares zip or tar.gz archives")
    return dest


def install_elan(home: Path, archive: Path) -> Path:
    """Extract the verified bootstrap archive and run its installer binary under ``home``."""
    staging = home / "bootstrap"
    if staging.exists():
        shutil.rmtree(staging)
    extract_archive(archive, staging)
    binary = staging / ("elan-init.exe" if os.name == "nt" else "elan-init")
    if not binary.is_file():
        raise ProvisionError(f"the bootstrap archive carries no installer binary for this host: {binary} is absent")
    if os.name != "nt":
        binary.chmod(0o755)
    env = process_environment()
    env["ELAN_HOME"] = str(home)
    try:
        result = subprocess.run(
            [str(binary), "-y", "--no-modify-path", "--default-toolchain", "none"],
            env=env,
            cwd=str(home),
            capture_output=True,
            text=True,
            timeout=INSTALLER_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProvisionError(f"the bootstrap installer could not run ({exc})") from exc
    if result.returncode != 0:
        raise ProvisionError(f"the bootstrap installer failed: {(result.stderr or result.stdout).strip()[-300:]}")
    elan = home / "bin" / ("elan.exe" if os.name == "nt" else "elan")
    if not elan.is_file():
        raise ProvisionError(f"the bootstrap installer completed without an executable under {home / 'bin'}")
    shutil.rmtree(staging, ignore_errors=True)
    return elan


def link_toolchain(elan: Path, home: Path, archive: Path, pin: Pin) -> None:
    """Extract the verified toolchain archive and link it as the pinned release.

    The archive lands under the elan home's ``archives`` directory (the link
    target must persist); the launcher's ``toolchain link`` validates the
    extracted layout and creates the toolchain registration. A stale
    registration is cleared first; a real tree the mechanism does not own is
    refused, never deleted.
    """
    version_dir = home / "archives" / pin.version
    if version_dir.exists():
        shutil.rmtree(version_dir)
    extract_archive(archive, version_dir)
    toolchain_dir = _find_toolchain_dir(version_dir)
    _restore_exec_bits(toolchain_dir / "bin")
    registration = home / "toolchains" / pin.release.replace("/", "--").replace(":", "---")
    _clear_registration(registration)
    env = process_environment()
    env["ELAN_HOME"] = str(home)
    try:
        result = subprocess.run(
            [str(elan), "toolchain", "link", pin.release, str(toolchain_dir)],
            env=env,
            capture_output=True,
            text=True,
            timeout=LINK_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProvisionError(f"elan could not run the toolchain link ({exc})") from exc
    if result.returncode != 0:
        raise ProvisionError(f"elan could not link {pin.release}: {(result.stderr or result.stdout).strip()[-300:]}")


def _find_toolchain_dir(root: Path) -> Path:
    """The extracted directory that carries the toolchain's ``bin`` tree."""
    for bin_dir in sorted(root.rglob("bin")):
        if any((bin_dir / name).is_file() for name in ("lean", "lean.exe")):
            return bin_dir.parent
    raise ProvisionError(f"the extracted toolchain archive carries no bin tree with a lean binary under {root}")


def _restore_exec_bits(bin_dir: Path) -> None:
    """A zip archive does not carry unix modes: every extracted binary gets its exec bit back."""
    if os.name == "nt":
        return
    for path in bin_dir.rglob("*"):
        if path.is_file():
            path.chmod(0o755)


def _clear_registration(registration: Path) -> None:
    """Clear a stale registration so the link is deterministic; refuse to delete a real tree."""
    if registration.is_symlink() or registration.is_file():
        registration.unlink()
    elif registration.is_dir():
        try:
            registration.rmdir()
        except OSError as exc:
            raise ProvisionError(
                f"the elan toolchains path {registration} is not empty and the mechanism will not delete it ({exc})"
            ) from exc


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
    """Establish the pinned release: every needed archive verified before anything runs."""
    declared = pin.platforms[platform_key()]
    home = elan_roots()[0]
    downloads = home / "downloads"
    elan = find_elan()
    if elan is None:
        bootstrap = download_verified(
            declared.bootstrap.url, declared.bootstrap.archive, declared.bootstrap.digest, downloads
        )
        toolchain_archive = download_verified(
            declared.toolchain.url, declared.toolchain.archive, declared.toolchain.digest, downloads
        )
        elan = install_elan(home, bootstrap)
        bootstrap.unlink(missing_ok=True)
    else:
        toolchain_archive = download_verified(
            declared.toolchain.url, declared.toolchain.archive, declared.toolchain.digest, downloads
        )
    link_toolchain(elan, home, toolchain_archive, pin)
    toolchain_archive.unlink(missing_ok=True)
