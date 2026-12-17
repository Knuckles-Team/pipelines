"""The ``Part:`` declaration that places a spec on Canopy (PIPE-PAGES-R063).

Each ``specs/<family>/spec.md`` holds exactly one ``Part: <dotted id>`` line in its declaration
block beside ``Component:``. The first segment is the repository's top-level part id from
``scripts/architecture_explorer/registry.json`` (the ``pages_node`` map); later segments name child
parts, for example ``Part: city.game.space — Space and planets``. The spec-standard gate reads the
declaration with :func:`check_parts`; the Canopy build reads it with :func:`part_declaration`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pipelines_hooks.specs.artifacts import unfenced

#: A part id: dotted lowercase segments; a segment may hold inner hyphens, as connector part ids do (PIPE-PAGES-R063.1).
PART_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)*$")
#: One ``Part:`` line outside fenced code: the id, optionally followed by `` — <label>``.
LINE_RE = re.compile(r"^Part:\s*(\S+)(?:\s+—\s+(.*))?$")
#: The gate codes (PIPE-PAGES-R063.2).
PART_MISSING = "PART_MISSING"
PART_MALFORMED = "PART_MALFORMED"
PART_OUTSIDE_REPO = "PART_OUTSIDE_REPO"
PART_LABEL_CONFLICT = "PART_LABEL_CONFLICT"


@dataclass(frozen=True)
class PartDecl:
    """One spec's declared Canopy place: the dotted part id and the optional label."""

    part: str
    label: str = ""


@dataclass(frozen=True)
class Finding:
    """One gate finding, shaped like the third-party-name finding of the same gate."""

    path: Path
    line: int
    code: str
    message: str

    def render(self) -> str:
        return f"{self.path.as_posix()}:{self.line}: {self.code} {self.message}"


def part_declarations(spec_text: str) -> list[tuple[int, str, str]]:
    """Every ``Part:`` line of one spec.md outside fenced code: ``(line number, id, label)``."""
    out = []
    for number, line in unfenced(spec_text):
        match = LINE_RE.match(line)
        if match:
            out.append((number, match.group(1), (match.group(2) or "").strip()))
    return out


def part_declaration(spec_text: str) -> PartDecl | None:
    """The ``Part:`` declaration of one spec.md, or None when it holds no ``Part:`` line."""
    lines = part_declarations(spec_text)
    if not lines or len(lines) > 1:
        return None
    _, part, label = lines[0]
    return PartDecl(part=part, label=label)


def check_parts(repo: str, specs: Mapping[str, str], registry: dict) -> list[Finding]:
    """The findings of one repository's specs against the explorer registry (PIPE-PAGES-R063.2).

    ``specs`` maps each spec directory name to its ``spec.md`` text. A repository the registry does
    not map to a top-level part (``pages_node``) declares no placement here and gets no findings.
    """
    own = (registry.get("pages_node") or {}).get(repo)
    if not own:
        return []
    out: list[Finding] = []
    labels: dict[str, tuple[str, str]] = {}
    for name in sorted(specs):
        path = Path("specs") / name / "spec.md"
        lines = part_declarations(specs[name])
        if not lines:
            out.append(
                Finding(
                    path,
                    1,
                    PART_MISSING,
                    f"the spec declares no Part: line; add 'Part: {own}.<child> — <label>' beside Component:",
                )
            )
            continue
        if len(lines) > 1:
            out.append(
                Finding(
                    path,
                    lines[0][0],
                    PART_MALFORMED,
                    "the declaration block holds more than one Part: line; keep exactly one",
                )
            )
            continue
        number, part, label = lines[0]
        if not PART_RE.match(part):
            out.append(
                Finding(
                    path,
                    number,
                    PART_MALFORMED,
                    f"the part id {part!r} is not dotted lowercase segments ({PART_RE.pattern})",
                )
            )
            continue
        if part != own and not part.startswith(own + "."):
            out.append(
                Finding(
                    path,
                    number,
                    PART_OUTSIDE_REPO,
                    f"the part {part!r} lies outside this repository; it must be the repository's "
                    f"own part {own!r} or lie below it",
                )
            )
            continue
        if part in labels:
            first_spec, first_label = labels[part]
            if label and first_label and label != first_label:
                out.append(
                    Finding(
                        path,
                        number,
                        PART_LABEL_CONFLICT,
                        f"the part {part!r} carries the label {label!r} here and {first_label!r} in "
                        f"specs/{first_spec}/spec.md; one part id has one label",
                    )
                )
            continue
        labels[part] = (name, label)
    return out
