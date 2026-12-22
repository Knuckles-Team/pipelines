#!/usr/bin/env bash
# The headless Chromium the browser-driven suite tests open pages with (PIPE-GATES-R136).
# pipelines_hooks/core/browser.py is the one search. When it finds nothing, this installs the
# pinned headless shell. A runner with a persistent cache (CI_CACHE_ROOT) keeps the shell
# there, and later steps of the job get the same path. Several jobs share that cache:
# playwright locks the directory during an install, the search accepts complete installs
# only, and no job removes a build that another one uses.
#
# Usage: scripts/ensure_browser.sh   (idempotent; a no-op when a browser is present)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ -z "${PLAYWRIGHT_BROWSERS_PATH:-}" && -n "${CI_CACHE_ROOT:-}" && -d "$CI_CACHE_ROOT" && -w "$CI_CACHE_ROOT" ]]; then
  export PLAYWRIGHT_BROWSERS_PATH="$CI_CACHE_ROOT/ms-playwright"
  if [[ -n "${GITHUB_ENV:-}" ]]; then
    echo "PLAYWRIGHT_BROWSERS_PATH=$PLAYWRIGHT_BROWSERS_PATH" >> "$GITHUB_ENV"
  fi
fi
export PLAYWRIGHT_SKIP_BROWSER_GC=1

search() { python3 -m pipelines_hooks.core.browser; }

if ! browser="$(search 2>/dev/null)"; then
  echo "ensure_browser: no headless Chromium found; installing the pinned headless shell"
  uvx playwright@1.66.1 install chromium-headless-shell
  browser="$(search)"
fi

# A binary that cannot load its libraries fails here and names each one.
missing="$( (ldd "$browser" 2>/dev/null || true) | awk '/not found/ {print $1}' | sort -u)"
if [[ -n "$missing" ]]; then
  echo "ensure_browser: $browser cannot start; this machine lacks these system libraries:" >&2
  printf '  %s\n' $missing >&2
  exit 2
fi
echo "ensure_browser: using $browser"
