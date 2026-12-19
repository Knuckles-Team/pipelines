#!/usr/bin/env python3
"""Print where the front site shows a repository: ``connectors`` or ``projects`` (PIPE-PAGES-R123).

    python scripts/front_site_kind.py <repository>

The answer comes from the registry document the front site publishes. A repository the site lists in neither
group stops the build with REPOSITORY_NOT_LISTED, so a redirect never points at a page that does not exist.
Standard library only.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request

REGISTRY = "https://knuckles-team.github.io/ecosystem.json"


def kind(repository: str, document: dict) -> str:
    """``connectors`` or ``projects`` for a listed repository; ``ValueError`` for any other."""
    for group in ("connectors", "projects"):
        if any(entry.get("id") == repository for entry in document.get(group, [])):
            return group
    raise ValueError(f"REPOSITORY_NOT_LISTED: {repository} is in neither group of the front site registry")


def load(opener=urllib.request.urlopen) -> dict:
    last: Exception | None = None
    for attempt in range(3):
        try:
            with opener(REGISTRY, timeout=30) as response:
                return json.loads(response.read())
        except (OSError, ValueError) as error:
            last = error
            time.sleep(2 * (attempt + 1))
    raise OSError(f"REGISTRY_UNREACHABLE: {last}")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: front_site_kind.py <repository>", file=sys.stderr)
        return 2
    try:
        print(kind(args[0], load()))
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
