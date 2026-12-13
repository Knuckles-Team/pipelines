"""The tools a connector's built server actually registers, and the census it serves.

Source parsing cannot see the tools the Scion SDK derives from a client class,
so a check that counts tools asks the server instead. This module builds the
connector's server in the connector's own interpreter, lists the tools its
local provider registers, and reads back each name, its input properties and
the condensed surface census the SDK stamps on the served server
(``scion_sdk.mcp.condensed_surface.condensed_census``). Pipelines imports no
ecosystem package: the probe is a fixed script run in a child process.

The interpreter is ``$PIPELINES_CONNECTOR_PYTHON``, else ``<root>/.venv``'s
Python, else ``uv run --frozen python`` in the root. A probe that cannot build
the server raises :class:`~pipelines_hooks.core.errors.Unavailable` with the
reason, so CI fails closed and a local run prints ``SKIPPED``. A census that
violates the wire contract is refused the same way, never silently fallen back
on; a server that carries no census (a connector on an older SDK) reports an
empty census and the checks keep name matching.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pipelines_hooks.core.errors import Unavailable

ENTRY_POINT_GROUP = "scion_sdk.connector"
TIMEOUT_SECONDS = 300
MARKER = "PIPELINES-SERVED-TOOLS:"

PROBE = (
    """
import json, sys
from scion_sdk.connector import build_server
from scion_sdk.mcp.tool_surface import registered_tools
try:
    from scion_sdk.mcp.condensed_surface import condensed_census
except ImportError:
    condensed_census = None
_, mcp = build_server(sys.argv[1], command_args=["--transport", "stdio"])
tools = []
for name, tool in sorted(registered_tools(mcp).items()):
    schema = getattr(tool, "parameters", None) or {}
    tools.append({"name": name, "properties": sorted((schema.get("properties") or {}))})
census = condensed_census(mcp) if condensed_census is not None else {}
print("%s" + json.dumps({"tools": tools, "census": census}))
"""
    % MARKER
)


@dataclass(frozen=True)
class ServedTool:
    """One registered tool: its name and its input property names."""

    name: str
    properties: tuple[str, ...]


@dataclass(frozen=True)
class ServedSurface:
    """The tools the built server registers and the condensed surface census it carries."""

    tools: tuple[ServedTool, ...]
    census: dict[str, dict[str, Any]]


def connector_package(root: Path) -> str | None:
    """The package the one ``scion_sdk.connector`` entry point names, or ``None``."""
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return None
    points = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {}).get("entry-points", {})
    group = points.get(ENTRY_POINT_GROUP, {})
    if len(group) != 1:
        return None
    return str(next(iter(group.values()))).split(":", 1)[0].split(".", 1)[0].strip()


def interpreter(root: Path) -> list[str]:
    explicit = os.environ.get("PIPELINES_CONNECTOR_PYTHON")
    if explicit:
        return [explicit]
    venv = root / ".venv" / "bin" / "python"
    if venv.is_file():
        return [str(venv)]
    uv = shutil.which("uv")
    if uv:
        return [uv, "run", "--frozen", "--quiet", "python"]
    raise Unavailable("served-tools: no connector interpreter (set PIPELINES_CONNECTOR_PYTHON, or install uv)")


def _check_census(census: Any, names: set[str]) -> dict[str, dict[str, Any]]:
    """The served census against the wire contract; a violation is a served-surface error.

    An entry whose ``resource`` is not a non-empty string, a ``methods`` or ``actions``
    enum that is not a list of strings, an ``operations`` value that is not a list of
    ``(method, path, operation_id)`` string triples, or a census key the server does not
    serve as a tool is refused, never silently fallen back on (PIPE-CONNSPEC-R197).
    """
    if not isinstance(census, dict):
        raise Unavailable(f"served-tools: the served census is not a mapping: {type(census).__name__}")
    checked: dict[str, dict[str, Any]] = {}
    for tool, entry in census.items():
        if tool not in names:
            raise Unavailable(f"served-tools: the served census names {tool}, which the server does not serve")
        if not isinstance(entry, dict):
            raise Unavailable(f"served-tools: the served census entry of {tool} is not a mapping")
        resource = entry.get("resource")
        if not isinstance(resource, str) or not resource:
            raise Unavailable(f"served-tools: the served census entry of {tool} has no resource name")
        for enum in ("methods", "actions"):
            if not isinstance(entry.get(enum), list) or not all(isinstance(v, str) for v in entry[enum]):
                raise Unavailable(
                    f"served-tools: the served census entry of {tool} has a {enum} enum that is not a list of strings"
                )
        operations = entry.get("operations")
        if not isinstance(operations, list) or not all(
            isinstance(op, list) and len(op) == 3 and all(isinstance(v, str) for v in op) for op in operations
        ):
            raise Unavailable(
                f"served-tools: the served census entry of {tool} has operations that are not "
                "(method, path, operation_id) string triples"
            )
        checked[tool] = entry
    return checked


def served_surface(root: Path) -> ServedSurface | None:
    """The tools the built server registers and its served census; ``None`` when ``root`` declares no connector."""
    package = connector_package(root)
    if package is None:
        return None
    command = [*interpreter(root), "-c", PROBE, package]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"served-tools: cannot start the connector interpreter: {exc}") from None
    lines = [line for line in done.stdout.splitlines() if line.startswith(MARKER)]
    if done.returncode or not lines:
        reason = (done.stderr.strip().splitlines() or ["no output"])[-1][:300]
        raise Unavailable(f"served-tools: the server of {package} did not build: {reason}")
    payload = json.loads(lines[-1][len(MARKER) :])
    tools = [ServedTool(str(item["name"]), tuple(item.get("properties") or ())) for item in payload["tools"]]
    census = _check_census(payload.get("census"), {tool.name for tool in tools})
    return ServedSurface(tuple(tools), census)


def covers(tool: str, method: str) -> bool:
    """A served tool name covers a client method when it is the method or ends in ``_<method>``."""
    return tool == method or tool.endswith("_" + method)
