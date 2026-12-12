"""spec-graph-laws: the spec-graph laws over every spec tree (PIPE-CONNSPEC-R191.3).

The model ``formal/models/spec-graph-laws.lean`` proves ``st/spec_graph_laws``:
every spec tree satisfies the declared laws. The gate decides the decidable
skeleton of those laws over the real spec trees, and refuses a planted cyclic
or contradictory tree with ``FORMAL_CHECK_FAILED``:

* **Law A — the dependency graph is acyclic.** The ``Depends:`` edges form no
  cycle. The hierarchy edges are proved acyclic in the model: every hierarchy
  edge strictly lengthens the row ID, so no path of parent-to-child edges can
  return to its start (``st/spec_graph_laws`` proves it for every tree).
* **Law B — rollup coverage.** Over the computed status document every parent
  with live children computes the minimum of its live children's states, a
  rolled parent is never RETIRED, and the spec-level state is RETIRED exactly
  when every row is. (The deep fold-order equation — leaf retention and the
  whole-tree rollup — is enforced by the differential oracle over the model's
  ``computeSpec``; the gate enforces its per-parent instance here.)
* **Law C — lattice monotonicity.** The live state order is a strictly
  increasing chain (SPECIFIED < LANDED < VERIFIED, RETIRED excluded from every
  comparison), and no rollup raises a state above its live children.
* **Law D — outcome consistency.** No two rows with the same Outcome subject
  carry contradictory Outcome or Refuses: rows whose ``Outcome:`` clauses name
  the same subject carry the same ``Refuses:`` codes.

The gate reads the computed status document through :func:`computed`, the same
memoized computation the spec-status and spec-decomposition gates run.
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.specs.generator import computed
from pipelines_hooks.specs.ids import ORDER, ROW_RE
from pipelines_hooks.specs.requirements_doc import Row, parse_rows
from pipelines_hooks.specs.rollup import _direct_children

#: An ``Outcome:`` clause: its subject runs to the period before the next
#: keyword or the cell pipe that ends the clause.
_OUTCOME_RE = re.compile(r"Outcome:\s*(.*?)\.(?:\s+(?=[A-Z])|\s*\|)")
#: A ``Refuses:`` clause: its codes run to the period before the next keyword
#: or the cell pipe that ends the clause.
_REFUSES_RE = re.compile(r"Refuses:\s*(.*?)\.(?:\s+(?=[A-Z])|\s*\|)")

_CHECK_FAILED = "FORMAL_CHECK_FAILED"


def _dependency_cycle(rows: list[Row]) -> list[str] | None:
    """One cycle of the ``Depends:`` graph, or None when the graph is acyclic (law A).

    An iterative depth-first search: a cycle is a node reached again along the
    current path. Hierarchy edges need no check — the model proves them
    acyclic for every tree by the length-increase measure.
    """
    known = {row.id for row in rows}
    edges = {row.id: [dep for dep in row.depends_on if dep in known] for row in rows}
    color: dict[str, int] = {}
    for start in sorted(edges):
        if color.get(start, 0):
            continue
        color[start] = 1
        stack: list[tuple[str, list[str]]] = [(start, sorted(edges[start]))]
        path: list[str] = [start]
        while stack:
            node, remaining = stack[-1]
            if not remaining:
                color[node] = 2
                stack.pop()
                path.pop()
                continue
            target = remaining.pop(0)
            if color.get(target, 0) == 1:
                return path[path.index(target) :] + [target]
            if color.get(target, 0) == 0:
                color[target] = 1
                stack.append((target, sorted(edges[target])))
                path.append(target)
    return None


def dependency_findings(rows: list[Row]) -> list[str]:
    """Law A findings: the cycle the ``Depends:`` graph holds, if any."""
    cycle = _dependency_cycle(rows)
    return [] if cycle is None else [f"the dependency graph has a cycle: {' -> '.join(cycle)}"]


def _order_chain_findings() -> list[str]:
    """Law C findings: the live state order is a strictly increasing chain, RETIRED excluded."""
    findings: list[str] = []
    if "RETIRED" in ORDER:
        findings.append("RETIRED enters the order comparisons; it is excluded from every comparison")
    if not (ORDER["SPECIFIED"] < ORDER["LANDED"] < ORDER["VERIFIED"]):
        findings.append("the live state order is not a strictly increasing chain")
    return findings


def rollup_findings(document: dict) -> list[str]:
    """Law B and C findings over one computed status document."""
    ids = list(document["requirement_ids"])
    state = {str(record["id"]): str(record["delivery_state"]) for record in document["requirements"]}
    findings: list[str] = []
    for parent in ids:
        children = _direct_children(parent, ids)
        if not children:
            continue
        live = [state[child] for child in children if state[child] != "RETIRED"]
        if not live:
            continue
        rolled = min(live, key=lambda value: ORDER[value])
        if state[parent] == "RETIRED":
            findings.append(f"{parent}: a rollup over live children is never RETIRED")
        if state[parent] != rolled:
            findings.append(f"{parent}: rollup state {state[parent]} != min of live children {rolled}")
        for child in children:
            if state[child] != "RETIRED" and state[parent] != "RETIRED" and ORDER[state[parent]] > ORDER[state[child]]:
                findings.append(f"{parent}: rollup {state[parent]} raises above live child {child} ({state[child]})")
    overall = str(document["delivery_state"])
    every_retired = all(value == "RETIRED" for value in state.values())
    if (overall == "RETIRED") != every_retired:
        findings.append(f"the spec-level state is {overall} but every row retired is {every_retired}")
    return findings + _order_chain_findings()


def outcome_findings(text: str) -> list[str]:
    """Law D findings: rows sharing an Outcome subject carry the same Refuses codes."""
    groups: dict[str, list[tuple[str, frozenset[str]]]] = defaultdict(list)
    for line in text.splitlines():
        match = ROW_RE.match(line)
        if not match:
            continue
        body = match.group(2)
        outcome = _OUTCOME_RE.search(body)
        if outcome is None:
            continue
        subject = outcome.group(1).strip().rstrip(".").strip()
        refuses = _REFUSES_RE.search(body)
        codes = (
            frozenset(code.strip() for code in re.split(r",| and ", refuses.group(1)) if code.strip())
            if refuses is not None
            else frozenset()
        )
        groups[subject].append((match.group(1), codes))
    findings: list[str] = []
    for subject, members in sorted(groups.items()):
        if len({codes for _, codes in members}) > 1:
            named = ", ".join(row_id for row_id, _ in members)
            findings.append(f"rows {named} share the Outcome subject {subject!r} but carry different Refuses")
    return findings


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="spec-graph-laws", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    arguments = _parse_args(argv)
    root = repo_root(arguments.root)
    documents = computed(root, "HEAD")
    findings: list[str] = []
    for requirements_path in sorted(root.glob("specs/*/requirements.md")):
        text = requirements_path.read_text(encoding="utf-8")
        rows = parse_rows(text)
        findings += dependency_findings(rows)
        findings += outcome_findings(text)
        document = documents.get(requirements_path.parent / "status.json")
        if document is None:
            raise CannotRun(f"spec-graph-laws: no computed status document for {requirements_path.parent}")
        findings += rollup_findings(document)
    if findings:
        print(f"FAIL: the spec-graph laws are violated ({_CHECK_FAILED}):")
        for line in findings:
            print(f"    {line}")
        return 1
    print(f"{root.name}: the spec-graph laws hold over {len(documents)} spec(s)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main([]))
