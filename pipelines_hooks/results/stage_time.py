"""``pipelines-hook stage-time --stage <name> -- <command>``: record a stage's wall time (PIPE-GATES-R110.6)."""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Sequence
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.results.report import results_directory
from pipelines_hooks.results.run_check import CHECK_TIMEOUT_SECONDS, split_command
from pipelines_hooks.validation.runner import execute

TIMES_FILE = "stage-times.json"


def times_path(root: Path) -> Path:
    return results_directory(root) / TIMES_FILE


def load_times(root: Path) -> dict:
    path = root / ".pipelines-results" / TIMES_FILE
    if not path.is_file():
        return {"stages": [], "cache_hits": {}}
    document = json.loads(path.read_text(encoding="utf-8"))
    return {"stages": list(document.get("stages", [])), "cache_hits": dict(document.get("cache_hits", {}))}


def save_times(root: Path, document: dict) -> None:
    times_path(root).write_text(json.dumps(document, indent=1, sort_keys=True), encoding="utf-8")


def parse_hit(pair: str) -> tuple[str, float]:
    name, separator, fraction = pair.partition("=")
    try:
        value = float(fraction)
    except ValueError:
        value = -1.0
    if not separator or not name or not 0.0 <= value <= 1.0:
        raise CannotRun(f"--cache-hit takes NAME=FRACTION with a fraction from 0 to 1, not {pair!r}")
    return name, value


def main(argv: Sequence[str]) -> int:
    head, command = split_command(argv)
    parser = argparse.ArgumentParser(prog="stage-time", description=__doc__)
    parser.add_argument("--stage", default="", help="the stage name the command runs as")
    parser.add_argument("--cache-hit", action="append", default=[], metavar="NAME=FRACTION")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(head)
    document = load_times(args.root)
    for pair in args.cache_hit:
        name, fraction = parse_hit(pair)
        document["cache_hits"][name] = fraction
    status = 0
    if command:
        if not args.stage:
            raise CannotRun("stage-time: --stage names the stage a command runs as")
        started = time.monotonic()
        status = int(execute(command, args.root, None, timeout=CHECK_TIMEOUT_SECONDS)["exit_code"])
        seconds = round(time.monotonic() - started, 3)
        document["stages"].append({"stage": args.stage, "seconds": seconds, "exit": status})
        print(f"stage-time: {args.stage} {seconds}s exit {status}")
    save_times(args.root, document)
    return status
