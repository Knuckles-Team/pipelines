"""lean-boundary: the engine never spawns the Lean toolchain outside a connector.

Only a connector repository owns a `lean` or `lake` process spawn: the repository
declares the `scion_sdk.connector` entry point in its `pyproject.toml` and the
toolchain call lives inside its connector package. Every other repository — the
knowledge engine included — reaches machine-checked proofs through the connector's
served tools and records the returned receipts through its claim surface; it never
runs the checker itself. The boundary is the section "Lean toolchain boundary" of
reference/ecosystem-boundaries.md and the row PIPE-GATES-R113.

The scan is grep-style over the tracked Python and Rust sources, best effort by
design: a Python finding is one `subprocess`, `os.system`, `os.execv*` or
`os.spawn*` call whose first argument text names `lean` or `lake`; a Rust finding
is one `Command::new` call whose argument text names either word. A spawn built
from a value the scan cannot read is not a finding; the boundary is enforced
where the spawn is visible as text. Files that do not decode as UTF-8 sit outside
the text scan. Each finding prints
`LEAN_SPAWN_OUTSIDE_CONNECTOR <path>:<line>`; the gate exits 1 on any finding and
0 otherwise. A repository that declares the entry point is exempt and exits 0.
"""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path

from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.tracked import skipped, tracked_or_walked

FINDING = "LEAN_SPAWN_OUTSIDE_CONNECTOR"
GROUP = "scion_sdk.connector"
SOURCES = ("*.py", "*.rs")
MAX_ARG_CHARS = 400

PY_SPAWN_RE = re.compile(
    r"\b(?:subprocess\.(?:run|Popen|call|check_call|check_output)|os\.(?:system|exec\w*|spawn\w*))\s*\(",
    re.IGNORECASE,
)
RS_SPAWN_RE = re.compile(r"\bCommand::new\([^)]*\b(?:lean|lake)\w*", re.IGNORECASE)
LEAN_WORD_RE = re.compile(r"\b(?:lean|lake)\w*", re.IGNORECASE)


def declares_connector(root: Path) -> bool:
    """Whether ``pyproject.toml`` declares the ``scion_sdk.connector`` entry point."""
    path = root / "pyproject.toml"
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    project = document.get("project")
    if not isinstance(project, dict):
        return False
    points = project.get("entry-points")
    if not isinstance(points, dict):
        return False
    return bool(points.get(GROUP))


def _first_arg(text: str, start: int) -> str:
    """The text of the first argument of a call, read from just after its ``(``."""
    depth = 0
    end = min(len(text), start + MAX_ARG_CHARS)
    out: list[str] = []
    for index in range(start, end):
        char = text[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif char == "," and depth == 0:
            break
        out.append(char)
    return "".join(out)


def _line_of(text: str, position: int) -> int:
    """The 1-based line number of ``position`` in ``text``."""
    return text.count("\n", 0, position) + 1


def _python_findings(rel: str, text: str) -> list[str]:
    """One finding per spawn call whose first argument names the toolchain."""
    return [
        f"{FINDING} {rel}:{_line_of(text, match.start())}"
        for match in PY_SPAWN_RE.finditer(text)
        if LEAN_WORD_RE.search(_first_arg(text, match.end()))
    ]


def _rust_findings(rel: str, text: str) -> list[str]:
    """One finding per ``Command::new`` call whose argument names the toolchain."""
    return [f"{FINDING} {rel}:{_line_of(text, match.start())}" for match in RS_SPAWN_RE.finditer(text)]


def scan(root: Path) -> list[str]:
    """Every finding under ``root``, sorted; the connector exemption is the caller's."""
    found: list[str] = []
    for path in tracked_or_walked(root, SOURCES, root=root):
        if skipped(path):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = path.relative_to(root).as_posix()
        found += _python_findings(rel, text) if path.suffix == ".py" else _rust_findings(rel, text)
    return sorted(found)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="lean-boundary", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    root = repo_root(parser.parse_args(argv).root)
    if declares_connector(root):
        print(f"lean-boundary: OK (connector repository: the {GROUP} entry point owns the toolchain call)")
        return 0
    found = scan(root)
    for finding in found:
        print(finding)
    if found:
        print(f"lean-boundary: FAIL: {len(found)} spawn(s) of the Lean toolchain outside a connector.")
        return 1
    print("lean-boundary: OK (no lean or lake process spawn outside a connector)")
    return 0
