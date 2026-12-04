"""``pipelines-hook run-check <id> -- <command>``: run a check once per key and record the evidence (PIPE-GATES-R110.4)."""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from pipelines_hooks.cli_env import in_ci
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.settings import setting
from pipelines_hooks.results.bundled import BUNDLED
from pipelines_hooks.results.declarations import fill, load_declarations, match
from pipelines_hooks.results.key import KeySource, ToolUnavailable, TrackedSource, TreeSource, compute_key
from pipelines_hooks.results.model import CheckDeclaration, CheckKey, CheckResult
from pipelines_hooks.results.report import append_entry, read_entries, summary_text, write_summary
from pipelines_hooks.results.store import (
    DIGEST_MEMO,
    local_directory,
    lookup,
    now_utc,
    readable_stores,
    stamp,
    writable_store,
)
from pipelines_hooks.validation.runner import execute

#: The deadline of one check command (PIPE-VALIDATION-R001.4), in seconds.
CHECK_TIMEOUT_SECONDS = 1800.0

#: What a check run reports: its exit status and whether the status is a verdict (a skipped gate is not one).
Outcome = tuple[int, bool]


@dataclass(frozen=True)
class Invocation:
    """One check to satisfy: its id, parameters, command line, mode and source."""

    check: str
    command: tuple[str, ...]
    root: Path
    mode: str
    params: Mapping[str, str] = field(default_factory=dict)
    tree: str = ""
    timeout: float = CHECK_TIMEOUT_SECONDS


def default_mode() -> str:
    return "ci" if in_ci() else "local"


def add_selectors(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--param", action="append", default=[], metavar="NAME=VALUE", help="fills {name} in a template")
    parser.add_argument("--mode", choices=("local", "ci"), default=None, help="the trust mode (default: ci under CI)")
    parser.add_argument("--tree", default="", help="key a commit's blobs instead of the working tree")
    parser.add_argument("--root", type=Path, default=Path.cwd())


def parse_params(pairs: Sequence[str]) -> dict[str, str]:
    params: dict[str, str] = {}
    for pair in pairs:
        name, separator, value = pair.partition("=")
        if not separator or not name:
            raise CannotRun(f"--param takes NAME=VALUE, not {pair!r}")
        params[name] = value
    return params


def split_command(argv: Sequence[str]) -> tuple[list[str], list[str]]:
    """The arguments before ``--`` and the command after it."""
    if "--" not in argv:
        return list(argv), []
    cut = argv.index("--")
    return list(argv[:cut]), list(argv[cut + 1 :])


def build_invocation(args: argparse.Namespace, check: str, command: Sequence[str]) -> Invocation:
    return Invocation(
        check=check,
        command=tuple(command),
        root=repo_root(args.root),
        mode=args.mode or default_mode(),
        params=parse_params(args.param),
        tree=args.tree,
    )


def key_source(inv: Invocation) -> KeySource:
    if inv.tree:
        return TreeSource(inv.root, inv.tree)
    return TrackedSource(inv.root, memo=local_directory(inv.root) / DIGEST_MEMO)


def declaration_for(inv: Invocation, defaults: Mapping[str, CheckDeclaration] | None = None) -> CheckDeclaration | None:
    """The declaration that governs the check: the repository's own, else the bundled default."""
    found = match(load_declarations(inv.root), inv.check) or match(BUNDLED if defaults is None else defaults, inv.check)
    return None if found is None else fill(found, inv.check, inv.params)


def key_of(inv: Invocation, decl: CheckDeclaration) -> CheckKey | None:
    """The key, or ``None`` (reported) when a declared tool cannot be run."""
    try:
        source = key_source(inv)
        key = compute_key(decl, source, inv.command, inv.params, root=inv.root)
        if isinstance(source, TrackedSource):
            source.flush()
        return key
    except (ToolUnavailable, CannotRun) as exc:
        print(f"{exc}; {inv.check} runs without reuse", file=sys.stderr)
        return None


def reusable(decl: CheckDeclaration | None) -> bool:
    return decl is not None and not decl.volatile and setting("PIPELINES_RESULT_REUSE") != "0"


def execute_command(inv: Invocation) -> Outcome:
    """Run the check's command under its deadline, output inherited."""
    if not inv.command:
        raise CannotRun(f"run-check {inv.check}: no command after --")
    result = execute(list(inv.command), inv.root, None, timeout=inv.timeout)
    return int(result["exit_code"]), True


def _note(inv: Invocation, line: str, entry: dict) -> None:
    print(line)
    append_entry(inv.root, {"check": inv.check, "mode": inv.mode, **entry})
    write_summary(f"- {line}")


def record_pass(inv: Invocation, key: CheckKey, seconds: float) -> None:
    result = CheckResult(
        check=inv.check,
        key=key.digest,
        outcome="pass",
        producer="ci" if inv.mode == "ci" else "local",
        duration_s=round(seconds, 3),
        created_at=stamp(now_utc()),
    )
    writable_store(inv.mode, inv.root).put(result)


def find_hit(inv: Invocation, decl: CheckDeclaration | None, key: CheckKey | None) -> tuple[CheckResult, str] | None:
    """The trusted green result of ``key``, when the check is declared, not volatile and reuse is on."""
    if key is None or decl is None or not reusable(decl):
        return None
    return lookup(readable_stores(inv.mode, inv.root), inv.mode, key, decl.max_age_days)


def satisfy(inv: Invocation, decl: CheckDeclaration | None, runner: Callable[[], Outcome]) -> int:
    """Reuse a trusted green result of the check's key, else run ``runner`` and record a pass."""
    if decl is None:
        print(f"RESULT_KEY_UNDECLARED: {inv.check} has no declaration and runs every time")
    key = key_of(inv, decl) if decl is not None and not decl.volatile else None
    hit = find_hit(inv, decl, key)
    if hit is not None and key is not None:
        result, tier = hit
        _note(
            inv,
            f"REUSED {inv.check} key={key.short} tier={tier} saved={result.duration_s:g}s",
            {"outcome": "reused", "tier": tier, "key": key.short, "saved": result.duration_s, "seconds": 0},
        )
        return 0
    started = time.monotonic()
    status, conclusive = runner()
    seconds = time.monotonic() - started
    if status == 0 and conclusive and key is not None:
        record_pass(inv, key, seconds)
    tag = f"key={key.short}" if key is not None else "unkeyed"
    _note(inv, f"RAN {inv.check} {tag}", {"outcome": "ran", "key": tag, "seconds": round(seconds, 3), "saved": 0})
    return status


def main(argv: Sequence[str]) -> int:
    head, command = split_command(argv)
    parser = argparse.ArgumentParser(prog="run-check", description=__doc__)
    parser.add_argument("check", help="the check id declared in .config/check-inputs.toml")
    parser.add_argument("--timeout", type=float, default=CHECK_TIMEOUT_SECONDS, help="deadline of the command, seconds")
    add_selectors(parser)
    args = parser.parse_args(head)
    inv = replace(build_invocation(args, args.check, command), timeout=args.timeout)
    decl = declaration_for(inv)
    status = satisfy(inv, decl, lambda: execute_command(inv))
    print(f"results: {summary_text(read_entries(inv.root))}", file=sys.stderr)
    return status
