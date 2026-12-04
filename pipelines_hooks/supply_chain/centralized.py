"""DEP_NOT_CENTRALIZED: a shared dependency is declared once, in scion-sdk (PIPE-GATES-R109).

A pyproject that declares a package an scion-sdk extra (or its base install)
carries is refused, with the extra to use. The check reads every section a
requirement can sit in: ``[project].dependencies``, each optional extra, each
dependency group and the ``[tool.uv]`` override, constraint and dev lists.

The one exception path is a hard incompatibility: a ``## Dependency exceptions``
section of a ``specs/*/research.md`` names the package in backticks next to the
upstream issue link. Anything else, a silent pin included, is refused.

The rule is staged. Until ``CENTRALIZED_BLOCKING_FROM`` the gate prints the
findings as warnings; after it, or with ``PIPELINES_DEPS_BLOCKING=1``, they fail.
scion-sdk itself, medulla (which scion-sdk depends on) and the hook tool (which every repository installs) are exempt.
"""

from __future__ import annotations

import datetime
import os
import re
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pipelines_hooks.core.distributions import MEDULLA, SDK, is_distribution, normalized, requirement_name
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.sdk_extras import SDK_BASE, SDK_EXTRAS
from pipelines_hooks.supply_chain.finding import Finding

RULE = "DEP_NOT_CENTRALIZED"
#: Before this date the finding warns; from it the gate fails.
CENTRALIZED_BLOCKING_FROM = datetime.date(2026, 12, 18)
#: Set to 1 to enforce before the date.
BLOCKING_ENV = "PIPELINES_DEPS_BLOCKING"
STAGED_TAG = f"(warning; blocking from {CENTRALIZED_BLOCKING_FROM})"
_EXCEPTIONS_HEADING = re.compile(r"(?m)^##\s+Dependency exceptions\s*$")
_NEXT_HEADING = re.compile(r"(?m)^##\s")
_EXCEPTION_LINE = re.compile(r"`([A-Za-z0-9][A-Za-z0-9._-]*)`[^\n]*https://\S+")
_UV_LISTS = ("override-dependencies", "constraint-dependencies", "dev-dependencies")


def blocking(today: datetime.date | None = None) -> bool:
    """Whether a finding fails the gate."""
    return os.environ.get(BLOCKING_ENV) == "1" or (today or datetime.date.today()) >= CENTRALIZED_BLOCKING_FROM


#: The hook tool installs into the environment of every repository, so it cannot depend on scion-sdk.
HOOK_TOOL = "pipelines-hooks"


def exempt(project_name: str) -> bool:
    """scion-sdk declares the packages; medulla sits below it and the hook tool beside it, neither can depend on it."""
    return (
        is_distribution(project_name, SDK)
        or is_distribution(project_name, MEDULLA)
        or normalized(project_name) == HOOK_TOOL
    )


def recorded_exceptions(texts: list[str]) -> frozenset[str]:
    """Packages a ``## Dependency exceptions`` section names with an upstream link."""
    names: set[str] = set()
    for text in texts:
        for heading in _EXCEPTIONS_HEADING.finditer(text):
            tail = text[heading.end() :]
            following = _NEXT_HEADING.search(tail)
            section = tail[: following.start()] if following else tail
            names.update(normalized(m.group(1)) for m in _EXCEPTION_LINE.finditer(section))
    return frozenset(names)


def _table(parent: dict[str, Any], key: str) -> dict[str, Any]:
    value = parent.get(key)
    return value if isinstance(value, dict) else {}


def _sections(document: dict[str, Any]) -> dict[str, list[str]]:
    project = _table(document, "project")
    found: dict[str, list[str]] = {"[project.dependencies]": list(project.get("dependencies", []))}
    for key, values in _table(project, "optional-dependencies").items():
        found[f"[project.optional-dependencies.{key}]"] = list(values)
    for key, values in _table(document, "dependency-groups").items():
        found[f"[dependency-groups.{key}]"] = [v for v in values if isinstance(v, str)]
    uv = _table(_table(document, "tool"), "uv")
    for key in _UV_LISTS:
        found[f"[tool.uv.{key}]"] = [v for v in uv.get(key, []) if isinstance(v, str)]
    return found


def _advice(name: str) -> str | None:
    if name in SDK_EXTRAS:
        return f"depend on scion-sdk[{SDK_EXTRAS[name]}]"
    if name in SDK_BASE:
        return "the scion-sdk base install carries it; depend on scion-sdk"
    return None


def centralized_findings(
    label: str, repository: Path, sources: tuple[Path, ...], *, reader: Callable[[Path], str]
) -> list[Finding]:
    """One finding per package that a pyproject declares and scion-sdk carries."""
    pyproject = repository / "pyproject.toml"
    try:
        text = reader(pyproject)
        document = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, CannotRun):
        return []
    project = _table(document, "project")
    if exempt(str(project.get("name", ""))):
        return []
    allowed = recorded_exceptions(
        [
            _read(reader, path)
            for path in sources
            if path.name == "research.md" and path.parent.parent.name == "specs" and path.is_relative_to(repository)
        ]
    )
    findings: list[Finding] = []
    seen: set[str] = set()
    for where, requirements in _sections(document).items():
        for item in requirements:
            name = requirement_name(str(item))
            advice = _advice(name)
            if advice is None or name in allowed or name in seen:
                continue
            seen.add(name)
            line = text.count("\n", 0, max(text.find(str(item)), 0)) + 1
            findings.append(
                Finding(label, "pyproject.toml", line, RULE, f"{where} declares {str(item)!r} directly; {advice}")
            )
    return findings


def _read(reader: Callable[[Path], str], path: Path) -> str:
    try:
        return reader(path)
    except CannotRun:
        return ""
