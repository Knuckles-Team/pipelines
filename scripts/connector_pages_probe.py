#!/usr/bin/env python3
"""Probe the live connector pages: does each carry the connector bar, which hub major, which heading (PIPE-PAGES-R103).

    python scripts/connector_pages_probe.py [--registry URL]

Reads the registry of the front site, fetches each connector's page and prints one line per connector. Exits 1
while any connector page lacks the bar and names each. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REGISTRY = "https://knuckles-team.github.io/ecosystem.json"
MAJOR = re.compile(r"/assets/hub/v(\d+)/")
H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
TAGS = re.compile(r"<[^>]+>")


def fetch(url: str, opener=urllib.request.urlopen) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "connector-pages-probe/1.0"})
    with opener(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def inspect(html: str) -> dict:
    """What the probe reports of one page: bar count, hub major (or None) and the first heading text."""
    match = MAJOR.search(html)
    heading = H1.search(html)
    return {
        "bar": html.count("data-cx-bar"),
        "major": int(match.group(1)) if match else None,
        "h1": " ".join(TAGS.sub("", heading.group(1)).replace("\u00b6", "").split()) if heading else "",
    }


def probe(registry: dict, *, opener=urllib.request.urlopen, workers: int = 12) -> list[dict]:
    """One result per connector: id, address, and either the inspection or the error."""

    def one(entry: dict) -> dict:
        result = {"id": entry["id"], "page": entry.get("page_url"), "name": entry.get("name", entry["id"])}
        if not result["page"]:
            return {**result, "error": "no page published"}
        try:
            return {**result, **inspect(fetch(result["page"], opener))}
        except OSError as exc:
            return {**result, "error": str(exc)}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(one, registry.get("connectors", [])))


def failures(results: list[dict]) -> list[str]:
    out = []
    for r in results:
        if r.get("error"):
            out.append(f"{r['id']}: {r['error']}")
        elif r["bar"] != 1:
            out.append(f"{r['id']}: connector bar count {r['bar']}, expected 1")
        elif r["h1"] != r["name"]:
            out.append(f"{r['id']}: heading {r['h1']!r} is not the given name {r['name']!r}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default=REGISTRY)
    args = parser.parse_args(argv)
    results = probe(json.loads(fetch(args.registry)))
    bad = failures(results)
    for line in bad:
        print(line, file=sys.stderr)
    print(f"connector pages: {len(results) - len(bad)} of {len(results)} carry the bar and the given name")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
