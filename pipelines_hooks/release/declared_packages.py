"""release-packages: the ordered packages one repository publishes (PIPE-RELEASE-R019.5).

    pipelines-hook release-packages [--root R]

A repository declares the packages it publishes in the root ``pyproject.toml``::

    [tool.pipelines]
    release-packages = ["frappe_app", "."]

Each entry is a directory, relative to the repository root, that holds a ``pyproject.toml``; ``"."`` is the
repository's own package, the one the release tag names. The list is the publish order. A repository with no
declaration publishes ``"."`` alone, as before. The command prints one JSON array, in publish order, with the
``directory``, ``name``, ``version``, ``root`` flag and the ``after`` pairs (name, version of every package
listed before it) of each package, which the release workflow reads as its
job matrix. Refusals (exit status 2, ``CannotRun``): ``PACKAGES_INVALID`` (not a list of distinct relative
directories), ``PACKAGES_MISSING`` (no ``pyproject.toml`` or no name and version), ``PACKAGES_DUPLICATE`` (two
entries name one distribution), ``PACKAGES_ORDER`` (a package requires a declared package listed after it).
"""

from __future__ import annotations

import argparse
import json
import re
import tomllib
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path, PurePosixPath

from pipelines_hooks.core.errors import CannotRun

_REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


@dataclass(frozen=True)
class Package:
    """One declared package: where it lives and what it is called."""

    directory: str
    name: str
    version: str
    root: bool
    after: tuple[tuple[str, str], ...] = ()


def _normalised(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _load(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise CannotRun(f"PACKAGES_MISSING: cannot read {path}: {exc}") from exc


def _directories(document: dict) -> list[str]:
    section = document.get("tool", {}).get("pipelines", {})
    declared = section.get("release-packages", ["."]) if isinstance(section, dict) else ["."]
    if not isinstance(declared, list) or not declared or not all(isinstance(item, str) for item in declared):
        raise CannotRun("PACKAGES_INVALID: [tool.pipelines] release-packages must be a non-empty list of directories")
    cleaned: list[str] = []
    for item in declared:
        path = PurePosixPath(item)
        if path.is_absolute() or ".." in path.parts or "\\" in item:
            raise CannotRun(f"PACKAGES_INVALID: {item!r} is not a directory inside the repository")
        cleaned.append(str(path))
    if len(set(cleaned)) != len(cleaned):
        raise CannotRun("PACKAGES_INVALID: a directory is declared twice")
    return cleaned


def _package(root: Path, directory: str) -> tuple[Package, set[str]]:
    document = _load(root / directory / "pyproject.toml")
    project = document.get("project", {})
    name, version = project.get("name"), project.get("version")
    if not isinstance(name, str) or not isinstance(version, str) or not name or not version:
        raise CannotRun(f"PACKAGES_MISSING: {directory}/pyproject.toml needs a project name and a literal version")
    requires = {
        _normalised(found.group(1))
        for requirement in project.get("dependencies", [])
        if isinstance(requirement, str) and (found := _REQUIREMENT_NAME.match(requirement))
    }
    return Package(directory, name, version, directory == "."), requires


def resolve(root: Path) -> list[Package]:
    """The declared packages in publish order, or a refusal."""
    directories = _directories(_load(root / "pyproject.toml"))
    loaded = [_package(root, directory) for directory in directories]
    names = [_normalised(package.name) for package, _ in loaded]
    if len(set(names)) != len(names):
        raise CannotRun("PACKAGES_DUPLICATE: two declared directories build one distribution")
    for position, (package, requires) in enumerate(loaded):
        later = {names[index] for index in range(position + 1, len(names))}
        if requires & later:
            raise CannotRun(
                f"PACKAGES_ORDER: {package.name} requires {sorted(requires & later)[0]}, which is declared after it"
            )
    ordered: list[Package] = []
    for package, _ in loaded:
        earlier = tuple((previous.name, previous.version) for previous in ordered)
        ordered.append(replace(package, after=earlier))
    return ordered


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="release-packages", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="the repository root (default: .)")
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps([asdict(package) for package in resolve(args.root)]))
    return 0
