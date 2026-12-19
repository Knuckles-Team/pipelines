#!/usr/bin/env python3
"""Write the redirect pages of a repository whose page the hub renders (PIPE-PAGES-R120, PIPE-PAGES-R123).

    python scripts/connector_pages_redirects.py <repository> --out <directory> [--connector <id>] [--kind connectors|projects]

The connector id defaults to the repository directory name. Standard library only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipelines_hooks.connector import redirects  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--connector")
    parser.add_argument("--docs-dir", default="docs")
    parser.add_argument("--kind", choices=("connectors", "projects"), default="connectors")
    args = parser.parse_args(argv)
    connector = args.connector or args.repository.resolve().name
    written = redirects.write(args.repository, args.out, connector, args.docs_dir, args.kind)
    print(f"{len(written)} redirect pages for {connector}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
