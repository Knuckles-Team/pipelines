"""Whether the process runs under a CI runner."""

from __future__ import annotations

from pipelines_hooks.core.settings import setting


def in_ci() -> bool:
    """True under a CI runner (GitHub Actions and most CI systems export ``CI``)."""
    return setting("CI").casefold() not in {"", "0", "false", "no"}
