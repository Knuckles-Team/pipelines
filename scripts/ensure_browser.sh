#!/usr/bin/env bash
# The headless Chromium the browser-driven suite tests open pages with: the
# playwright-managed browsers the suite's probe searches first, then a system
# Chrome/Chromium. When no browser is present, install the pinned headless
# shell (PIPE-GATES-R136); the suite's headless_chromium fixture fails naming
# this step when the browser is still missing afterwards.
#
# Usage: scripts/ensure_browser.sh   (idempotent; a no-op when a browser is present)
set -euo pipefail

have_browser() {
  local pattern
  for pattern in \
    "/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell" \
    "$HOME/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"; do
    if compgen -G "$pattern" >/dev/null 2>&1; then
      return 0
    fi
  done
  local name
  for name in chromium chromium-browser google-chrome google-chrome-stable; do
    if command -v "$name" >/dev/null 2>&1; then
      return 0
    fi
  done
  return 1
}

if have_browser; then
  echo "ensure_browser: a headless Chromium is present"
  exit 0
fi

# The pin matches the browser build the suite's probe searches for; uvx runs
# the pinned playwright CLI, which installs the headless shell into the cache
# directory the probe searches. Idempotent: an existing install is kept.
echo "ensure_browser: no headless Chromium found; installing the pinned headless shell"
uvx playwright@1.66.1 install chromium-headless-shell
