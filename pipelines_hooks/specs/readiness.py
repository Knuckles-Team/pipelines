"""spec-readiness: a spec is READY when it is thick (PIPE-READINESS, reference/spec-standard.md "Spec readiness").

Deterministic, structural checks over one spec directory. Every finding starts with a stable
hook ID (``READY-*``) and names the row, research item or section it concerns (``subject``). The
caller (``standard.py``) blocks the findings of the rows a change adds or edits, of the research
items those rows cite and of the research items the change edits; every other finding is readiness
debt, printed as a count and never hidden.
"""

from __future__ import annotations

import re
from pathlib import Path

from pipelines_hooks.specs.analysis_rows import leaf_row_texts
from pipelines_hooks.specs.narrative import FIRST_CELL_RE

SECTIONS = ("Grounding", "Assumptions", "Gap sweep", "Contradictions", "Alternatives", "Review")
GAP_ITEMS = (
    "crud",
    "consumers",
    "config",
    "docs",
    "observability",
    "security-privacy",
    "performance",
    "deploy",
    "non-goals",
)
CONTRADICTION_SCOPES = ("same-repo", "cross-repo-index", "constitution", "ecosystem-boundaries")
FM_COLUMNS = (
    "Row",
    "Invalid input",
    "Missing dependency",
    "Concurrency or race",
    "Partial failure",
    "Retry and idempotency",
    "Timeout or limit",
    "Authz boundary",
    "Upgrade, migration, rollback",
)
FM_HEADING = "Failure modes"
LIFECYCLE_FIELDS = ("Initial:", "Terminal:", "Refusal:", "Illegal pairs:")

ROW_ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-R[0-9]{3}(?:\.[0-9]+)*"
ROW_ID_RE = re.compile(ROW_ID)
CITE_RE = re.compile(rf"[\w./-]+:\d+|{ROW_ID}")
NA_RE = re.compile(r"^n/a:\s*\S.{2,}")
TRIGGER_RE = re.compile(r"\bTrigger:\s*(?:When|While|If)\b")
OUTCOME_RE = re.compile(
    r"\bOutcome:\s*(.+?\.)(?=\s+(?:Trigger|Refuses|Depends|Lifecycle|Caller chain|Shape):|\s*\||\s*$)"
)
REFUSES_RE = re.compile(r"\bRefuses:\s*(none|[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*(?:,\s*[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*)*)\.")
DEPENDS_RE = re.compile(r"\bDepends(?: on:?|-on:|:)")
LIFECYCLE_RE = re.compile(r"\bLifecycle:\s*([a-z0-9][a-z0-9-]*)")
ASSUMPTION_RE = re.compile(r"^[-*]\s*(A-\d+)\b[:.]?\s*(.*)$")
STATUS_RE = re.compile(r"\bStatus:\s*(open\b|resolved-by-fact(?:\s+`[^`]+`|\s+[^\s.;]+)?|decided\s+D-\d+)", re.I)
DECISION_RE = re.compile(r"\bDecision:\s*(\S.*)")
PLACEHOLDER_RE = re.compile(r"^\W*(?:tbd|todo|\[.*\])\W*$", re.I)
#: A research item a row may cite: an assumption, contradiction, decision or review finding.
ITEM_RE = re.compile(r"(?<![\w-])([ACDR]-\d+)\b")
#: A code span: an item-shaped token inside one is a literal (an order ID, a value), not a citation.
CODE_SPAN_RE = re.compile(r"`[^`]*`")
#: The research item a finding concerns, as it prints after ``research.md:``.
ITEM_SUBJECT_RE = re.compile(r"research\.md: ([ACR]-\d+)\b")


def _section(text: str, heading: str) -> list[str] | None:
    """Lines under ``## <heading>`` up to the next ``## `` heading; None when the heading is absent."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.match(rf"^##\s+{re.escape(heading)}\s*$", line):
            body = []
            for nxt in lines[i + 1 :]:
                if nxt.startswith("## "):
                    break
                body.append(nxt)
            return body
    return None


def _items(body: list[str]) -> list[str]:
    return [b.strip() for b in body if re.match(r"^\s*[-*]\s+\S", b)]


def _check_sections(research: str, rows: set[str]) -> list[str]:
    out = []
    for name in SECTIONS:
        body = _section(research, name)
        real = [b for b in (body or []) if b.strip() and not PLACEHOLDER_RE.match(b.strip())]
        if body is None:
            out.append(f"READY-SECTION research.md: missing section '## {name}'")
        elif not real:
            out.append(f"READY-SECTION research.md: section '## {name}' is empty")
    out += _grounding(research)
    out += _assumptions(research)
    out += _gap_sweep(research, rows)
    out += _contradictions(research)
    out += _alternatives(research)
    out += _review(research, rows)
    return out


def _grounding(research: str) -> list[str]:
    items = _items(_section(research, "Grounding") or [])
    return [
        f"READY-GROUNDING-CITE research.md: Grounding entry has no file:line or row ID: '{i[:60]}'"
        for i in items
        if not CITE_RE.search(i)
    ]


def _assumptions(research: str) -> list[str]:
    out = []
    for line in _items(_section(research, "Assumptions") or []):
        m = ASSUMPTION_RE.match(line)
        if not m:
            continue
        aid, rest = m.groups()
        st = STATUS_RE.search(rest)
        if not st:
            out.append(
                f"READY-ASSUMPTION-SHAPE research.md: {aid} has no 'Status: open|resolved-by-fact <cite>|decided D-n'"
            )
        elif st.group(1).lower() == "open":
            out.append(f"READY-ASSUMPTION-OPEN research.md: {aid} is open; resolve it or decide it")
        elif st.group(1).lower().startswith("resolved-by-fact") and not CITE_RE.search(st.group(1)):
            out.append(f"READY-ASSUMPTION-SHAPE research.md: {aid} is resolved-by-fact with no citation")
        elif not DECISION_RE.search(rest):
            out.append(f"READY-ASSUMPTION-SHAPE research.md: {aid} has no 'Decision:' text")
    return out


def _gap_sweep(research: str, rows: set[str]) -> list[str]:
    body = _items(_section(research, "Gap sweep") or [])
    answers = {}
    for item in body:
        m = re.match(r"^[-*]\s*([a-z-]+):\s*(.*)$", item)
        if m:
            answers[m.group(1)] = m.group(2).strip()
    out = []
    for key in GAP_ITEMS:
        ans = answers.get(key, "")
        ids = ROW_ID_RE.findall(ans)
        if not ans:
            out.append(f"READY-GAP-ITEM research.md: Gap sweep item '{key}' is missing")
        elif not (NA_RE.match(ans) or ids):
            out.append(f"READY-GAP-ITEM research.md: Gap sweep item '{key}' needs a row ID or 'n/a: <reason>'")
        else:
            out += [
                f"READY-GAP-ROW research.md: Gap sweep item '{key}' cites {i}, which is no active row"
                for i in ids
                if i not in rows
            ]
    return out


def _contradictions(research: str) -> list[str]:
    out = []
    items = _items(_section(research, "Contradictions") or [])
    seen = {m.group(1) for i in items if (m := re.match(r"^[-*]\s*([a-z-]+):\s*\S", i))}
    out += [
        f"READY-CONTRA-SCOPE research.md: Contradictions has no '{s}:' line"
        for s in CONTRADICTION_SCOPES
        if s not in seen
    ]
    for line in items:
        m = re.match(r"^[-*]\s*(C-\d+)\b", line)
        if m and not re.search(r"\bResolution:\s*(?:resolved|decided\s+D-\d+)\b\s*\S", line):
            out.append(f"READY-CONTRA-OPEN research.md: {m.group(1)} has no 'Resolution: resolved ...|decided D-n'")
    return out


def _alternatives(research: str) -> list[str]:
    items = _items(_section(research, "Alternatives") or [])
    return [
        f"READY-ALT research.md: Alternatives entry has no 'Rejected: <reason>': '{i[:60]}'"
        for i in items
        if not re.search(r"\bRejected:\s*\S", i)
    ]


def _review(research: str, rows: set[str]) -> list[str]:
    body = _section(research, "Review")
    if body is None:
        return []
    text = "\n".join(body)
    out = []
    reviewer = re.search(r"^[-*]?\s*Reviewer:\s*(\S.*)$", text, re.M)
    author = re.search(r"^[-*]?\s*Author:\s*(\S.*)$", text, re.M)
    if not reviewer or not author:
        out.append("READY-REVIEW-REVIEWER research.md: Review needs 'Author:' and 'Reviewer:' lines")
    elif re.match(r"(?:pending|tbd|todo|none|n/a)\b", reviewer.group(1).strip(), re.I):
        out.append("READY-REVIEW-REVIEWER research.md: no independent reviewer has run yet (Reviewer: pending)")
    elif reviewer.group(1).strip().lower() == author.group(1).strip().lower():
        out.append("READY-REVIEW-REVIEWER research.md: the reviewer is the author; an independent agent must review")
    for line in _items(body):
        m = re.match(r"^[-*]\s*(R-\d+)\b", line)
        if not m:
            continue
        closed = re.search(r"\bClosed by:\s*(\S.*)", line)
        refs = ROW_ID_RE.findall(closed.group(1)) if closed else []
        if not closed:
            out.append(f"READY-REVIEW-OPEN research.md: {m.group(1)} is not closed ('Closed by: <row ID>|decided D-n')")
        elif not (refs or re.match(r"decided\s+D-\d+", closed.group(1))):
            out.append(f"READY-REVIEW-OPEN research.md: {m.group(1)} closure names no row ID and no D-n")
        else:
            out += [
                f"READY-REVIEW-OPEN research.md: {m.group(1)} closes with {r}, which is no active row"
                for r in refs
                if r not in rows
            ]
    return out


def _matrix(test_spec: str) -> dict[str, list[str]] | None:
    body = _section(test_spec, FM_HEADING)
    if body is None:
        return None
    table = {}
    for line in body:
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and ROW_ID_RE.fullmatch(cells[0].strip("`")):
                table[cells[0].strip("`")] = cells
    return table


def _check_matrix(test_spec: str, leaves: list[str], rows: set[str]) -> list[str]:
    table = _matrix(test_spec)
    if table is None and leaves:
        return [f"READY-FM-MISSING {rid} test-spec.md: no section '## {FM_HEADING}' to hold its line" for rid in leaves]
    if table is None:
        return [f"READY-FM-MISSING test-spec.md: missing section '## {FM_HEADING}' (one table row per requirement row)"]
    out = []
    for rid in leaves:
        cells = table.get(rid)
        if cells is None:
            out.append(f"READY-FM-MISSING {rid} test-spec.md: no failure-mode matrix row")
            continue
        if len(cells) != len(FM_COLUMNS):
            out.append(f"READY-FM-CELL {rid} test-spec.md: matrix row has {len(cells)} cells, needs {len(FM_COLUMNS)}")
            continue
        for col, cell in zip(FM_COLUMNS[1:], cells[1:], strict=True):
            ids = ROW_ID_RE.findall(cell)
            if not cell or not (NA_RE.match(cell) or ids):
                out.append(f"READY-FM-CELL {rid} test-spec.md: column '{col}' needs a row ID or 'n/a: <reason>'")
            else:
                out += [
                    f"READY-FM-REF {rid} test-spec.md: column '{col}' cites {i}, which is no active row"
                    for i in ids
                    if i not in rows
                ]
    return out


def _check_tests(test_spec: str, leaves: list[str]) -> list[str]:
    body = _section(test_spec, FM_HEADING)
    outside = test_spec if body is None else test_spec.replace("\n".join(body), "")
    return [
        f"READY-TEST-ENTRY {rid} test-spec.md: no test-spec entry outside the failure-mode matrix"
        for rid in leaves
        if not re.search(rf"{re.escape(rid)}(?![\w.]*\d)", outside)
    ]


def _check_row_shape(leaf: list[tuple[str, str]], data_model: str) -> list[str]:
    out = []
    for rid, text in leaf:
        if not TRIGGER_RE.search(text):
            out.append(f"READY-ROW-TRIGGER {rid} requirements.md: no 'Trigger: When|While|If ...' clause")
        if not OUTCOME_RE.search(text):
            out.append(f"READY-ROW-OUTCOME {rid} requirements.md: no single-sentence 'Outcome: ...' clause")
        else:
            outcome = OUTCOME_RE.search(text).group(1)  # type: ignore[union-attr]
            if ";" in outcome or re.search(r"\.\s+\S", outcome):
                out.append(f"READY-ROW-OUTCOME {rid} requirements.md: Outcome holds more than one observable outcome")
        if not REFUSES_RE.search(text):
            out.append(
                f"READY-ROW-REFUSES {rid} requirements.md: no 'Refuses: CODE_ONE, CODE_TWO.' or 'Refuses: none.' clause"
            )
        if not DEPENDS_RE.search(text):
            out.append(f"READY-DEPENDS {rid} requirements.md: no 'Depends:' clause")
        life = LIFECYCLE_RE.search(text)
        if life:
            out += _lifecycle(rid, life.group(1), data_model)
    return out


def _lifecycle(rid: str, name: str, data_model: str) -> list[str]:
    body = _section(data_model, f"State machine: {name}")
    if body is None:
        return [f"READY-LIFECYCLE {rid} data-model.md: no section '## State machine: {name}'"]
    text = "\n".join(body)
    out = [
        f"READY-LIFECYCLE {rid} data-model.md: state machine '{name}' lacks '{f}'"
        for f in LIFECYCLE_FIELDS
        if not re.search(rf"^\s*[-*]?\s*{re.escape(f)}\s*\S", text, re.M)
    ]
    if not re.search(r"^\|\s*From\s*\|\s*Event\s*\|\s*To\s*\|", text, re.M | re.I):
        out.append(f"READY-LIFECYCLE {rid} data-model.md: state machine '{name}' has no 'From | Event | To' edge table")
    return out


def cited_items(row_text: str) -> set[str]:
    """The research items (``A-n``, ``C-n``, ``D-n``, ``R-n``) one row line names outside its code spans."""
    return set(ITEM_RE.findall(CODE_SPAN_RE.sub(" ", row_text)))


def _check_research_refs(leaf: list[tuple[str, str]], research: str) -> list[str]:
    held = set(ITEM_RE.findall(research))
    return [
        f"READY-RESEARCH-REF {rid} requirements.md: cites {item}, which research.md does not hold"
        for rid, text in leaf
        for item in sorted(cited_items(text) - held)
    ]


def subject(finding: str) -> tuple[str, str]:
    """What a finding concerns: ``("row", ID)``, ``("item", "A-1")`` or ``("spec", "")``."""
    parts = finding.split(maxsplit=2)
    if len(parts) > 1 and ROW_ID_RE.fullmatch(parts[1]):
        return ("row", parts[1])
    item = ITEM_SUBJECT_RE.search(finding)
    return ("item", item.group(1)) if item else ("spec", "")


def check_readiness(spec_dir: Path, rows: set[str] | None = None) -> list[str]:
    """Every readiness finding for one spec directory (hook ID first, then subject and message)."""

    def read(name: str) -> str:
        try:
            return (spec_dir / name).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return ""

    requirements = read("requirements.md")
    leaf = leaf_row_texts(requirements)
    leaves = [r for r, _ in leaf]
    active = rows if rows is not None else set(FIRST_CELL_RE.findall(requirements))
    out = _check_sections(read("research.md"), active)
    out += _check_matrix(read("test-spec.md"), leaves, active)
    out += _check_tests(read("test-spec.md"), leaves)
    out += _check_row_shape(leaf, read("data-model.md"))
    out += _check_research_refs(leaf, read("research.md"))
    return out
