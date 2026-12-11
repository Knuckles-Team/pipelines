"""Cross-connector use cases: every connector spec states how its classes join the fleet.

A connector's classes are only useful when they join with the classes other
connectors serve. Each connector spec therefore carries a
``## Cross-connector use cases`` section in its ``spec.md``: at least three
competency questions, each naming the join keys (the shared identities), the OWL
axioms and object properties that make the join reachable, the SHACL shapes that
constrain the joined data, and the query sketch the engine would run. The
section is the contract the fleet's cross-connector queries are designed
against; the ``connector-builder`` scaffold in universal-skills generates it
from the connector brief. The check here reads the section from the spec and
reports each missing part (PIPE-CONNSPEC-R191).
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

#: The section heading every connector spec must hold.
SECTION = "## Cross-connector use cases"

#: The four parts each competency question must state, as ``- <label> <value>`` lines.
ELEMENTS = ("Join keys:", "OWL:", "SHACL:", "UQL:")

#: The minimum number of competency questions in the section.
MIN_CQS = 3

_CQ_RE = re.compile(r"^### CQ-(\d+)\b.*$", re.M)
_HEADING_RE = re.compile(r"^## ", re.M)
_ENTRY_POINT_GROUP = "scion_sdk.connector"


def is_connector_repo(root: Path) -> bool:
    """True when ``pyproject.toml`` declares a ``scion_sdk.connector`` entry point."""
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return False
    try:
        document = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return False
    points = document.get("project", {}).get("entry-points", {})
    return bool(points.get(_ENTRY_POINT_GROUP))


def _section(text: str) -> str:
    """The text of the ``## Cross-connector use cases`` section, empty when absent."""
    start = text.find(SECTION)
    if start < 0:
        return ""
    rest = text[start + len(SECTION) :]
    head = _HEADING_RE.search(rest)
    return rest[: head.start()] if head else rest


def _cqs(section: str) -> list[tuple[str, str]]:
    """The ``(number, block)`` pairs of the ``### CQ-`` blocks of the section."""
    marks = list(_CQ_RE.finditer(section))
    return [
        (m.group(1), section[m.end() : marks[k + 1].start() if k + 1 < len(marks) else len(section)])
        for k, m in enumerate(marks)
    ]


def check_use_cases(spec_dir: Path) -> list[str]:
    """The findings of one connector spec directory's cross-connector use cases section."""
    path = spec_dir / "spec.md"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        text = ""
    section = _section(text)
    if not section:
        return [f"spec.md holds no '{SECTION}' section"]
    cqs = _cqs(section)
    out: list[str] = []
    if len(cqs) < MIN_CQS:
        out.append(f"the '{SECTION}' section holds {len(cqs)} competency question(s); at least {MIN_CQS} are required")
    for number, block in cqs:
        for label in ELEMENTS:
            if not re.search(rf"^- {re.escape(label)} \S", block, re.M):
                out.append(f"CQ-{number} holds no non-empty '- {label}' line")
    return out
