"""spec new and spec add-row: the one generator for spec headers, rows and rollup wiring (PIPE-READINESS-R006).

``pipelines-hook spec new <family> --id <ID> --title <title> --component <name> --part <id>`` writes a
new spec family. ``pipelines-hook spec add-row <family> <parent>`` appends the next child row under a
parent row. Both write the structure the spec gates check: the title line, exactly one ``Component:``
and one ``Part:`` line, the rollup row and its child, the task line, the failure-mode matrix line, the
row test entry and the research sections. Every place that needs the author's own words holds a
``[NEEDS CLARIFICATION: ...]`` marker, which the clarification check fails until it is replaced.

The skeletons in ``reference/spec-standard.md`` section "How to add a requirement" are this module's
output for the example arguments there; ``tests/test_spec_scaffold.py`` keeps the two equal and proves
that the filled skeleton passes the spec gates.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.specs import part_line
from pipelines_hooks.specs.howto import CHECK_COMMAND, HOWTO_URL
from pipelines_hooks.specs.explorer_registry import RegistryUnavailable, explorer_name
from pipelines_hooks.specs.readiness import FM_COLUMNS, FM_HEADING
from pipelines_hooks.specs.repository_identity import repository_owner

SPEC_ID_RE = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$")
FAMILY_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ROW_RE = re.compile(r"^\|\s*`([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-R[0-9]{3}(?:\.[0-9]+)*)`\s*\|")
DEPENDS_RE = re.compile(r"Depends:\s*([^|]*?)\.(?=\s*\|)")
TASK_NUMBER_RE = re.compile(r"^- \[[ xX]\] T(\d{3,})\b", re.M)
ROW_TESTS_HEADING = "Row test entries"
#: The marker of a failure-mode cell or gap-sweep answer: a covering row ID, or ``n/a:`` and the reason.
COVER = "a covering row ID, or n/a: the reason"


def need(what: str) -> str:
    """One marker for words only the author can write."""
    return f"[NEEDS CLARIFICATION: {what}]"


def leaf_row(rid: str) -> str:
    """A non-rollup requirement row: the readiness clauses and the complete-row sentences."""
    return (
        f"| `{rid}` | **{need('short name')}** {need('the actor and the behaviour it must show')} "
        f"Trigger: When {need('the event that starts the behaviour')}. "
        f"Outcome: {need('one observable outcome')}. "
        "Refuses: none. "
        f"Caller chain: {need('entry point to the new code')}. "
        f"Shape: {need('files, types and the existing helper to reuse')}. "
        f"Depends: none. | `{need('path::name of the test that proves the row')}` |"
    )


def rollup_row(rid: str, children: list[str]) -> str:
    """A rollup parent: its name, its summary and its children in ``Depends:``."""
    return (
        f"| `{rid}` | **{need('short name')}** {need('what the children deliver together')} "
        f"Depends: {', '.join(children)}. | Rolls up its child rows. |"
    )


def matrix_line(rid: str) -> str:
    """One failure-mode matrix line; each cell is a covering row ID or ``n/a: <reason>``."""
    cells = [need(COVER) for _ in FM_COLUMNS[1:]]
    return f"| `{rid}` | " + " | ".join(cells) + " |"


def matrix_header() -> str:
    return "| " + " | ".join(FM_COLUMNS) + " |\n|" + "---|" * len(FM_COLUMNS)


def test_entry(rid: str) -> str:
    return f"- `{rid}`: {need('path::name of the bound test and what it observes')}"


def task_line(number: int, rid: str) -> str:
    return f"- [ ] T{number:03d} [US1] {rid} {need('the task that delivers the row')}"


def spec_md(spec_id: str, title: str, repo: str, component: str, part: str, label: str) -> str:
    return f"""# {spec_id} — {title}

Owner: {repo}. Cross-repo IDs: none.

## Delivery mapping

Component: {component}
Part: {part} — {label}

## User Scenarios & Testing

### User Story 1 - {title} (Priority: P1)

{need("the user, the outcome and the reason")}

**Acceptance Scenarios**:

1. **Given** {need("initial state")}, **When** {need("action")}, **Then** {need("observable outcome")}.

### Edge Cases

- {need("a boundary condition or error path and the behaviour it must show")}

## Requirements

- **FR-001**: {need("the observable behaviour")} Rows: `{spec_id}-R001`.

## Success Criteria

- **SC-001**: {need("a measurable outcome")} Rows: `{spec_id}-R001`.

## Assumptions

- {need("what this spec takes as given")}
"""


def requirements_md(spec_id: str) -> str:
    parent, child = f"{spec_id}-R001", f"{spec_id}-R001.1"
    return f"""# {spec_id} — Requirements

Governing spec: [spec.md](spec.md).

| ID | Requirement | Acceptance |
|---|---|---|
{rollup_row(parent, [child])}
{leaf_row(child)}
"""


def test_spec_md(spec_id: str) -> str:
    child = f"{spec_id}-R001.1"
    return f"""# {spec_id} — Test specification

Governing spec: [spec.md](spec.md).

## {ROW_TESTS_HEADING}

{test_entry(child)}

## {FM_HEADING}

{matrix_header()}
{matrix_line(child)}
"""


def plan_md(spec_id: str) -> str:
    fields = (
        "Language/Version",
        "Primary Dependencies",
        "Storage",
        "Testing",
        "Target Platform",
        "Project Type",
        "Performance Goals",
        "Constraints",
        "Scale/Scope",
    )
    context = "\n".join(f"- **{f}**: {need(f.lower())}" for f in fields)
    design = "\n".join(
        f"- **{item}.** {need(item.lower())}"
        for item in (
            "Owner",
            "Cohesion",
            "Dependency direction",
            "Interface depth",
            "Special cases",
            "State",
            "Environment",
        )
    )
    return f"""# {spec_id} — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

{need("the primary requirement and the chosen approach")}

## Technical Context

{context}

## Constitution Check

{need("one line per principle: pass or fail, and why")}

## Project Structure

{need("the real paths this change adds or edits")}

## Phase 0: Research

The unknowns and their resolutions are in [research.md](research.md).

## Phase 1: Design

{design}

## Phase 2: Task approach

Tasks follow the rows, producer first.

## Complexity Tracking

none

## Build contract

{need("the gates the change must pass, with their commands")}

## Production caller chain

{need("entry point to the owner and the effect boundary, with file and line")}

## Cross-repo seams

none
"""


def tasks_md(spec_id: str) -> str:
    return f"""# {spec_id} — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

{task_line(1, f"{spec_id}-R001.1")}
"""


def research_md(spec_id: str) -> str:
    return f"""# {spec_id} — Research

## Grounding

- Existing row: {spec_id}-R001.
- Caller: {need("path:line of the caller this change touches")}

## Assumptions

- A-1: {need("the assumption")} Status: decided D-1. Decision: {need("the decision")}

## Decisions

- D-1: {need("the decision, its reason and the rejected alternative")}

## Gap sweep

- crud: {need(COVER)}
- consumers: {need(COVER)}
- config: {need(COVER)}
- docs: {need(COVER)}
- observability: {need(COVER)}
- security-privacy: {need(COVER)}
- performance: {need(COVER)}
- deploy: {need(COVER)}
- non-goals: {need(COVER)}

## Contradictions

- same-repo: {need("none found, or C-n findings")}
- cross-repo-index: {need("none found with pipelines-hook spec-id-index, or C-n findings")}
- constitution: {need("none found, or C-n findings")}
- ecosystem-boundaries: {need("none found, or C-n findings")}

## Alternatives

- {need("an alternative")} Rejected: {need("the reason")}

## Review

- Author: {need("the author")}
- Reviewer: {need("a different reviewer who runs spec-red-team")}
- R-1: {need("a finding")} Closed by: {spec_id}-R001.1
"""


def checklist_md(spec_id: str, template: str) -> str:
    return template.replace("[ID]", spec_id)


def new_family(
    spec_id: str,
    title: str,
    repo: str,
    component: str,
    part: str,
    label: str,
    checklist_template: str,
) -> dict[str, str]:
    """The files of a new family, keyed by their path inside ``specs/<family>/``."""
    return {
        "spec.md": spec_md(spec_id, title, repo, component, part, label),
        "requirements.md": requirements_md(spec_id),
        "test-spec.md": test_spec_md(spec_id),
        "plan.md": plan_md(spec_id),
        "tasks.md": tasks_md(spec_id),
        "research.md": research_md(spec_id),
        "checklists/requirements.md": checklist_md(spec_id, checklist_template),
    }


def declared_parts(specs_root: Path) -> dict[str, str]:
    """Every part id the repository's specs declare, with its label (first one wins)."""
    out: dict[str, str] = {}
    for spec in sorted(specs_root.glob("*/spec.md")):
        for _, part, label in part_line.part_declarations(spec.read_text(encoding="utf-8")):
            out.setdefault(part, label)
    return out


def choose_part(own: str | None, part: str | None, label: str | None, existing: Mapping[str, str]) -> tuple[str, str]:
    """The part id and label to write, or a :class:`ValueError` that says exactly what to pass."""
    listing = "\n".join(f"  {p} — {lbl}" for p, lbl in sorted(existing.items())) or "  (none yet)"
    if not part:
        top = own or "<repo-part>"
        raise ValueError(
            f"pass --part: reuse a part this repository already declares, or name a new child {top}.<child>.\n"
            f"Declared parts:\n{listing}"
        )
    if not part_line.PART_RE.match(part):
        raise ValueError(f"--part {part!r} is not dotted lowercase segments ({part_line.PART_RE.pattern})")
    if own and part.split(".")[0] != own:
        raise ValueError(f"--part {part!r} must start with this repository's top-level part {own!r}")
    known = existing.get(part)
    if known and label and label != known:
        raise ValueError(f"part {part!r} is already labelled {known!r}; pass that label or omit --label")
    chosen = known or label
    if not chosen:
        raise ValueError(f"part {part!r} is new; pass --label with its human name")
    return part, chosen


def index_line(family: str, spec_id: str, title: str) -> str:
    return f"| [{family}]({family}/spec.md) | {spec_id}-R001 | {title} |"


def add_to_index(readme: str, family: str, spec_id: str, title: str) -> str:
    """``specs/README.md`` with the family listed after the last index table line."""
    line = index_line(family, spec_id, title)
    lines = readme.splitlines()
    last = max((i for i, text in enumerate(lines) if text.startswith("| [")), default=None)
    if last is None:
        return readme.rstrip("\n") + ("\n\n" if readme.strip() else "") + f"- [{spec_id} — {title}]({family}/spec.md)\n"
    lines.insert(last + 1, line)
    return "\n".join(lines) + "\n"


def _registry(root: Path) -> dict:
    from pipelines_hooks.specs.standard import _explorer_registry

    return _explorer_registry(root)


def own_part(root: Path) -> tuple[str, str | None]:
    """The repository name and its top-level part, or None for a repository without one."""
    slug = repository_owner(root) or root.name
    try:
        registry = _registry(root)
    except (RegistryUnavailable, OSError, ValueError) as exc:
        raise CannotRun(f"the explorer registry cannot be read ({exc}); the Part cannot be chosen") from exc
    name = explorer_name(slug, registry)
    return name, (registry.get("pages_node") or {}).get(name)


# --- spec-add-row -------------------------------------------------------------------------------


def _row_lines(lines: list[str]) -> list[tuple[int, str]]:
    return [(i, m.group(1)) for i, line in enumerate(lines) if (m := ROW_RE.match(line))]


def resolve_parent(parent: str, rows: list[str]) -> str:
    """A full parent ID from a full or relative one (``R003`` or ``R003.2``)."""
    if parent in rows:
        return parent
    hits = [r for r in rows if r.endswith("-" + parent)]
    if len(hits) == 1:
        return hits[0]
    raise ValueError(f"no row {parent!r} in requirements.md; name the parent row by its full ID")


def next_child(parent: str, rows: list[str]) -> str:
    """The next free direct child ID of ``parent``."""
    taken = [int(r[len(parent) + 1 :]) for r in rows if re.fullmatch(re.escape(parent) + r"\.\d+", r)]
    return f"{parent}.{max(taken, default=0) + 1}"


def _set_depends(line: str, ids: list[str]) -> str:
    replaced, count = DEPENDS_RE.subn(f"Depends: {', '.join(ids)}.", line, count=1)
    if count:
        return replaced
    cells = line.rstrip().rstrip("|").rsplit("|", 1)
    return f"{cells[0].rstrip()} Depends: {', '.join(ids)}. |{cells[1]}|"


def _depends(line: str) -> list[str]:
    match = DEPENDS_RE.search(line)
    if not match or match.group(1).strip().lower() == "none":
        return []
    return [token.strip(" `") for token in match.group(1).split(",") if token.strip()]


def _names_child(dep: str, parent: str) -> bool:
    """True when a ``Depends:`` token names a child of ``parent``, in full (``FOO-R001.1``) or relative (``R001.1``, ``.1``) form."""
    short = parent.rsplit("-", 1)[-1]
    return dep.startswith((parent + ".", short + ".", "."))


def add_row(requirements: str, parent: str) -> tuple[str, str, list[str]]:
    """``requirements.md`` with the next child of ``parent``: (new text, child ID, notes for the author).

    The child goes after the parent's last descendant. A parent that lists children in ``Depends:``
    gains the new child there. A leaf parent becomes a rollup: its ``Depends:`` prerequisites move to the
    new child and the parent then lists the child, so a rollup lists only its children.
    """
    lines = requirements.splitlines()
    rows = _row_lines(lines)
    ids = [rid for _, rid in rows]
    spec_ids = {rid.rsplit("-R", 1)[0] for rid in ids}
    if parent in spec_ids:
        return _add_top_row(lines, rows, parent)
    parent = resolve_parent(parent, ids)
    child = next_child(parent, ids)
    position = {rid: i for i, rid in rows}
    descendants = [rid for rid in ids if rid.startswith(parent + ".")]
    after = max((position[d] for d in descendants), default=position[parent])
    child_line = leaf_row(child)
    notes = []
    parent_line = lines[position[parent]]
    deps = _depends(parent_line)
    if not descendants and parent_line == leaf_row(parent):
        lines[position[parent]] = rollup_row(parent, [child])
        notes.append(f"{parent} was an unwritten row and is now a rollup of {child}")
    elif not descendants:
        moved = [d for d in deps if d != child]
        if moved:
            child_line = _set_depends(child_line, moved)
            notes.append(f"{parent} became a rollup; its prerequisites {', '.join(moved)} moved to {child}")
        else:
            notes.append(f"{parent} became a rollup; it now lists {child}")
        notes.append(f"delete the matrix line, test entry and task of {parent} unless it keeps behaviour of its own")
        lines[position[parent]] = _set_depends(parent_line, [child])
    elif any(_names_child(d, parent) for d in deps):
        lines[position[parent]] = _set_depends(parent_line, [*deps, child])
    lines.insert(after + 1, child_line)
    return "\n".join(lines) + "\n", child, notes


def _add_top_row(lines: list[str], rows: list[tuple[int, str]], spec_id: str) -> tuple[str, str, list[str]]:
    """A new top-level row ``<ID>-Rnnn`` after the last row: a new capability of the family."""
    tops = [int(m.group(1)) for _, rid in rows if (m := re.fullmatch(re.escape(spec_id) + r"-R(\d{3})", rid))]
    child = f"{spec_id}-R{max(tops, default=0) + 1:03d}"
    lines.insert(rows[-1][0] + 1, leaf_row(child))
    return "\n".join(lines) + "\n", child, [f"{child} is a new top-level row; add children under it with spec add-row"]


def _section_bounds(lines: list[str], heading: str) -> tuple[int, int] | None:
    start = next((i for i, line in enumerate(lines) if line.strip() == f"## {heading}"), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def _append_to_section(text: str, heading: str, body_if_new: str, line: str) -> str:
    lines = text.rstrip("\n").splitlines()
    bounds = _section_bounds(lines, heading)
    if bounds is None:
        return "\n".join(lines) + f"\n\n## {heading}\n\n{body_if_new}{line}\n"
    start, end = bounds
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    if end == start + 1:
        lines.insert(end, "")
        end += 1
    lines.insert(end, line)
    return "\n".join(lines) + "\n"


def drop_lines(text: str, unwanted: set[str]) -> str:
    """``text`` without the lines equal to one of ``unwanted``: the skeleton lines of a row that became a rollup."""
    return "\n".join(line for line in text.splitlines() if line not in unwanted) + "\n"


def add_test_rows(test_spec: str, child: str) -> str:
    """``test-spec.md`` with the child's row test entry and its failure-mode matrix line."""
    out = _append_to_section(test_spec, ROW_TESTS_HEADING, "", test_entry(child))
    return _append_to_section(out, FM_HEADING, matrix_header() + "\n", matrix_line(child))


def add_task(tasks: str, child: str) -> str:
    number = max((int(n) for n in TASK_NUMBER_RE.findall(tasks)), default=0) + 1
    return tasks.rstrip("\n") + "\n" + task_line(number, child) + "\n"


# --- command line -------------------------------------------------------------------------------


def _checklist_template(root: Path) -> str:
    from pipelines_hooks.specs.templates_sync import TEMPLATES, vended_source

    for directory in (root / TEMPLATES, vended_source()):
        path = directory / "checklist-template.md"
        if path.is_file():
            return path.read_text(encoding="utf-8")
    raise CannotRun("no checklist-template.md in .specify/templates/ or the vended templates")


def _done(written: list[Path], root: Path, notes: list[str]) -> int:
    for path in written:
        print(f"wrote {path.relative_to(root).as_posix()}")
    for note in notes:
        print(f"note: {note}")
    print("Replace every [NEEDS CLARIFICATION: ...] marker with the real text, then check:")
    print(f"  {CHECK_COMMAND}")
    print(f"How to add a requirement: {HOWTO_URL}")
    return 0


def main_new(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pipelines-hook spec new", description="Write a new spec family (PIPE-READINESS-R006.1)."
    )
    parser.add_argument("family", help="the spec directory name, lower-case kebab-case")
    parser.add_argument("--id", required=True, dest="spec_id", help="the spec ID, for example MEDULLA-WIDGETS")
    parser.add_argument("--title", required=True)
    parser.add_argument("--component", required=True, help="the owned component the spec groups under")
    parser.add_argument("--part", help="the Canopy part id; omit it to list the parts this repository declares")
    parser.add_argument("--label", help="the human name of a new part id")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    root = repo_root(args.root)
    family_dir = root / "specs" / args.family
    try:
        if not FAMILY_RE.match(args.family):
            raise ValueError(f"family {args.family!r} must be lower-case kebab-case")
        if not SPEC_ID_RE.match(args.spec_id):
            raise ValueError(f"--id {args.spec_id!r} must be upper-case words joined by '-', for example FOO-WIDGETS")
        if family_dir.exists():
            raise ValueError(f"specs/{args.family} exists; extend it with pipelines-hook spec add-row instead")
        repo, own = own_part(root)
        part, label = choose_part(own, args.part, args.label, declared_parts(root / "specs"))
    except ValueError as exc:
        print(f"pipelines-hook spec new: {exc}\nHow to add a requirement: {HOWTO_URL}", file=sys.stderr)
        return 2
    files = new_family(args.spec_id, args.title, repo, args.component, part, label, _checklist_template(root))
    written = []
    for name, text in files.items():
        path = family_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    readme = root / "specs" / "README.md"
    old = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    readme.write_text(add_to_index(old, args.family, args.spec_id, args.title), encoding="utf-8")
    written.append(readme)
    return _done(written, root, [])


def main_add_row(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pipelines-hook spec add-row",
        description="Append the next child row under a parent row (PIPE-READINESS-R006.2).",
    )
    parser.add_argument("family", help="the spec directory name")
    parser.add_argument(
        "parent", help="the parent row ID, full (FOO-R003) or relative (R003); the spec ID (FOO) adds a top-level row"
    )
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    root = repo_root(args.root)
    family_dir = root / "specs" / args.family
    requirements = family_dir / "requirements.md"
    if not requirements.is_file():
        print(
            f"pipelines-hook spec add-row: specs/{args.family}/requirements.md does not exist; create the family with pipelines-hook spec new"
        )
        print(f"How to add a requirement: {HOWTO_URL}")
        return 2
    try:
        text, child, notes = add_row(requirements.read_text(encoding="utf-8"), args.parent)
    except ValueError as exc:
        print(f"pipelines-hook spec add-row: {exc}\nHow to add a requirement: {HOWTO_URL}", file=sys.stderr)
        return 2
    requirements.write_text(text, encoding="utf-8")
    test_spec = family_dir / "test-spec.md"
    tasks = family_dir / "tasks.md"
    spec_text = test_spec.read_text(encoding="utf-8") if test_spec.is_file() else ""
    task_text = tasks.read_text(encoding="utf-8") if tasks.is_file() else ""
    parent = child.rsplit(".", 1)[0] if "." in child else None
    if parent and any("was an unwritten row" in note for note in notes):
        spec_text = drop_lines(spec_text, {test_entry(parent), matrix_line(parent)})
        task_text = (
            "\n".join(
                line
                for line in task_text.splitlines()
                if not line.endswith(f" {parent} {need('the task that delivers the row')}")
            )
            + "\n"
        )
    test_spec.write_text(add_test_rows(spec_text, child), encoding="utf-8")
    tasks.write_text(add_task(task_text, child), encoding="utf-8")
    print(f"added {child}")
    return _done([requirements, test_spec, tasks], root, notes)


def main_parts(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="pipelines-hook spec parts", description="List the repository's top-level part and declared parts."
    )
    parser.add_argument("--root", type=Path, default=Path.cwd())
    root = repo_root(parser.parse_args(argv).root)
    repo, own = own_part(root)
    print(f"{repo}: top-level part {own or '(none: this repository declares no Canopy part)'}")
    for part, label in sorted(declared_parts(root / "specs").items()):
        print(f"  {part} — {label}")
    print(f"A new family reuses one of these or names a new child {own or '<part>'}.<child>; see {HOWTO_URL}")
    return 0


def main(argv: list[str]) -> int:
    """Dispatch on the first argument: ``new``, ``add-row`` or ``parts``."""
    if argv and argv[0] == "parts":
        return main_parts(argv[1:])
    if argv and argv[0] == "new":
        return main_new(argv[1:])
    if argv and argv[0] == "add-row":
        return main_add_row(argv[1:])
    print("usage: pipelines-hook spec new <family> ... | spec add-row <family> <parent> | spec parts", file=sys.stderr)
    return 2
