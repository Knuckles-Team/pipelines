"""``pipelines-hook stage-budget``: fail a stage over its budget; budgets only fall (PIPE-GATES-R110.6)."""

from __future__ import annotations

import argparse
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text, run_git
from pipelines_hooks.results.report import read_entries, summary_text, totals, write_summary
from pipelines_hooks.results.stage_time import load_times

MARGIN_BOUNDS = (5.0, 100.0)
DEFAULT_MARGIN = 20.0


def parse_budgets(text: str) -> dict[str, float]:
    """A table per stage with ``seconds``: ``{stage: seconds}``."""
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise CannotRun(f"stage budgets are not valid TOML: {exc}") from exc
    budgets: dict[str, float] = {}
    for stage, table in document.items():
        seconds = table.get("seconds") if isinstance(table, dict) else None
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
            raise CannotRun(f"stage budget {stage!r} needs a table with a positive seconds")
        budgets[stage] = float(seconds)
    return budgets


def over_budget(budgets: Mapping[str, float], times: Sequence[Mapping], margin: float) -> list[str]:
    """One ``STAGE_OVER_BUDGET`` line per stage whose slowest recorded time exceeds its limit."""
    slowest: dict[str, float] = {}
    for row in times:
        slowest[row["stage"]] = max(slowest.get(row["stage"], 0.0), float(row["seconds"]))
    lines = []
    for stage, seconds in sorted(slowest.items()):
        limit = budgets.get(stage, 0.0) * (1 + margin / 100)
        if stage in budgets and seconds > limit:
            lines.append(f"STAGE_OVER_BUDGET: {stage} {seconds:g} > {limit:g}")
    return lines


def raised(root: Path, file: Path, base: str, budgets: Mapping[str, float]) -> list[str]:
    """One ``STAGE_BUDGET_RAISED`` line per stage whose seconds went up since ``base``."""
    relative = file.resolve().relative_to(root.resolve()).as_posix()
    if run_git(root, ("cat-file", "-e", f"{base}:{relative}")).returncode != 0:
        return []
    before = parse_budgets(git_text(root, ("show", f"{base}:{relative}")))
    return [
        f"STAGE_BUDGET_RAISED: {stage} {before[stage]:g} -> {seconds:g}"
        for stage, seconds in sorted(budgets.items())
        if stage in before and seconds > before[stage]
    ]


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="stage-budget", description=__doc__)
    parser.add_argument("--file", type=Path, default=Path(".config/stage-budgets.toml"))
    parser.add_argument("--margin", type=float, default=DEFAULT_MARGIN, help="percent over a budget that still passes")
    parser.add_argument("--base", default="", help="revision whose budgets may not be lower than these")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(list(argv))
    low, high = MARGIN_BOUNDS
    if not low <= args.margin <= high:
        raise CannotRun(f"--margin is a percent from {low:g} to {high:g}")
    root = args.root.resolve()
    file = args.file if args.file.is_absolute() else root / args.file
    if not file.is_file():
        print(f"stage-budget: no {args.file}; no stage has a budget")
        return 0
    budgets = parse_budgets(file.read_text(encoding="utf-8"))
    document = load_times(root)
    entries = read_entries(root)
    findings = over_budget(budgets, document["stages"], args.margin)
    if args.base:
        findings += raised(root, file, args.base, budgets)
    hits = {"results": totals(entries)["hit_rate"], **document["cache_hits"]}
    text = "stage-budget: " + ", ".join(f"{row['stage']} {row['seconds']:g}s" for row in document["stages"])
    print(text)
    print(
        f"stage-budget: hit rates {', '.join(f'{name} {rate * 100:.0f}%' for name, rate in hits.items())}; {summary_text(entries)}"
    )
    write_summary(f"### Stage times\n\n{text}\n\nHit rates: {hits}")
    for finding in findings:
        print(finding)
    return 1 if findings else 0
