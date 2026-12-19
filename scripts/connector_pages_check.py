#!/usr/bin/env python3
"""Check a connector repository against the connector pages standard (PIPE-PAGES-R102).

    python scripts/connector_pages_check.py <repository> [--slug NAME] [--hub | --project]

One line per problem, ``CP00n <path>: <what>``, and exit 1 on any. The codes and the standard they enforce are
in ``reference/project-pages.md``; the logic is ``pipelines_hooks/connector/pages.py``, which the
connector-standard member ``pages`` also runs. This command adds the two checks that need pipelines data: the
shared stylesheet (CP006) and the explorer model (CP009). Standard library only.
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipelines_hooks.connector.pages import check, check_project  # noqa: E402

MODEL = ROOT / "scripts" / "architecture_explorer" / "model.json"
SHARED_CSS = ROOT / "templates" / "mkdocs-theme" / "extra.css"


def _declares_hub(repository: Path) -> bool:
    path = repository / "pyproject.toml"
    if not path.is_file():
        return False
    table = tomllib.loads(path.read_text(encoding="utf-8")).get("tool", {}).get("pipelines", {}).get("connector", {})
    return table.get("pages") == "hub"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--slug", help="the repository name when the directory is named otherwise")
    parser.add_argument("--hub", action="store_true", help="check for the hub (also on when pyproject declares pages = hub)")
    parser.add_argument("--project", action="store_true", help="check a project (a repository that is not a connector)")
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--shared-css", type=Path, default=SHARED_CSS)
    args = parser.parse_args(argv)
    if args.project:
        problems = check_project(args.repository)
        for line in problems:
            print(line)
        return 1 if problems else 0
    hub = args.hub or _declares_hub(args.repository)
    problems = check(args.repository, slug=args.slug, model=args.model, shared_css=args.shared_css, hub=hub)
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
