"""The evidence of reuse: one line per run in ``report.jsonl`` and the totals in the step summary (PIPE-GATES-R110.4)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pipelines_hooks.core.settings import setting
from pipelines_hooks.results.store import CI_DIRECTORY

REPORT_FILE = "report.jsonl"


def results_directory(root: Path) -> Path:
    """The scratch directory CI restores and saves, ignored by git through its own ``.gitignore``."""
    directory = root / CI_DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    ignore = directory / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    return directory


def append_entry(root: Path, entry: dict[str, Any]) -> None:
    """Add one run to the report."""
    with (results_directory(root) / REPORT_FILE).open("a", encoding="utf-8") as report:
        report.write(json.dumps(entry, sort_keys=True) + "\n")


def read_entries(root: Path) -> list[dict[str, Any]]:
    path = root / CI_DIRECTORY / REPORT_FILE
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def totals(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Runs, reuses, seconds saved and the hit rate of the entries."""
    reused = [entry for entry in entries if entry.get("outcome") == "reused"]
    ran_seconds = sum(float(entry.get("seconds", 0)) for entry in entries if entry.get("outcome") == "ran")
    return {
        "checks": len(entries),
        "reused": len(reused),
        "ran": len(entries) - len(reused),
        "saved_seconds": round(sum(float(entry.get("saved", 0)) for entry in reused), 3),
        "ran_seconds": round(ran_seconds, 3),
        "hit_rate": round(len(reused) / len(entries), 4) if entries else 0.0,
    }


def summary_text(entries: list[dict[str, Any]]) -> str:
    total = totals(entries)
    return (
        f"checks {total['checks']}, reused {total['reused']}, ran {total['ran']}, "
        f"hit rate {total['hit_rate'] * 100:.0f}%, saved {total['saved_seconds']}s"
    )


def write_summary(markdown: str) -> None:
    """Append to ``GITHUB_STEP_SUMMARY`` when the runner provides it."""
    target = setting("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as summary:
            summary.write(markdown + "\n")
