#!/usr/bin/env python3
"""Write the effective documentation configuration of a connector from its manifest keys only (PIPE-PAGES-R098).

A connector's own ``mkdocs.yml`` keeps only what names and arranges its content. Every presentation key it
declares (theme, palette, favicon, logo, stylesheets, scripts, social links, plugins other than the default
search) is dropped and named, so the shared base configuration supplies the whole look. Blocks are kept as
text, so tags such as the diagram fence survive untouched. Standard library only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipelines_hooks.connector.pages import MANIFEST_KEYS, split_blocks  # noqa: E402

BASE = ".pipeline-theme/templates/mkdocs-theme/base.mkdocs.yml"


class ConfigError(ValueError):
    """CONNECTOR_CONFIG_INVALID: the manifest cannot be read."""


def effective_config(text: str, *, record: str | None = None) -> tuple[str, list[str]]:
    """The effective configuration text and the names of the keys that were dropped."""
    blocks = split_blocks(text)
    keys = [key for key, _ in blocks]
    if "site_name" not in keys:
        raise ConfigError("CONNECTOR_CONFIG_INVALID: mkdocs.yml has no site_name")
    kept = {key: block for key, block in blocks if key in MANIFEST_KEYS}
    for key in kept:
        if keys.count(key) > 1:
            raise ConfigError(f"CONNECTOR_CONFIG_INVALID: {key} is declared twice")
    dropped = [key for key in dict.fromkeys(keys) if key not in MANIFEST_KEYS and key != "INHERIT"]
    out = [f"INHERIT: {BASE}\n"]
    out += [kept[key] for key in MANIFEST_KEYS if key in kept]
    if record:
        out.append(f"extra:\n  connector_record: {record}\n")
    return "".join(out), dropped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mkdocs", type=Path, default=Path("mkdocs.yml"))
    parser.add_argument("--out", type=Path, help="write here; default is to replace the file")
    parser.add_argument("--record", help="the connector page record, relative to the repository root")
    args = parser.parse_args(argv)
    try:
        text, dropped = effective_config(args.mkdocs.read_text(encoding="utf-8"), record=args.record)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    (args.out or args.mkdocs).write_text(text, encoding="utf-8")
    for key in dropped:
        print(f"connector pages: dropped presentation key {key}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
