"""Transitive reach of every node of a directed graph, as one bit set per node."""

from __future__ import annotations


def closure(edges: dict[str, set[str]], number: dict[str, int]) -> dict[str, int]:
    """node -> the bits of itself and of every node it reaches; one pass over strongly connected parts."""
    order: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    reached: dict[str, int] = {}
    for root in number:
        if root in order:
            continue
        work = [(root, iter(edges.get(root, ())))]
        order[root] = low[root] = len(order)
        stack.append(root)
        while work:
            node, targets = work[-1]
            descended = False
            for target in targets:
                if target not in order:
                    order[target] = low[target] = len(order)
                    stack.append(target)
                    work.append((target, iter(edges.get(target, ()))))
                    descended = True
                    break
                if target not in reached:
                    low[node] = min(low[node], order[target])
            if descended:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == order[node]:
                _finish(node, stack, edges, number, reached)
    return reached


def _finish(
    head: str, stack: list[str], edges: dict[str, set[str]], number: dict[str, int], reached: dict[str, int]
) -> None:
    """Close one strongly connected part: its members share what any of them reaches."""
    members = [stack.pop()]
    while members[-1] != head:
        members.append(stack.pop())
    bits = 0
    for member in members:
        bits |= 1 << number[member]
        for target in edges.get(member, ()):
            bits |= reached.get(target, 0)
    reached.update(dict.fromkeys(members, bits))
