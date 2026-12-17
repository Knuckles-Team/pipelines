"""connector-standard member: a connector declares what it provides, in typed code (PIPE-CONNSPEC-R192).

``<package>/connector_declaration.py`` holds ``DECLARATION``, a ``ConnectorDeclaration`` of the Scion SDK
(``scion_sdk.manifest.connector_declaration``): the capabilities the core may ask this connector for, its
dashboard card and the protocols it enforces. A connector that provides nothing writes
``ConnectorDeclaration.provides_nothing(title=...)``. The check reads the file; the typed value and every named
tool and parameter are checked in the connector's own interpreter against the server it builds, the same way
``served_tools`` lists tools, so pipelines imports no ecosystem package. A refusal is one line starting with its code:

* ``DECLARATION_MISSING``: the package has no ``connector_declaration.py``;
* ``DECLARATION_INVALID``: ``DECLARATION`` is absent or is not a ``ConnectorDeclaration``;
* ``DECLARATION_DEFECT``: a capability names a tool or a parameter the server does not serve.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from pipelines_hooks.connector import served_tools
from pipelines_hooks.core.errors import Unavailable

MODULE = "connector_declaration"
MARKER = "PIPELINES-DECLARATION:"

PROBE = """
import importlib, json, sys
from scion_sdk.connector import build_server
from scion_sdk.manifest.connector_declaration import ConnectorDeclaration, declaration_problems
from scion_sdk.mcp.tool_surface import registered_tools
package = sys.argv[1]
declared = getattr(importlib.import_module(package + ".%s"), "DECLARATION", None)
if not isinstance(declared, ConnectorDeclaration):
    print("%s" + json.dumps({"invalid": type(declared).__name__}))
    raise SystemExit(0)
_, mcp = build_server(package, command_args=["--transport", "stdio"])
served = {
    name: sorted((getattr(tool, "parameters", None) or {}).get("properties") or {})
    for name, tool in registered_tools(mcp).items()
}
problems = [[p.capability, p.problem] for p in declaration_problems(declared, served)]
print("%s" + json.dumps({"problems": problems}))
""" % (MODULE, MARKER, MARKER)


def _run(root: Path, package: str) -> dict[str, object]:
    """The probe's answer, from the connector's own interpreter."""
    command = [*served_tools.interpreter(root), "-c", PROBE, package]
    try:
        done = subprocess.run(
            command, cwd=root, capture_output=True, text=True, timeout=served_tools.TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"provided: cannot start the connector interpreter: {exc}") from None
    lines = [line for line in done.stdout.splitlines() if line.startswith(MARKER)]
    if done.returncode or not lines:
        reason = (done.stderr.strip().splitlines() or ["no output"])[-1][:300]
        raise Unavailable(f"provided: the declaration of {package} could not be read: {reason}")
    payload: dict[str, object] = json.loads(lines[-1][len(MARKER) :])
    return payload


def check(root: Path) -> list[str]:
    """One refusal line per defect of the connector at ``root``; empty when it declares what it provides."""
    package = served_tools.connector_package(root)
    if package is None:
        return []
    if not (root / package / f"{MODULE}.py").is_file():
        return [
            f"DECLARATION_MISSING: {package}/{MODULE}.py holds no DECLARATION (use provides_nothing(title=...) if none)"
        ]
    answer = _run(root, package)
    if "invalid" in answer:
        return [
            f"DECLARATION_INVALID: {package}.{MODULE}.DECLARATION is a {answer['invalid']}, not a ConnectorDeclaration"
        ]
    problems = answer.get("problems")
    lines = problems if isinstance(problems, list) else []
    return [f"DECLARATION_DEFECT: {capability}: {problem}" for capability, problem in lines]


def main(argv: list[str]) -> int:
    """1 when the connector at the working directory does not declare what it provides, else 0."""
    del argv
    refusals = check(Path.cwd())
    for line in refusals:
        print(line, file=sys.stderr)
    if refusals:
        print("connector-provided: see reference/connector-surface.md", file=sys.stderr)
    return 1 if refusals else 0
