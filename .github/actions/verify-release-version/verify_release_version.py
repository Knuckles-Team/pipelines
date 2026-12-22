"""Early release guard: the tag, the package version and PyPI must agree before any build (PIPE-RELEASE-R002).

A version already on PyPI is refused, except on a tag whose commit is older than the version's first upload:
a maintainer published that exact commit from an attested local build (PIPE-RELEASE-R029.3). The guard then
writes ``published=true`` to ``$GITHUB_OUTPUT`` and the hosted build and upload steps skip. When the index lacks
the wheel or the source distribution of that version, an upload stopped halfway: the guard writes
``published=false`` and the publish step completes it (PIPE-RELEASE-R018.6).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

VERSION = re.compile(r"[0-9]+(?:\.[0-9]+)*(?:(?:a|b|rc)[0-9]+)?(?:\.post[0-9]+)?(?:\.dev[0-9]+)?")
PYPI = "https://pypi.org"


class GuardError(ValueError):
    """A release identity disagreement; the message names the fix."""


class AlreadyOnIndex(GuardError):
    """The package version is on the index and nothing says a local release put it there."""


class AlreadyPublished(GuardError):
    """The tagged commit's version was published after that commit: a local release, not a stale tag."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise GuardError("PyPI redirect refused")


def read_toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise GuardError(f"cannot read {path}: {error}") from error


def attr_version(root: Path, document: dict, attr: str) -> str:
    """Read a setuptools ``attr`` version (``pkg.mod.__version__``) from the module source, never importing it."""
    module, _, variable = attr.rpartition(".")
    if not module or not variable:
        raise GuardError(f"setuptools version attr {attr!r} is not module.name")
    where = document.get("tool", {}).get("setuptools", {}).get("package-dir", {}).get("", "")
    base = root / where
    relative = Path(*module.split("."))
    path = next((c for c in (base / relative.with_suffix(".py"), base / relative / "__init__.py") if c.is_file()), None)
    if path is None:
        raise GuardError(f"setuptools version attr {attr!r}: no module source under {base}")
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as error:
        raise GuardError(f"cannot read {path}: {error}") from error
    for node in tree.body:
        targets = (
            node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        )
        if any(isinstance(t, ast.Name) and t.id == variable for t in targets):
            value = node.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                return value.value
    raise GuardError(f"setuptools version attr {attr!r} needs a literal string assignment in {path}")


def package_identity(root: Path) -> tuple[str, str, str]:
    """Return (name, version, where) as the build will stamp them.

    A static ``[project].version`` wins. A dynamic version is the maturin manifest's
    ``[package].version`` (``[tool.maturin] manifest-path``, default ``Cargo.toml``).
    """
    document = read_toml(root / "pyproject.toml")
    project = document.get("project", {})
    name = project.get("name")
    if not isinstance(name, str) or not name:
        raise GuardError("pyproject.toml has no [project].name")
    version = project.get("version")
    if isinstance(version, str):
        return name, version, "pyproject.toml [project].version"
    if "version" not in project.get("dynamic", []):
        raise GuardError("pyproject.toml has neither a static nor a dynamic [project].version")
    attr = document.get("tool", {}).get("setuptools", {}).get("dynamic", {}).get("version", {}).get("attr")
    if isinstance(attr, str):
        return name, attr_version(root, document, attr), f"{attr} (setuptools dynamic attr)"
    manifest = document.get("tool", {}).get("maturin", {}).get("manifest-path", "Cargo.toml")
    cargo = read_toml(root / manifest).get("package", {}).get("version")
    if not isinstance(cargo, str):
        raise GuardError(f"dynamic version needs a literal [package].version in {manifest}")
    return name, cargo, f"{manifest} [package].version"


def pypi_has_version(name: str, version: str, base: str = PYPI) -> bool | str:
    """False when the version is absent; else its earliest file upload time (ISO 8601), or True with no files."""
    url = f"{base.rstrip('/')}/pypi/{quote(name.lower(), safe='')}/{quote(version, safe='')}/json"
    try:
        with build_opener(NoRedirect()).open(Request(url), timeout=20) as response:
            document = json.loads(response.read(4 * 1024 * 1024))
        times = sorted(str(f.get("upload_time_iso_8601") or "") for f in document.get("urls") or [])
        times = [t for t in times if t]
        return times[0] if times else True
    except HTTPError as error:
        if error.code == 404:
            return False
        raise GuardError(f"PyPI lookup failed (HTTP {error.code}); refusing to release unverified") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise GuardError(f"PyPI lookup failed ({error}); refusing to release unverified") from error


def pypi_lacks(name: str, version: str, base: str = PYPI) -> list[str]:
    """The kinds of file (wheel, source distribution) the index does not serve for a version it knows."""
    url = f"{base.rstrip('/')}/pypi/{quote(name.lower(), safe='')}/{quote(version, safe='')}/json"
    try:
        with build_opener(NoRedirect()).open(Request(url), timeout=20) as response:
            kinds = {item.get("packagetype") for item in json.loads(response.read(4 * 1024 * 1024))["urls"]}
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as error:
        raise GuardError(f"PyPI lookup failed ({error}); refusing to release unverified") from error
    return sorted({"bdist_wheel", "sdist"} - kinds)


def instant(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def commit_time(root: Path) -> str:
    """The checked-out commit's committer time, ISO 8601; empty when git cannot say."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%cI", "HEAD"], capture_output=True, text=True, check=False
        )
    except OSError:
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def verify(root: Path, ref: str, pypi_base: str = PYPI, *, lookup=None, committed: str = "") -> str:
    name, version, where = package_identity(root)
    if VERSION.fullmatch(version) is None:
        raise GuardError(f"{where} is {version!r}, not a release version")
    if ref.startswith("refs/tags/"):
        tag = ref.removeprefix("refs/tags/")
        if tag != f"v{version}":
            raise GuardError(
                f"tag {tag} does not match package version {version} ({where}) at this commit. Bump the version, "
                f"merge it, and tag the merged commit. If nothing was published, delete the tag and re-tag."
            )
    found = (lookup or pypi_has_version)(name, version, pypi_base)
    if found:
        uploaded = instant(found) if isinstance(found, str) else None
        made = instant(committed) if committed else None
        if ref.startswith("refs/tags/") and uploaded and made and uploaded >= made:
            raise AlreadyPublished(
                f"{name} {version} was published at {found}, after this commit ({committed}): "
                f"a maintainer released this commit from an attested local build; the hosted upload skips."
            )
        raise AlreadyOnIndex(
            f"{name} {version} is already on PyPI; PyPI never accepts a version twice. "
            f"Bump to the next version, merge it, and tag that commit."
        )
    return version


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument(
        "--ref", default="", help="git ref, for example refs/tags/v1.2.3; a non-tag skips the tag check"
    )
    parser.add_argument("--pypi", default=PYPI)
    parser.add_argument(
        "--skip-published",
        action="store_true",
        help="a version already on the index is a package that did not change (PIPE-RELEASE-R019.5): skip it, do not refuse",
    )
    arguments = parser.parse_args(argv)
    root = Path(arguments.root)
    committed = commit_time(root) if arguments.ref.startswith("refs/tags/") else ""
    try:
        version = verify(root, arguments.ref, arguments.pypi, committed=committed)
    except AlreadyPublished as error:
        return already_published(root, arguments.pypi, error)
    except AlreadyOnIndex as error:
        if not arguments.skip_published:
            print(f"::error::Release version blocked: {error}", file=sys.stderr)
            return 1
        print(f"::notice::Package unchanged, nothing to publish: {error}")
        write_output("published", "true")
        return 0
    except GuardError as error:
        print(f"::error::Release version blocked: {error}", file=sys.stderr)
        return 1
    print(f"Release version verified: {version} (tag and package agree; not on PyPI)")
    write_output("published", "false")
    return 0


def already_published(root: Path, pypi_base: str, reason: AlreadyPublished) -> int:
    """Skip a complete release; let the publish step finish one whose upload stopped halfway."""
    name, version, _ = package_identity(root)
    try:
        lacking = pypi_lacks(name, version, pypi_base)
    except GuardError as error:
        print(f"::error::Release version blocked: {error}", file=sys.stderr)
        return 1
    if lacking:
        print(f"::notice::{name} {version} is on PyPI without {' and '.join(lacking)}; this run completes the upload")
    else:
        print(f"::notice::Release already published: {reason}")
    write_output("published", "false" if lacking else "true")
    return 0


def write_output(key: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(f"{key}={value}\n")


if __name__ == "__main__":
    raise SystemExit(main())
