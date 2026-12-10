"""Audit that every spec of every registered repository declares its Canopy part (PIPE-GATES-R118).

Read-only. For each non-archived registered repository it lists the `specs/<dir>/spec.md` files of
the default branch, reads them, and runs the same `check_parts` the spec-standard gate runs. It
prints one line per finding and exits 1 when any exists, so a change to the placement standard
that leaves a repository's specs undeclared is seen by the next audit instead of by that
repository's next push. It never changes a repository.

Usage: GH_TOKEN=<read token> python scripts/audit_part_lines.py [--repo name ...]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from audit_ruleset_conformance import Api, github_api  # noqa: E402

from pipelines_hooks.specs.part_line import check_parts  # noqa: E402

REGISTRY = ROOT / "scripts" / "architecture_explorer" / "registry.json"
SPEC_PATH = re.compile(r"^specs/([^/]+)/spec\.md$")
Fetch = Callable[[str, str, str], str]


def raw_fetch(token: str) -> Fetch:
    """Return a reader of one file at a branch of a repository."""

    def get(repo: str, branch: str, path: str) -> str:
        url = f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "part-audit"})
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed https host
            return resp.read().decode("utf-8")

    return get


def repo_specs(api: Api, fetch: Fetch, owner: str, slug: str) -> dict[str, str]:
    """The `spec.md` text of every spec directory on the default branch."""
    info = api(f"repos/{owner}/{slug}")
    if info["archived"]:  # type: ignore[index]
        return {}
    branch = info["default_branch"]  # type: ignore[index]
    tree = api(f"repos/{owner}/{slug}/git/trees/{branch}?recursive=1")
    paths = [e["path"] for e in tree["tree"] if SPEC_PATH.match(e["path"])]  # type: ignore[index]
    return {SPEC_PATH.match(p).group(1): fetch(f"{owner}/{slug}", branch, p) for p in paths}  # type: ignore[union-attr]


def audit(api: Api, fetch: Fetch, registry: dict, only: list[str] | None = None) -> list[str]:
    """One line per `Part:` finding across the registered repositories."""
    owner = registry["owner"]
    lines: list[str] = []
    for entry in registry["repositories"]:
        if only and entry["name"] not in only:
            continue
        try:
            specs = repo_specs(api, fetch, owner, entry["slug"])
        except urllib.error.HTTPError as exc:
            lines.append(f"{entry['slug']}: cannot read specs (HTTP {exc.code})")
            continue
        lines.extend(f"{entry['slug']}: {f.render()}" for f in check_parts(entry["name"], specs, registry))
    return lines


def main(argv: list[str] | None = None, api: Api | None = None, fetch: Fetch | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", default=[], help="audit only these registry names")
    args = parser.parse_args(argv)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if api is None or fetch is None:
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            print("part audit: CANNOT RUN: GH_TOKEN is not set", file=sys.stderr)
            return 2
        api, fetch = github_api(token), raw_fetch(token)
    findings = audit(api, fetch, registry, args.repo)
    for line in findings:
        print(f"PART {line}")
    print(f"part audit: {len(findings)} finding(s) across {len(registry['repositories'])} repositories")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
