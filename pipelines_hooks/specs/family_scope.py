"""Spec family names: the lowercase spec directory name with the repository's retired prefix replaced
(``.config/spec-aliases.toml``). A spec's place on the architecture page is its ``Part:`` line (PIPE-PAGES-R063)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from pipelines_hooks.specs.aliases import canonical_id
from pipelines_hooks.specs.requirements_doc import parse_rows


def prefix_aliases(aliases: Mapping[str, str]) -> dict[str, str]:
    """Only the prefix entries; an exact row-ID alias must never rename a spec directory."""
    return {k: v for k, v in aliases.items() if k.endswith("-")}


def canonical_family(name: str, aliases: Mapping[str, str]) -> str:
    """A spec directory name with the repository's retired prefix replaced by the canonical one."""
    return canonical_id(name, prefix_aliases(aliases))


def family_dirs(specs_dir: Path, *, require_rows: bool = False) -> list[str]:
    """Spec directory names; with ``require_rows`` only those whose ``requirements.md`` holds a row."""
    if not specs_dir.is_dir():
        return []
    names = sorted(p.name for p in specs_dir.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))
    if not require_rows:
        return names
    return [n for n in names if _has_rows(specs_dir / n / "requirements.md")]


def _has_rows(requirements: Path) -> bool:
    try:
        return bool(parse_rows(requirements.read_text(encoding="utf-8")))
    except (OSError, UnicodeError):
        return False
