#!/usr/bin/env python3
"""Bake the front site's versioned design assets into a connector site (PIPE-PAGES-R099).

The front site publishes ``/assets/hub/v<major>/`` with ``connector.css`` (the bundle: tokens, shell and
connector rules), the parts it is built from, ``shell.js``, ``categories.json`` and ``manifest.json`` (major,
files, sha256 of each). A connector page links the baked snapshot by relative address and then the live set by
the root address, so the live rules win when they exist and the snapshot keeps the page whole when they do not.
The source is a directory or an https address. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

BUNDLE = "connector.css"
REQUIRED = (BUNDLE, "shell.js", "categories.json")


class HubAssetsError(ValueError):
    """HUB_ASSETS_MISSING or HUB_ASSETS_MISMATCH; the text before the first colon is the code."""


def _read(source: str, name: str) -> bytes:
    if source.startswith(("https://", "http://localhost", "http://127.0.0.1")):
        try:
            with urllib.request.urlopen(f"{source.rstrip('/')}/{name}", timeout=30) as response:
                return response.read()
        except OSError as exc:
            raise HubAssetsError(f"HUB_ASSETS_MISSING: {name} at {source}: {exc}") from exc
    path = Path(source) / name
    if not path.is_file():
        raise HubAssetsError(f"HUB_ASSETS_MISSING: {name} in {source}")
    return path.read_bytes()


def bake(source: str, dest: Path, *, major: int) -> list[str]:
    """Copy the set of ``major`` from ``source`` into ``dest`` after checking every hash; returns the file names."""
    manifest = json.loads(_read(source, "manifest.json"))
    if manifest.get("major") != major:
        raise HubAssetsError(f"HUB_ASSETS_MISSING: the hub publishes major {manifest.get('major')}, not {major}")
    files = manifest.get("files", {})
    for name in REQUIRED:
        if name not in files:
            raise HubAssetsError(f"HUB_ASSETS_MISSING: the manifest lists no {name}")
    dest.mkdir(parents=True, exist_ok=True)
    for name, digest in sorted(files.items()):
        data = _read(source, name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise HubAssetsError(f"HUB_ASSETS_MISMATCH: {name} differs from its manifest hash")
        (dest / name).write_bytes(data)
    (dest / "manifest.json").write_bytes(json.dumps(manifest, indent=1).encode() + b"\n")
    return sorted(files)


def link_tags(major: int, prefix: str = "") -> str:
    """The two stylesheet links in their fixed order: the baked snapshot, then the live set."""
    return (
        f'<link rel="stylesheet" href="{prefix}assets/hub/v{major}/{BUNDLE}" data-cx-assets="baked">'
        f'<link rel="stylesheet" href="/assets/hub/v{major}/{BUNDLE}" data-cx-assets="live">'
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="a directory or an https address of the published set")
    parser.add_argument("--major", type=int, required=True)
    parser.add_argument("--site-assets", type=Path, required=True, help="the site's assets directory")
    args = parser.parse_args(argv)
    try:
        files = bake(args.source, args.site_assets / "hub" / f"v{args.major}", major=args.major)
    except HubAssetsError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"connector hub assets: {len(files)} files baked for major {args.major}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
