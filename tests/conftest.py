"""Suite-wide fixtures."""

from __future__ import annotations

import importlib.util

import pytest

from tests.git_fixture_environment import ROUTING

# Modules the suite imports that a bare interpreter lacks. A missing one used to surface as
# dozens of unrelated collection errors and failures.
REQUIRED_MODULES = ("tree_sitter", "tree_sitter_rust", "yaml")


def pytest_configure(config: pytest.Config) -> None:
    """Refuse to run in an interpreter that lacks a required dependency, with the one fix."""
    missing = [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]
    if missing:
        raise pytest.UsageError(
            f"missing required modules: {', '.join(missing)}. This is not the locked environment. "
            "Run `scripts/bootstrap.sh` once, then `uv run --frozen python -m pytest -q`."
        )


@pytest.fixture(autouse=True)
def _no_ambient_git_routing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear the repository selectors a git hook exports (GIT_DIR, GIT_INDEX_FILE, ...).

    Under pre-commit or pre-push the suite inherits them, and a test that runs
    ``git`` in a temporary repository would otherwise write the calling
    repository's index (a pre-push once staged the deletion of every file).
    A test that needs one sets it with ``monkeypatch``.
    """
    for key in ROUTING:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture(autouse=True)
def _pinned_token_package(monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve the fabricated design-token package: no suite run reaches a registry.

    Both Pages generators resolve the pinned package through
    ``scripts.pages_tokens`` (the dashboard renderer and the explorer build).
    The seam swaps two things and nothing else: the download serves the
    fabricated tarball, and the committed lock's integrity is re-pinned to
    that payload, so the resolver runs end to end — lock shape, constant-time
    verification, extraction, the fleet theme contract and the Canopy
    derivation — with its real code paths. A lock the test points elsewhere
    at is read and validated untouched. The real download is proved by the
    Pages workflows, not here.
    """
    from pathlib import Path

    from scripts import pages_tokens
    from tests import theme_fixture

    real_load_lock = pages_tokens.load_lock
    payload = theme_fixture.tarball()
    fixture_lock = theme_fixture.lock(payload)

    def load(path: Path = pages_tokens.LOCK_PATH) -> dict:
        lock = real_load_lock(path)
        if Path(path) == pages_tokens.LOCK_PATH:
            lock = {**lock, "integrity": fixture_lock["integrity"]}
        return lock

    monkeypatch.setattr(pages_tokens, "fetch_payload", lambda pin, **kwargs: payload)
    monkeypatch.setattr(pages_tokens, "load_lock", load)
