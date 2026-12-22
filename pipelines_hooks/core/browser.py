"""The one search for a headless Chromium: gates, scripts, the suite and the CI setup all use it.

``python3 -m pipelines_hooks.core.browser`` prints the binary, or exits 1 when there is none.
It needs only the standard library, so the setup scripts run it before an environment exists.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

from pipelines_hooks.core.settings import setting

SHELL = "chrome-headless-shell-linux64/chrome-headless-shell"
SYSTEM_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")


def managed_roots() -> list[Path]:
    """Where the pinned headless shell can be: the configured path, the runner's cache, then the defaults."""
    roots = []
    if configured := setting("PLAYWRIGHT_BROWSERS_PATH"):
        roots.append(Path(configured))
    if cache := setting("CI_CACHE_ROOT"):
        roots.append(Path(cache) / "ms-playwright")
    return [*roots, Path("/opt/pw-browsers"), Path.home() / ".cache/ms-playwright"]


def _build(install: Path) -> int:
    match = re.search(r"-(\d+)$", install.name)
    return int(match.group(1)) if match else -1


def managed_browser() -> str | None:
    """The newest complete install. Another job can still be unpacking one, so the completion marker decides."""
    for root in managed_roots():
        for install in sorted(root.glob("chromium_headless_shell-*"), key=_build, reverse=True):
            if (install / "INSTALLATION_COMPLETE").is_file() and (install / SHELL).is_file():
                return str(install / SHELL)
    return None


def find_browsers() -> list[str]:
    """Every usable browser, the pinned headless shell first and then the system browsers."""
    found = [managed_browser(), *(shutil.which(name) for name in SYSTEM_NAMES)]
    return [path for path in found if path]


def find_browser() -> str | None:
    return next(iter(find_browsers()), None)


def main() -> int:
    path = find_browser()
    if path is None:
        print("no headless Chromium found: run scripts/ensure_browser.sh", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
