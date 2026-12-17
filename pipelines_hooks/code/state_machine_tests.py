"""The test-binding rule of the state-machine hooks: ``bind_tests(machine, test_files)``.

Each edge ``(from, event, to)`` of a declared table needs a test whose
snake-case name, or one of whose ``parametrize`` ids, holds the from-state and
the event. A refusal test has ``refus`` or ``illegal`` in its name and names the
refusal type in its body. Python tests are read with ``ast``; Rust ``#[test]``
functions are read from their source text.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache, cached_property

from pipelines_hooks.code.state_machine_model import Machine

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_RUST_TEST = re.compile(r"#\[(?:tokio::)?test[^\]]*\]\s*(?:async\s+)?fn\s+(\w+)")


@dataclass(frozen=True)
class Case:
    """One test function: its name, its parametrize ids, and the names its body uses."""

    name: str
    ids: tuple[str, ...]
    body: str

    @cached_property
    def labels(self) -> tuple[str, ...]:
        """The test name and every parametrize id in snake case."""
        return tuple(snake(label) for label in (self.name, *self.ids))


def snake(token: str) -> str:
    """``InProgress`` -> ``in_progress``; ``RUNNING`` -> ``running``."""
    return _CAMEL.sub("_", token).replace("-", "_").lower()


@cache
def read_cases(path: str, source: str) -> tuple[Case, ...]:
    """The test functions of one Python or Rust test file, read once however many machines bind to it."""
    if path.endswith(".rs"):
        return tuple(_rust_cases(source))
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return ()
    return tuple(
        Case(node.name, _ids(node), ast.unparse(node))
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")
    )


def _ids(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, ...]:
    """String ids of ``parametrize`` (``ids=[...]`` and ``pytest.param(..., id=...)``)."""
    found: list[str] = []
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Call) and ast.unparse(decorator.func).endswith("parametrize"):
            for sub in ast.walk(decorator):
                if isinstance(sub, ast.keyword) and sub.arg in {"ids", "id"}:
                    found += [
                        c.value for c in ast.walk(sub.value) if isinstance(c, ast.Constant) and isinstance(c.value, str)
                    ]
    return tuple(found)


def _rust_cases(source: str) -> list[Case]:
    matches = list(_RUST_TEST.finditer(source))
    # Each case runs from its own attribute to the next one's; the last runs to the end.
    # No matches means no cases (the ends list must pair one-to-one with the matches).
    starts = [m.start() for m in matches]
    ends = [*starts[1:], len(source)] if matches else []
    return [Case(m.group(1), (), source[start:end]) for m, start, end in zip(matches, starts, ends, strict=True)]


def names_edge(case: Case, source: str, event: str) -> bool:
    """Whether the test name or one parametrize id holds both tokens."""
    wanted = (snake(source), snake(event))
    return any(all(token in label for token in wanted) for label in case.labels)


def is_refusal_test(case: Case, refusal: str | None) -> bool:
    """A test named for a refusal whose body names the refusal type or the reason type beside it.

    A refusal ``TransitionRefused`` has the reason type ``TransitionRefusalReason``; both
    share the stem ``TransitionRefus``.
    """
    name = case.name.lower()
    return ("refus" in name or "illegal" in name) and refusal is not None and refusal.removesuffix("ed") in case.body


def bind_tests(machine: Machine, test_files: Sequence[tuple[str, str]]) -> None:
    """Fill ``untested_edges`` and ``refusal_tested`` of a declared machine."""
    if not machine.declared:
        return
    cases = [case for path, source in test_files for case in read_cases(path, source)]
    looped = any(loops_table(case, machine.table) for case in cases)
    machine.untested_edges = [
        (source, event)
        for source, event, target in machine.edges
        if not looped
        and not any(names_edge(case, source, event) or lists_edge(case, source, event, target) for case in cases)
    ]
    refusals = [case for case in cases if is_refusal_test(case, machine.refusal)]
    machine.refusal_tested = bool(refusals)
    machine.refused_cells = {
        (state, event)
        for case in refusals
        for state in machine.all_states()
        for event in {event for _, event, _ in machine.edges}
        if names_edge(case, state, event) or body_names(case, state, event)
    }
    helpers = product_helpers(test_files, machine.table)
    machine.product_refusal_test = any(
        iterates_product(case, machine.table) or any(f"{helper}(" in case.body for helper in helpers)
        for case in refusals
    )
    machine.bound = True


_RUST_FN = re.compile(r"\n\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+(\w+)")


def product_helpers(test_files: Sequence[tuple[str, str]], table: str | None) -> list[str]:
    """Rust helper functions that read the table constant and loop at least twice (states by events)."""
    if table is None:
        return []
    return [
        name
        for path, source in test_files
        if path.endswith(".rs") and table in source
        for name, body in _looping_functions(source)
        if table in body
    ]


@cache
def _looping_functions(source: str) -> tuple[tuple[str, str], ...]:
    """``(name, body)`` of every function of a Rust file that loops at least twice, read once for every machine."""
    matches = list(_RUST_FN.finditer(source))
    ends = [m.start() for m in matches[1:]] + [len(source)]
    bodies = ((match.group(1), source[match.end() : end]) for match, end in zip(matches, ends, strict=False))
    return tuple((name, body) for name, body in bodies if body.count("for ") >= 2)


def body_names(case: Case, state: str, event: str) -> bool:
    """A refusal test whose body names both the state and the event of a cell, as words."""
    return all(re.search(rf"\b{re.escape(token)}\b", case.body) for token in (state, event))


def lists_edge(case: Case, source: str, event: str, target: str) -> bool:
    """A test body that lists the edge as a literal triple ``(From, Event, To)``, with paths or quotes."""
    if not all(part in case.body for part in (source, event, target)):
        return False
    token = r"""(?:\w+::)*["']?{}["']?"""
    parts = [token.format(re.escape(part)) for part in (source, event, target)]
    return re.search(r"\b" + r"\s*,\s*".join(parts) + r"\b", case.body) is not None


def loops_table(case: Case, table: str | None) -> bool:
    """A test that loops over the declared table (``for edge in TABLE.edges``, ``for .. in TABLE``).

    It runs every edge, so it binds each one without naming it.
    """
    if table is None or table not in case.body:
        return False
    return re.search(rf"\bfor\b[^\n{{]*\b{re.escape(table)}\b", case.body) is not None


def iterates_product(case: Case, table: str | None) -> bool:
    """A refusal test whose body loops over the table constant's state-by-event product."""
    body = case.body
    return table is not None and table in body and ("product(" in body or body.count("for ") >= 2)
