"""spec-standard: every ``specs/<dir>/`` follows the spec standard (reference/spec-standard.md).

Checks per spec directory: file set, title line, spec ID shape, forbidden name words,
the ``Part:`` placement declaration (``part_line.py``), the cells of each requirement row
(``table_cells.py``) and the ``specs/README.md`` index
entry. Across every authored ``specs/**/*.md`` file: no third-party product or project
names (``third_party_names.toml``). The narrative, task-line and status-header rules
(``narrative.py``) fail for a touched file and are advisory for an untouched one. No
baseline and no suppression.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
from pathlib import Path

from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.specs import (
    analysis,
    completeness,
    connector_use_cases,
    dependencies,
    explorer_registry,
    howto,
    narrative,
    overlap_check,
    part_line,
    placement,
    readiness,
    row_paths,
    table_cells,
)
from pipelines_hooks.specs.bindings import test_bindings
from pipelines_hooks.specs.explorer_registry import RegistryUnavailable, explorer_name, fetch_json
from pipelines_hooks.specs.repository_identity import repository_owner
from pipelines_hooks.specs.analysis_rows import leaf_row_texts
from pipelines_hooks.specs.requirements_doc import parse_rows
from pipelines_hooks.specs.third_party_names import check_repository

REQUIRED = (
    "spec.md",
    "plan.md",
    "requirements.md",
    "tasks.md",
    "test-spec.md",
)
FORBIDDEN = ("design.md", "architecture.md", "coverage.md", "cross-repo.md")
BAD_WORDS = {"audit", "review", "gap", "carryover", "followup", "fix"}
TITLE_RE = re.compile(r"^# ([A-Z0-9]+(?:-[A-Z0-9]+)*) — \S.*$")
SUFFIX_RE = re.compile(r"-\d+$")

#: The one row ID shape: `<PREFIX>-R<nnn>` with optional `.n` children (reference/spec-standard.md).
ROW_ID_RE = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)*-R[0-9]{3}(\.[0-9]+)*$")

#: The ID in the first cell of a requirements.md table row, whatever its shape.
FIRST_CELL_RE = re.compile(r"^\|\s*`([^`\s|]+)`\s*\|", re.M)

#: Advisory until every repository has deleted its tombstone rows; `--tombstones` enforces it.
TOMBSTONE = "is a tombstone for a moved row"

#: Marks a finding that fails only for a touched file and is advisory otherwise.
ADVISORY_TAG = " (advisory: spec not touched)"
#: Advisory for every repository until each one carries its constitution.
CONSTITUTION_MARK = "constitution.md is missing"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def check_files(spec_dir: Path) -> list[str]:
    """Missing required files and present forbidden files."""
    out = [f"missing required file {n}" for n in REQUIRED if not (spec_dir / n).is_file()]
    out += [f"forbidden file {n}" for n in FORBIDDEN if (spec_dir / n).exists()]
    return out


def check_title(spec_dir: Path) -> tuple[str | None, list[str]]:
    """The spec ID parsed from line 1 of spec.md, plus any title finding."""
    lines = _read(spec_dir / "spec.md").splitlines()
    match = TITLE_RE.match(lines[0]) if lines else None
    if not match:
        return None, ["spec.md line 1 must match '# <ID> — <Title>'"]
    return match.group(1), []


def check_id(spec_dir: Path, spec_id: str) -> list[str]:
    """No numeric suffix; every active row ID matches ``ROW_ID_RE`` and starts with ``<ID>-R``.

    Retired rows retain their original IDs when moved between owning specs, so they are exempt.
    """
    out = []
    if SUFFIX_RE.search(spec_id):
        out.append(f"spec ID {spec_id} has a numeric suffix")
    text = _read(spec_dir / "requirements.md")
    retired = {row.id for row in parse_rows(text) if row.retired_reason is not None}
    for rid in dict.fromkeys(FIRST_CELL_RE.findall(text)):
        if rid in retired:
            continue
        if not ROW_ID_RE.match(rid):
            out.append(f"requirements.md row {rid} does not match <PREFIX>-R<nnn>[.n] ({ROW_ID_RE.pattern})")
        elif not rid.startswith(spec_id + "-R"):
            out.append(f"requirements.md row {rid} does not start with {spec_id}-R")
    return out


def check_tombstones(spec_dir: Path) -> list[str]:
    """A ``RETIRED: replaced by`` row is a tombstone for a moved row."""
    rows = parse_rows(_read(spec_dir / "requirements.md"))
    return [
        f"requirements.md row {r.id} {TOMBSTONE}; delete it"
        for r in rows
        if (r.retired_reason or "").startswith("replaced by")
    ]


def check_cells(spec_dir: Path) -> list[str]:
    """Rows whose cells do not match their table header (PIPE-READINESS-R007)."""
    text = _read(spec_dir / "requirements.md")
    retired = {row.id for row in parse_rows(text) if row.retired_reason is not None}
    return table_cells.check_table_cells(text, retired)


def check_names(name: str, spec_id: str | None) -> list[str]:
    """Forbidden words as hyphen-separated tokens in the directory name or ID."""
    out = []
    for label, value in (("directory name", name), ("spec ID", spec_id)):
        tokens = set((value or "").lower().split("-"))
        out += [f"{label} contains forbidden word '{w}'" for w in sorted(tokens & BAD_WORDS)]
    return out


ROW_RE = narrative.ROW_TOKEN_RE


#: Row findings that fail only when the change adds the row.
ROW_PHRASES = (
    "has no task line",
    "has no bound test",
    "adds types, classes or tables",
    "is a served behaviour row",
    "behaviour row lacks",
    "behaviour row says TBD",
    "names missing file",
)
#: Findings about a whole-spec artifact fail when the change touches any file of the spec.
SPEC_WIDE = ("contracts/", "checklists/")


def _fails(message: str, added: set[str], touched: set[str], spec_dir: Path, base: Path) -> bool:
    """A row finding fails when the change adds that row; any other finding fails when its file is touched."""
    rows = ROW_RE.findall(message)
    if rows and any(phrase in message for phrase in ROW_PHRASES):
        return bool(set(rows) & added)
    name = message.removeprefix("analyze: ").split(":")[0].split(" ")[0]
    if name.startswith(SPEC_WIDE):
        name = ""
    return narrative.is_touched(touched, spec_dir, base, name)


def check_touched_rules(
    spec_dir: Path,
    root: Path | None,
    touched: set[str],
    bindings: dict[str, list[str]] | None = None,
    base_ref: str | None = None,
) -> list[str]:
    """Narrative, task-line and status-header findings; untouched files get ``ADVISORY_TAG``."""
    texts = {n: _read(spec_dir / n) for n in ("spec.md", "plan.md", "requirements.md", "tasks.md", "test-spec.md")}
    base = root or spec_dir.parent.parent

    def tag(name: str, items: list[str]) -> list[str]:
        if narrative.is_touched(touched, spec_dir, base, name):
            return items
        return [i + ADVISORY_TAG for i in items]

    out = tag("spec.md", narrative.check_narrative(texts["spec.md"], texts["requirements.md"]))
    out += tag("tasks.md", narrative.check_tasks(texts["tasks.md"], texts["requirements.md"]))
    status = narrative.check_status_header(texts)
    out += [
        m + ("" if narrative.is_touched(touched, spec_dir, base, m.split(":")[0]) else ADVISORY_TAG) for m in status
    ]
    texts.update({n: _read(spec_dir / n) for n in ("research.md", "data-model.md", "quickstart.md")})
    added = narrative.added_row_ids(base, spec_dir, touched, base_ref)
    design = [f"plan.md: {m}" for m in analysis.check_plan(texts["plan.md"])]
    complete = [f"analyze: {m}" for m in completeness.check_complete_rows(texts["requirements.md"])]
    for message in [
        *analysis.analyze(spec_dir, texts, bindings),
        *analysis.check_checklists(spec_dir),
        *design,
        *complete,
        *[f"analyze: {m}" for m in row_paths.check_row_paths(base, texts)],
    ]:
        out.append(message if _fails(message, added, touched, spec_dir, base) else message + ADVISORY_TAG)
    return out


#: Readiness is staged: it only reports until this date, then the rows a change adds or edits must conform.
READINESS_BLOCKING_FROM = datetime.date(2026, 12, 15)
#: Set to 1 to enforce readiness for edited rows before the date.
READINESS_ENV = "PIPELINES_READINESS_BLOCKING"
STAGED_TAG = " (advisory: readiness staged)"
#: Marks a readiness finding no edited row or item reaches: debt, counted on every run.
DEBT_TAG = " (advisory: readiness debt)"


def readiness_blocking() -> bool:
    return os.environ.get(READINESS_ENV) == "1" or datetime.date.today() >= READINESS_BLOCKING_FROM


def readiness_scope(findings: list[str], requirements: str, rows: set[str], items: set[str], new: bool) -> list[bool]:
    """Per finding, whether the change reaches it (PIPE-READINESS-R002).

    A new ``requirements.md`` reaches every finding. Otherwise a row finding is reached when the change adds or
    edits that row; an item finding when the change edits the item or an edited row cites it.
    """
    if new:
        return [True] * len(findings)
    cited = {i for rid, text in leaf_row_texts(requirements) if rid in rows for i in readiness.cited_items(text)}
    out = []
    for finding in findings:
        kind, subject = readiness.subject(finding)
        out.append((kind == "row" and subject in rows) or (kind == "item" and subject in (items | cited)))
    return out


def check_readiness(
    spec_dir: Path,
    root: Path | None,
    touched: set[str],
    base_ref: str | None = None,
    edited: tuple[set[str], set[str], bool] | None = None,
) -> list[str]:
    """Readiness findings: blocking for the rows and items a change reaches, debt otherwise."""
    base = root or spec_dir.parent.parent
    rows, items, new = edited if edited is not None else narrative.edited_readiness(base, spec_dir, touched, base_ref)
    found = readiness.check_readiness(spec_dir)
    reached = readiness_scope(found, _read(spec_dir / "requirements.md"), rows, items, new)
    hit = "" if readiness_blocking() else STAGED_TAG
    return [m + (hit if r else DEBT_TAG) for m, r in zip(found, reached, strict=True)]


def readiness_summary(root: Path, dirs: list[Path], found: list[str]) -> str:
    """The per-repository readiness debt and the count of findings the change reaches (PIPE-READINESS-R004)."""
    debt_rows: set[tuple[str, str]] = set()
    debt_other = 0
    bad: set[str] = set()
    reached = 0
    for d in dirs:
        lead = f"spec-standard: specs/{d.name}: READY-"
        for f in found:
            if not f.startswith(lead):
                continue
            bad.add(d.name)
            message = f.removeprefix(f"spec-standard: specs/{d.name}: ")
            if DEBT_TAG not in f:
                reached += 1
                continue
            kind, subject = readiness.subject(message)
            if kind == "row":
                debt_rows.add((d.name, subject))
            else:
                debt_other += 1
    state = "blocking" if readiness_blocking() else f"staged, blocking from {READINESS_BLOCKING_FROM}"
    return (
        f"spec-readiness: {root.name}: {len(bad)} of {len(dirs)} spec(s) non-conforming; "
        f"debt {len(debt_rows)} row(s) and {debt_other} spec-level finding(s); "
        f"{reached} finding(s) on edited rows or items ({state})"
    )


def readiness_debt(root: Path) -> dict:
    """The readiness debt of every spec directory, for the readiness JSON file (PIPE-READINESS-R005)."""
    specs = {}
    for d in _spec_dirs(root):
        found = readiness.check_readiness(d)
        rows = {s for k, s in map(readiness.subject, found) if k == "row"}
        other = sum(readiness.subject(f)[0] != "row" for f in found)
        if found:
            specs[d.name] = {"rows": len(rows), "spec_level": other}
    return {
        "version": 1,
        "specs": len(_spec_dirs(root)),
        "non_conforming": len(specs),
        "rows": sum(s["rows"] for s in specs.values()),
        "spec_level": sum(s["spec_level"] for s in specs.values()),
        "by_spec": specs,
    }


def check_spec(
    spec_dir: Path,
    index: str,
    touched: set[str] | None = None,
    root: Path | None = None,
    bindings: dict[str, list[str]] | None = None,
    base_ref: str | None = None,
    connector: bool = False,
) -> list[str]:
    """Findings for one spec directory, as ``(path, message)``-joined lines."""
    spec_id, title = check_title(spec_dir)
    found = [*check_files(spec_dir), *title, *narrative.check_optional(spec_dir)]
    texts = {n: _read(spec_dir / n) for n in ("spec.md", "requirements.md")}
    found += narrative.check_markers(spec_dir, texts)
    found += check_touched_rules(spec_dir, root, touched or set(), bindings, base_ref)
    found += check_readiness(spec_dir, root, touched or set(), base_ref)
    if spec_id:
        found += check_id(spec_dir, spec_id)
    found += check_cells(spec_dir)
    found += check_tombstones(spec_dir)
    found += check_names(spec_dir.name, spec_id)
    if connector and spec_id and spec_id.startswith("CONN-"):
        base = root or spec_dir.parent.parent
        mark = "" if narrative.is_touched(touched or set(), spec_dir, base, "") else ADVISORY_TAG
        found += [f"connector use cases: {m}" + mark for m in connector_use_cases.check_use_cases(spec_dir)]
        found += [f"overlap check: {m}" + mark for m in overlap_check.check_overlap(spec_dir)]
    if f"]({spec_dir.name}/spec.md)" not in index:
        found.append("not listed in specs/README.md")
    return [f"spec-standard: specs/{spec_dir.name}: {m}" for m in found]


def check_placement(root: Path, touched: set[str]) -> list[str]:
    """Name and placement findings; a path the change does not touch is advisory."""
    out = []
    for path, finding in placement.check_placement(root):
        hit = path in touched or any(t.startswith(path + "/") for t in touched)
        out.append(f"spec-standard: {finding}" + ("" if hit else ADVISORY_TAG))
    return out


def _explorer_registry(root: Path) -> dict:
    """The explorer registry: the working tree when root is the pipelines checkout, else pipelines main."""
    local = root / explorer_registry.EXPLORER / "registry.json"
    if local.is_file():
        return json.loads(local.read_text(encoding="utf-8"))
    return fetch_json(explorer_registry.REGISTRY_URL)


def check_part_lines(root: Path, dirs: list[Path], touched: set[str]) -> list[str]:
    """``Part:`` declaration findings (PIPE-PAGES-R063.2); a spec directory the change does not
    touch is advisory. A repository whose name cannot be resolved declares no placement here."""
    if not dirs:
        return []
    slug = repository_owner(root)
    if not slug:
        return []
    try:
        registry = _explorer_registry(root)
    except (RegistryUnavailable, OSError, ValueError) as exc:
        if os.environ.get("GITHUB_ACTIONS"):
            return [
                "spec-standard: the explorer registry cannot be read "
                f"({exc}); the Part: lines are unchecked, failing closed in CI"
            ]
        return [
            f"spec-standard: the explorer registry cannot be read ({exc}); the Part: lines stay unchecked offline"
            + ADVISORY_TAG
        ]
    repo = explorer_name(slug, registry)
    specs = {d.name: _read(d / "spec.md") for d in dirs}
    out = []
    for finding in part_line.check_parts(repo, specs, registry):
        spec_dir = root / finding.path.parent
        mark = "" if narrative.is_touched(touched, spec_dir, root, "") else ADVISORY_TAG
        out.append(f"spec-standard: {finding.render()}" + mark)
    return out


def _foreign_ids() -> set[str] | None:
    """Row IDs of the other repositories, from the cross-repo index named by ``PIPELINES_SPEC_ID_INDEX``, if any."""
    path = os.environ.get("PIPELINES_SPEC_ID_INDEX")
    if not path:
        return None
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return {i for ids in doc["repos"].values() for i in ids}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise CannotRun(f"no cross-repo ID index: cannot read {path}: {exc}") from exc


def _spec_dirs(root: Path) -> list[Path]:
    return [
        d
        for d in sorted((root / "specs").glob("*/"))
        if d.is_dir() and ((d / "spec.md").is_file() or (d / "requirements.md").is_file())
    ]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="spec-standard", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--tombstones",
        action="store_true",
        help="fail on a tombstone row for a moved requirement (advisory by default)",
    )
    parser.add_argument(
        "--base",
        default=None,
        help="revision the change is measured against (default: the pushed-over ref, then origin/main)",
    )
    parser.add_argument(
        "--readiness-debt",
        type=Path,
        default=None,
        help="write the readiness debt of every spec directory as JSON to this path and exit",
    )
    args = parser.parse_args(argv)
    root = repo_root(args.root)
    if args.readiness_debt:
        args.readiness_debt.parent.mkdir(parents=True, exist_ok=True)
        args.readiness_debt.write_text(json.dumps(readiness_debt(root), indent=2) + "\n", encoding="utf-8")
        return 0
    index = _read(root / "specs" / "README.md")
    dirs = _spec_dirs(root)
    touched = narrative.touched_paths(root, args.base)
    try:
        bindings = test_bindings(root) if dirs else None
    except CannotRun:
        bindings = None
    connector = connector_use_cases.is_connector_repo(root)
    found = [f for d in dirs for f in check_spec(d, index, touched, root, bindings, args.base, connector=connector)]
    found += check_placement(root, touched)
    found += check_part_lines(root, dirs, touched)
    found += [
        f"spec-standard: specs/{name}: {m}"
        for name, m in dependencies.check_dependencies(
            {d.name: _read(d / "requirements.md") for d in dirs}, foreign=_foreign_ids()
        )
    ]
    if dirs:
        found += [f"spec-standard: {m}" for m in narrative.check_constitution(root)]
    advisory = (ADVISORY_TAG, STAGED_TAG, DEBT_TAG, CONSTITUTION_MARK, dependencies.WARNING_MARK) + (
        () if args.tombstones else (TOMBSTONE,)
    )
    findings = [f for f in found if not any(mark in f for mark in advisory)]
    if (root / "specs").is_dir():
        named = check_repository(root)
        found += named
        findings += named
    for finding in found:
        print(howto.with_fix(finding) if finding in findings else f"ADV {finding}")
    if dirs:
        print(readiness_summary(root, dirs, found))
    if findings:
        print(f"spec-standard: FAIL: {len(findings)} finding(s)")
        return 1
    print(f"spec-standard: clean ({len(dirs)} spec(s) checked)")
    return 0
