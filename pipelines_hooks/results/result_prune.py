"""``pipelines-hook result-prune``: bound the CI result directory before it is saved (PIPE-GATES-R110.3)."""

from __future__ import annotations

import argparse
import time
from collections.abc import Sequence
from pathlib import Path

from pipelines_hooks.results.report import read_entries, summary_text, write_summary
from pipelines_hooks.results.store import CI_DIRECTORY


def prune(directory: Path, *, days: float, max_mb: float, now: float | None = None) -> int:
    """Delete records older than ``days``, then the oldest until the directory fits ``max_mb``; the count removed."""
    moment = time.time() if now is None else now
    records = sorted(
        (path for path in directory.glob("*/*.json") if path.is_file()), key=lambda path: path.stat().st_mtime
    )
    removed = 0
    keep = []
    for path in records:
        if moment - path.stat().st_mtime > days * 86400:
            path.unlink()
            removed += 1
        else:
            keep.append(path)
    size = sum(path.stat().st_size for path in keep)
    while keep and size > max_mb * 1024 * 1024:
        oldest = keep.pop(0)
        size -= oldest.stat().st_size
        oldest.unlink()
        removed += 1
    return removed


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="result-prune", description=__doc__)
    parser.add_argument("--days", type=float, default=14.0)
    parser.add_argument("--max-mb", type=float, default=200.0)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(list(argv))
    directory = args.root / CI_DIRECTORY
    entries = read_entries(args.root)
    for entry in entries:
        print(
            f"result-reuse: {entry['outcome'].upper()} {entry['check']} {entry.get('key', '')} tier={entry.get('tier', '-')} "
            f"seconds={entry.get('seconds', 0)} saved={entry.get('saved', 0)}"
        )
    if entries:
        print(f"result-reuse: {summary_text(entries)}")
        write_summary(f"### Check result reuse\n\n{summary_text(entries)}")
    removed = prune(directory, days=args.days, max_mb=args.max_mb) if directory.is_dir() else 0
    print(f"result-prune: removed {removed} record(s) from {directory}")
    return 0
