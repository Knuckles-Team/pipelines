"""``pipelines-hook result-record --check <id>``: store the key of a command that already succeeded (PIPE-GATES-R110.4)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from pipelines_hooks.results.run_check import (
    add_selectors,
    build_invocation,
    declaration_for,
    key_of,
    record_pass,
    split_command,
)


def main(argv: Sequence[str]) -> int:
    head, command = split_command(argv)
    parser = argparse.ArgumentParser(prog="result-record", description=__doc__)
    parser.add_argument("--check", required=True)
    parser.add_argument("--duration", type=float, default=0.0, help="seconds the successful run took")
    add_selectors(parser)
    args = parser.parse_args(head)
    inv = build_invocation(args, args.check, command)
    decl = declaration_for(inv)
    if decl is None or decl.volatile:
        print(f"result-record: {inv.check} is undeclared or volatile; nothing recorded")
        return 1
    key = key_of(inv, decl)
    if key is None:
        return 1
    record_pass(inv, key, args.duration)
    print(f"RECORDED {inv.check} key={key.short}")
    return 0
