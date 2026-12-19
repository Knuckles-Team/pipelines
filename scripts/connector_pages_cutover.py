#!/usr/bin/env python3
"""Report which connectors still declare the transitional ``legacy`` pages mode (PIPE-PAGES-R104).

    python scripts/connector_pages_cutover.py <directory holding connector checkouts>

Prints one line for each connector that does not declare ``pages = "standard"`` and exits 1 while any does. When it
exits 0 the whole fleet is on the standard and the transition ends: ``legacy`` and the workflow input
``connector_standard_enabled`` are removed, and the pages checks run for every connector without a declaration.
Standard library only.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

TABLE = ("tool", "pipelines", "connector")


def declared(root: Path) -> str:
    """The ``pages`` value a connector checkout declares; ``legacy`` when it declares none."""
    path = root / "pyproject.toml"
    if not path.is_file():
        return "missing"
    table = tomllib.loads(path.read_text(encoding="utf-8"))
    for key in TABLE:
        table = table.get(key, {})
    return str(table.get("pages", "legacy"))


def pending(base: Path) -> list[str]:
    """Connectors under ``base`` that are not on the standard, as ``name: mode`` lines."""
    found = []
    for root in sorted(p for p in base.iterdir() if p.is_dir() and (p / "pyproject.toml").is_file()):
        mode = declared(root)
        if mode != "standard":
            found.append(f"{root.name}: {mode}")
    return found


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or not Path(args[0]).is_dir():
        print("usage: connector_pages_cutover.py <directory holding connector checkouts>", file=sys.stderr)
        return 2
    lines = pending(Path(args[0]))
    for line in lines:
        print(line)
    if lines:
        print(f"{len(lines)} connectors are not on the standard yet", file=sys.stderr)
        return 1
    print("every connector is on the standard: remove `legacy` and `connector_standard_enabled`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
