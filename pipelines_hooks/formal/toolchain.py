"""The pinned prover toolchain and its library cache, as declared data.

The pin file ``formal/toolchain.toml`` declares one prover toolchain release and
its library cache, each with a sha256 digest (MEDULLA-FORMAL-VERIFICATION-R001.1
schema, which every repository reuses). A check run reads the pin before any
build: a check verdict is a function of the model content and the pin alone.

Refusals, by name:

* ``FORMAL_TOOLCHAIN_MISMATCH`` — the pin file is missing, malformed, or its
  declared digest does not match the declared release/libraries; or the
  installed toolchain is not the pinned release.
* ``FORMAL_TOOLCHAIN_MISSING`` — no toolchain is installed under any known
  elan home.

The refusal codes belong to the one taxonomy; a drifted or absent toolchain
never produces a check verdict.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path

from pipelines_hooks.core.settings import setting

#: The refusal codes of the pin row, as data.
TOOLCHAIN_MISMATCH = "FORMAL_TOOLCHAIN_MISMATCH"
TOOLCHAIN_MISSING = "FORMAL_TOOLCHAIN_MISSING"

#: The pin file, repo-relative.
PIN_FILE = "formal/toolchain.toml"

_VERSION_RE = re.compile(r"Lean \(version ([^,]+),")


class PinError(RuntimeError):
    """A pin or toolchain refusal, named by its code."""

    def __init__(self, code: str, reason: str) -> None:
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason


@dataclass(frozen=True)
class Pin:
    """The declared pin: one toolchain release and one library cache."""

    release: str
    digest: str
    libraries: tuple[dict[str, str], ...]
    libraries_digest: str

    @property
    def version(self) -> str:
        """The release version, without the ``provider/package:`` prefix."""
        return self.release.rsplit(":", 1)[-1].lstrip("v")


def sha256_text(text: str) -> str:
    """The sha256 hex digest of ``text`` (UTF-8), the digest scheme of the pin."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_libraries(entries: list[dict[str, str]]) -> str:
    """The canonical serialization a library-cache digest is taken of."""
    return json.dumps(entries, sort_keys=True, separators=(",", ":"))


def load_pin(root: Path) -> Pin:
    """Read and verify the pin file; a drift or a malformed pin refuses by name."""
    path = root / PIN_FILE
    if not path.is_file():
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE} is absent: the toolchain is not pinned")
    try:
        declared = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError, UnicodeError) as exc:
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE} is not valid TOML ({exc})") from exc
    toolchain = declared.get("toolchain")
    libraries = declared.get("libraries")
    if not isinstance(toolchain, dict) or not isinstance(libraries, dict):
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE} needs [toolchain] and [libraries] sections")
    release = toolchain.get("release")
    digest = toolchain.get("digest")
    if not isinstance(release, str) or not release.strip():
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE}: [toolchain] release is missing")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE}: [toolchain] digest is not a sha256 hex digest")
    if sha256_text(release.strip()) != digest:
        raise PinError(
            TOOLCHAIN_MISMATCH,
            f"{PIN_FILE}: the declared release {release!r} does not match its digest",
        )
    entries = libraries.get("entries")
    entries_digest = libraries.get("digest")
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE}: [libraries] entries must be a list of tables")
    if not isinstance(entries_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", entries_digest):
        raise PinError(TOOLCHAIN_MISMATCH, f"{PIN_FILE}: [libraries] digest is not a sha256 hex digest")
    if sha256_text(canonical_libraries(entries)) != entries_digest:
        raise PinError(
            TOOLCHAIN_MISMATCH,
            f"{PIN_FILE}: the declared library entries do not match their digest",
        )
    return Pin(
        release=release.strip(),
        digest=digest,
        libraries=tuple(entries),
        libraries_digest=entries_digest,
    )


def elan_roots() -> list[Path]:
    """The elan homes a toolchain may be installed under, in discovery order.

    The explicit overrides come first, then the XDG data-dir home the
    provisioning mechanism installs under, then elan's own legacy home.
    """
    roots: list[Path] = []
    for name in ("FORMAL_ELAN_HOME", "ELAN_HOME"):
        value = setting(name)
        if value:
            roots.append(Path(value))
    data = setting("XDG_DATA_HOME")
    share = Path(data) if data else Path.home() / ".local" / "share"
    roots.append(share / "elan")
    roots.append(Path.home() / ".elan")
    return roots


def _lean_version(binary: Path) -> str | None:
    """The version string ``lean --version`` reports, or None when it does not run."""
    try:
        result = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    match = _VERSION_RE.search(result.stdout)
    return match.group(1) if match else None


def installed_toolchains() -> list[tuple[Path, str]]:
    """Every installed lean toolchain as ``(bin dir, version)``, in discovery order."""
    found: list[tuple[Path, str]] = []
    for root in elan_roots():
        toolchains = root / "toolchains"
        if not toolchains.is_dir():
            continue
        for candidate in sorted(toolchains.iterdir()):
            binary = candidate / "bin" / "lean"
            if not binary.is_file() or not (candidate / "bin" / "lake").is_file():
                continue
            version = _lean_version(binary)
            if version is not None:
                found.append((candidate / "bin", version))
    return found


def find_toolchain(pin: Pin) -> Path | None:
    """The bin directory of the installed pinned toolchain, or None when absent.

    A candidate is an elan toolchain directory whose ``lean --version`` reports
    the pinned version and which carries both ``lean`` and ``lake``.
    """
    for binary, version in installed_toolchains():
        if version == pin.version:
            return binary
    return None


def verify_pin(root: Path) -> tuple[Pin, Path]:
    """Load the pin, then find and version-verify the installed toolchain.

    Raises :class:`PinError` with ``FORMAL_TOOLCHAIN_MISMATCH`` on a drifted or
    malformed pin, and on a toolchain present but not the pinned release; and
    ``FORMAL_TOOLCHAIN_MISSING`` when no lean toolchain is installed at all.
    Never builds anything.
    """
    pin = load_pin(root)
    installed = installed_toolchains()
    toolchain = find_toolchain(pin)
    if toolchain is not None:
        return pin, toolchain
    if installed:
        seen = ", ".join(sorted({version for _, version in installed}))
        raise PinError(
            TOOLCHAIN_MISMATCH,
            f"the installed toolchain is not the pinned {pin.release} (installed: {seen})",
        )
    raise PinError(
        TOOLCHAIN_MISSING,
        f"no {pin.release} toolchain is installed; run scripts/formal_setup.py",
    )
