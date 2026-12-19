#!/usr/bin/env python3
"""Check a connector repository against the connector pages standard (PIPE-PAGES-R102).

    python scripts/connector_pages_check.py <repository> [--slug NAME]

One line per problem, ``CP00n <path>: <what>``, and exit 1 on any. The codes and the standard they enforce are
in ``reference/connector-pages.md``; the logic is ``pipelines_hooks/connector/pages.py``, which the
connector-standard member ``pages`` also runs. This command adds the two checks that need pipelines data: the
shared stylesheet (CP006) and the explorer model (CP009). Standard library only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipelines_hooks.connector.pages import check  # noqa: E402

MODEL = ROOT / "scripts" / "architecture_explorer" / "model.json"
SHARED_CSS = ROOT / "templates" / "mkdocs-theme" / "extra.css"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--slug", help="the repository name when the directory is named otherwise")
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--shared-css", type=Path, default=SHARED_CSS)
    args = parser.parse_args(argv)
    problems = check(args.repository, slug=args.slug, model=args.model, shared_css=args.shared_css)
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
