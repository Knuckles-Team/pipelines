#!/usr/bin/env python3
"""Dependency-free, source-backed spec delivery snapshot (contract v1)."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

if __package__:
    from .spec_dashboard_render import render
    from .spec_dashboard_sources import read_records
    from .spec_dashboard_sources import record as record
    from .spec_dashboard_concepts import check_concept_links
    from .spec_dashboard_metadata import enrich_records
    from .spec_dashboard_architecture import mermaid
else:
    from spec_dashboard_render import render
    from spec_dashboard_sources import read_records
    from spec_dashboard_sources import record as record
    from spec_dashboard_concepts import check_concept_links
    from spec_dashboard_metadata import enrich_records
    from spec_dashboard_architecture import mermaid


def git(root, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, timeout=30, env=env).stdout


def github_snapshot(repository, token, opener=urlopen):
    """A failed page invalidates the complete collection, never a fake empty list."""
    result = {}
    for label, endpoint in [("issues", "issues"), ("pull_requests", "pulls")]:
        try:
            result[label] = {"available": True, "items": fetch_pages(repository, endpoint, token, opener=opener)}
        except Exception as error:
            result[label] = {
                "available": False,
                "items": None,
                "error": type(error).__name__ + ": GitHub snapshot unavailable",
            }
    return result


def fetch_pages(repository, endpoint, token, *, opener):
    items = []
    for page in range(1, 10001):
        url = f"https://api.github.com/repos/{repository}/{endpoint}?state=open&per_page=100&page={page}"
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "spec-delivery-dashboard"}
        if token:
            headers["Authorization"] = "Bearer " + token
        with opener(Request(url, headers=headers), timeout=30) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError("Invalid GitHub response")
        items.extend(public_items(batch, endpoint))
        if len(batch) < 100:
            return items
    raise ValueError("Pagination bound exceeded")


def public_items(batch, endpoint):
    for item in batch:
        if endpoint == "issues" and "pull_request" in item:
            continue
        yield {key: item[key] for key in ("number", "title", "html_url", "created_at", "updated_at")}


# A repository without a dashboard config reads every generated spec status.
DEFAULT_CONFIG = {"version": 1, "sources": [{"glob": "specs/*/status.json", "kind": "spec"}]}


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--config", type=Path, default=Path(".config/spec-dashboard.json"))
    parser.add_argument("--output", type=Path, default=Path("site/spec-delivery"))
    parser.add_argument("--repository", required=True)
    parser.add_argument("--readiness-debt", type=Path, default=None, help="readiness debt JSON from spec-standard")
    return parser


def parse_options(argv):
    parser = argument_parser()
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("repository must be owner/name")
    root = args.root.resolve()
    path = root / args.config
    config = json.loads(path.read_text()) if path.is_file() else DEFAULT_CONFIG
    if config.get("version") != 1:
        parser.error("config version must be 1")
    for source in config["sources"]:
        if Path(source["glob"]).is_absolute() or ".." in Path(source["glob"]).parts:
            parser.error("source globs must stay within root")
    return args, root, config


def create_snapshot(args, root, config):
    revision = git(root, "rev-parse", "HEAD").decode().strip()
    snapshot = {
        "version": 1,
        "repository": args.repository,
        "revision": revision,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "records": read_records(root, config),
        "github": github_snapshot(args.repository, os.environ.get("GITHUB_TOKEN")),
    }
    enrich_records(root, snapshot)
    debt = getattr(args, "readiness_debt", None)
    if debt is not None and debt.is_file():
        snapshot["readiness_debt"] = json.loads(debt.read_text(encoding="utf-8"))
    return snapshot


def main(argv=None):
    args, root, config = parse_options(argv)
    snapshot = create_snapshot(args, root, config)
    output = root / args.output
    output.mkdir(parents=True, exist_ok=True)
    (output / "snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    (output / "architecture.mmd").write_text(mermaid(snapshot))
    page = render(snapshot)
    (output / "index.html").write_text(page)
    return parity_status(page, root)


def parity_status(page, root):
    """1 when a concept link targets an anchor the repository's concepts page lacks."""
    concepts = root / "docs" / "concepts.md"
    missing = check_concept_links(page, concepts.read_text(encoding="utf-8")) if concepts.is_file() else []
    for anchor in missing:
        print("dangling concept link: #" + anchor, file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
