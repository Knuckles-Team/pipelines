"""``pipelines-connector {version,sdk-range,release-check,stamp-source,render,generate,security,api-parity} ...``: the connector build commands (not hooks)."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Sequence

from pipelines_hooks.core.errors import CannotRun

COMMANDS = {
    "version": "pipelines_hooks.connector.version",
    "sdk-range": "pipelines_hooks.connector.sdk_range",
    "release-check": "pipelines_hooks.connector.release_check",
    "stamp-source": "pipelines_hooks.connector.source_stamp",
    "render": "pipelines_hooks.connector.container",
    "generate": "pipelines_hooks.connector.generate",
    "security": "pipelines_hooks.connector.security",
    "api-parity": "pipelines_hooks.connector.api_parity",
}


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in COMMANDS:
        print(f"usage: pipelines-connector {{{','.join(COMMANDS)}}} [args]", file=sys.stderr)
        return 2
    try:
        return int(importlib.import_module(COMMANDS[args[0]]).main(args[1:]))
    except CannotRun as exc:
        print(f"pipelines-connector {args[0]}: CANNOT RUN: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
