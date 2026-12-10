"""Audit that every hook id a consumer workflow runs by name is selected in its config (PIPE-GATES-R119).

Read-only. `pre-commit run <id>` fails with "No hook with id" when the repository's
`.pre-commit-config.yaml` does not select that id, which happens when a shared hook is renamed,
removed or never wired. For each non-archived registered repository the audit reads the default
branch's workflows and config, extracts every id named after `pre-commit run`, and prints one
line per id the config does not select. It exits 1 on any finding and never changes a repository.

Usage: GH_TOKEN=<read token> python scripts/audit_hook_refs.py [--repo name ...]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
import urllib.error
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from audit_part_lines import raw_fetch  # noqa: E402
from audit_ruleset_conformance import Api, github_api  # noqa: E402

REGISTRY = ROOT / "scripts" / "architecture_explorer" / "registry.json"
WORKFLOW = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")
RUN = re.compile(r"pre-commit(?:==[\w.]+)?\s+run\b([^\n|;&]*)")
VALUE_FLAGS = {
    "--config",
    "-c",
    "--from-ref",
    "--to-ref",
    "--hook-stage",
    "--files",
    "--source",
    "--origin",
    "-s",
    "-o",
}
CONFIG_ID = re.compile(r"^\s*-?\s*id:\s*([\w.-]+)\s*$", re.MULTILINE)
Fetch = Callable[[str, str, str], str]


def referenced_ids(text: str) -> set[str]:
    """Hook ids named after `pre-commit run`, ignoring flags and their values."""
    ids: set[str] = set()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    for match in RUN.finditer(code):
        try:
            tokens = shlex.split(match.group(1))
        except ValueError:
            continue
        skip = False
        for token in tokens:
            if skip:
                skip = False
            elif token in VALUE_FLAGS:
                skip = True
            elif token.startswith("-") or "$" in token or "{" in token:
                continue
            elif re.fullmatch(r"[a-z][\w.-]*", token):
                ids.add(token)
    return ids


def audit(api: Api, fetch: Fetch, registry: dict, only: list[str] | None = None) -> list[str]:
    """One line per referenced hook id a repository's config does not select."""
    owner = registry["owner"]
    lines: list[str] = []
    for entry in registry["repositories"]:
        if only and entry["name"] not in only:
            continue
        slug = entry["slug"]
        try:
            info = api(f"repos/{owner}/{slug}")
            if info["archived"]:  # type: ignore[index]
                continue
            branch = info["default_branch"]  # type: ignore[index]
            tree = api(f"repos/{owner}/{slug}/git/trees/{branch}?recursive=1")
            paths = [e["path"] for e in tree["tree"] if WORKFLOW.match(e["path"])]  # type: ignore[index]
            config = fetch(f"{owner}/{slug}", branch, ".pre-commit-config.yaml") if paths else ""
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                lines.append(f"{slug}: cannot read workflows or config (HTTP {exc.code})")
            continue
        selected = set(CONFIG_ID.findall(config))
        for path in paths:
            for hook in sorted(referenced_ids(fetch(f"{owner}/{slug}", branch, path)) - selected):
                lines.append(
                    f"{slug}: {path} runs `pre-commit run {hook}` but .pre-commit-config.yaml selects no hook with that id"
                )
    return lines


def main(argv: list[str] | None = None, api: Api | None = None, fetch: Fetch | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", default=[], help="audit only these registry names")
    args = parser.parse_args(argv)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if api is None or fetch is None:
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            print("hook-ref audit: CANNOT RUN: GH_TOKEN is not set", file=sys.stderr)
            return 2
        api, fetch = github_api(token), raw_fetch(token)
    findings = audit(api, fetch, registry, args.repo)
    for line in findings:
        print(f"HOOKREF {line}")
    print(f"hook-ref audit: {len(findings)} finding(s) across {len(registry['repositories'])} repositories")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
