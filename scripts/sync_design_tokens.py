"""Materialize the fleet design language into the shared Pages theme.

One canonical source (``templates/design-language/tokens.json``) renders the
design-language block of ``templates/mkdocs-theme/extra.css``. ``sync`` writes
the rendered block between the block markers, replacing any earlier rendering;
``check`` proves the committed stylesheet still holds exactly the rendered
block. The value comparison lives in the conformance gate module
(:mod:`pipelines_hooks.design.tokens`), so the sync, the check and the gate
hold one comparison and one source.

Exit status: 0 clean, 1 drift, 2 cannot run (source or stylesheet absent,
unparsable, or the markers are half-present).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.design.tokens import BLOCK_BEGIN, BLOCK_END, THEME_REL, TOKENS_REL, load_tokens, theme_block


class SyncError(Exception):
    """The token source or the theme stylesheet is absent or unparsable."""


def _render(repository: Path) -> str:
    """Render the theme's design-language block from the canonical source."""
    try:
        tokens = load_tokens(repository / TOKENS_REL)
    except CannotRun as exc:
        raise SyncError(str(exc)) from exc
    return theme_block(tokens)


def _splice(existing: str, block: str) -> str:
    """Replace the marked block in place, or append it when no block exists yet."""
    begin = existing.find(BLOCK_BEGIN)
    end = existing.find(BLOCK_END)
    if begin != -1 or end != -1:
        if begin == -1 or end == -1 or end < begin:
            raise SyncError(f"{THEME_REL} carries a half-present design-language block")
        return existing[:begin] + block + existing[end + len(BLOCK_END) :]
    return existing.rstrip("\n") + "\n\n" + block + "\n"


def _read(repository: Path, name: str) -> str:
    path = repository / name
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SyncError(f"{name} is unreadable: {exc}") from exc


def _sync(repository: Path) -> int:
    existing = _read(repository, THEME_REL)
    block = _render(repository)
    updated = _splice(existing, block)
    if updated == existing:
        print(f"sync-design-tokens: clean ({THEME_REL} already holds the rendered block)")
        return 0
    (repository / THEME_REL).write_text(updated, encoding="utf-8")
    print(f"sync-design-tokens: wrote the design-language block into {THEME_REL}")
    return 0


def _check(repository: Path) -> int:
    stylesheet = _read(repository, THEME_REL)
    block = _render(repository)
    begin = stylesheet.find(BLOCK_BEGIN)
    end = stylesheet.find(BLOCK_END)
    if begin == -1 or end == -1 or end < begin:
        print(f"sync-design-tokens: drift: {THEME_REL} holds no complete design-language block", file=sys.stderr)
        return 1
    if stylesheet[begin : end + len(BLOCK_END)] != block:
        print(
            f"sync-design-tokens: drift: {THEME_REL} differs from the block rendered from {TOKENS_REL}; run sync",
            file=sys.stderr,
        )
        return 1
    print(f"sync-design-tokens: clean ({THEME_REL} holds the rendered block)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("sync", "check"))
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    args = parser.parse_args(argv)
    try:
        return _sync(args.root) if args.mode == "sync" else _check(args.root)
    except SyncError as exc:
        print(f"sync-design-tokens: CANNOT RUN: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
