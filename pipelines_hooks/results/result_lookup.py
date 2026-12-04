"""``pipelines-hook result-lookup --check <id>``: exit 0 on a trusted hit, 1 on a miss (PIPE-GATES-R110.4)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from pipelines_hooks.results.run_check import (
    add_selectors,
    build_invocation,
    declaration_for,
    find_hit,
    key_of,
    split_command,
)


def main(argv: Sequence[str]) -> int:
    head, command = split_command(argv)
    parser = argparse.ArgumentParser(prog="result-lookup", description=__doc__)
    parser.add_argument("--check", required=True)
    add_selectors(parser)
    args = parser.parse_args(head)
    inv = build_invocation(args, args.check, command)
    decl = declaration_for(inv)
    key = key_of(inv, decl) if decl is not None and not decl.volatile else None
    hit = find_hit(inv, decl, key)
    if hit is None or key is None:
        print(f"MISS {inv.check}" + (f" key={key.short}" if key else ""))
        return 1
    result, tier = hit
    print(f"HIT {inv.check} key={key.short} tier={tier} saved={result.duration_s:g}s")
    return 0
