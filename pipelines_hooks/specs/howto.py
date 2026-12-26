"""The exact fix, the check command and the standard's section for each failing spec finding (PIPE-READINESS-R006.3).

A failing spec-gate finding ends with what to change, the one command that checks the change and a link to
"How to add a requirement" in the spec standard. Advisory findings stay as they are, so printed debt keeps
its size.
"""

from __future__ import annotations

#: The section of the spec standard every fix links to.
HOWTO_URL = "https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md#how-to-add-a-requirement"
#: The one command that checks a spec family.
CHECK_COMMAND = "PIPELINES_READINESS_BLOCKING=1 pipelines-hook spec"

_TEST = (
    "put the test as path::name in the row's acceptance cell, mark the test '# spec: <row ID>', "
    "and list the row under '## Row test entries' in test-spec.md"
)

#: (phrase in the finding, the exact fix). The first matching phrase wins.
FIXES: tuple[tuple[str, str], ...] = (
    (
        "PART_MISSING",
        "add one 'Part: <id> — <label>' line beside Component:; list the parts with 'pipelines-hook spec parts'",
    ),
    ("PART_MALFORMED", "keep exactly one 'Part:' line whose id is dotted lower-case segments"),
    (
        "PART_OUTSIDE_REPO",
        "start the part id with this repository's top-level part ('pipelines-hook spec parts' prints it)",
    ),
    ("PART_LABEL_CONFLICT", "give the part id the label the other spec uses, or choose another part id"),
    ("has no bound test", _TEST),
    ("lacks a test as path::name", _TEST),
    (
        "READY-TEST-ENTRY",
        "add '- `<row ID>`: <path::name and what it observes>' under '## Row test entries' in test-spec.md",
    ),
    (
        "READY-FM-MISSING",
        "add the row's line to '## Failure modes' in test-spec.md ('pipelines-hook spec add-row' writes it)",
    ),
    ("has no task line", "add '- [ ] T0nn <row ID> <task>' to tasks.md ('pipelines-hook spec add-row' writes it)"),
    ("NEEDS CLARIFICATION", "replace the marker with the real text"),
    ("has an unchecked item", "check the item once the spec text satisfies it"),
    (
        "cells, its table header has",
        "write each '|' inside a cell as '\\|' and give the row one cell per header column",
    ),
    ("has an empty acceptance cell", _TEST),
    ("with no acceptance column", "head the table '| ID | Requirement | Acceptance |'"),
)


def with_fix(finding: str) -> str:
    """``finding`` with its exact fix, the check command and the section link, when a fix is known."""
    fix = next((text for phrase, text in FIXES if phrase in finding), None)
    if fix is None:
        return finding
    return f"{finding} — fix: {fix}; check: {CHECK_COMMAND}; see {HOWTO_URL}"
