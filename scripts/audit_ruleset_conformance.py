"""Audit that every registered repository's default branch requires exactly `CI required`.

Read-only. It also checks that every connector repository is admitted to the self-hosted runner group.
It lists the repositories of the pages-explorer registry, skips archived ones and the
explicit EXCLUDE entries, and reads the effective branch rules and repository settings through
the GitHub API. It prints one line per drift and exits 1 when any exists. It never changes a
repository: the owner applies `scripts/apply_repo_ci_settings.sh` after reviewing the list.

Usage: GH_TOKEN=<read token> python scripts/audit_ruleset_conformance.py [--repo owner/name ...]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "scripts" / "architecture_explorer" / "registry.json"
REQUIRED = "CI required"
# Repositories audited although the pages registry does not list them (front-door hub).
EXTRA = (".github",)
# The org runner group that carries the self-hosted runners the connector workflow's release jobs need
# (PIPE-GATES-R116). A repository outside it leaves its first main push queued with no runner.
RUNNER_GROUP = 3
# Repository -> reason it is not audited yet. An entry is removed when its reason ends.
EXCLUDE: dict[str, str] = {}

Api = Callable[[str], object]


def registry_repos(path: Path = REGISTRY) -> tuple[str, list[str]]:
    """Return the owner and the registered repository names plus the extras."""
    data = json.loads(path.read_text(encoding="utf-8"))
    names = [entry["slug"] for entry in data["repositories"]]
    return data["owner"], sorted({*names, *EXTRA})


def connector_repos(path: Path = REGISTRY) -> list[str]:
    """The registered repositories that call the connector workflow."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return sorted(e["slug"] for e in data["repositories"] if e.get("kind") == "connector")


def github_api(token: str) -> Api:
    """Return a GET function for the GitHub REST API."""

    def get(path: str) -> object:
        req = urllib.request.Request(
            f"https://api.github.com/{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "ruleset-audit",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed https host
            return json.loads(resp.read())

    return get


def required_checks(rules: list[dict]) -> set[str]:
    """Union of the contexts of every required-status-checks rule that applies to the branch."""
    found: set[str] = set()
    for rule in rules:
        if rule.get("type") == "required_status_checks":
            found.update(c["context"] for c in rule["parameters"]["required_status_checks"])
    return found


def audit_repo(api: Api, owner: str, name: str) -> list[str]:
    """Drift findings of one repository; empty when it conforms or is archived."""
    info = api(f"repos/{owner}/{name}")
    if info["archived"]:
        return []
    findings: list[str] = []
    rules = api(f"repos/{owner}/{name}/rules/branches/{info['default_branch']}")
    checks = required_checks(rules)
    if checks != {REQUIRED}:
        shown = ", ".join(sorted(checks)) or "no required check"
        findings.append(f"{name}: main requires [{shown}], expected exactly [{REQUIRED}]")
    if "allow_auto_merge" not in info:
        # The API omits the field for a token without repository administration read.
        findings.append(f"{name}: cannot read allow_auto_merge (set RULESET_AUDIT_TOKEN with administration read)")
    elif not info["allow_auto_merge"]:
        findings.append(f"{name}: allow_auto_merge is off")
    return findings


def audit(api: Api, owner: str, names: list[str], exclude: dict[str, str] = EXCLUDE) -> list[str]:
    """Drift findings across the repositories, skipping the excluded ones."""
    findings: list[str] = []
    for name in names:
        if name in exclude:
            continue
        try:
            findings.extend(audit_repo(api, owner, name))
        except urllib.error.HTTPError as exc:
            findings.append(f"{name}: cannot read settings (HTTP {exc.code})")
    return findings


def runner_group_members(api: Api, owner: str, group: int = RUNNER_GROUP) -> set[str]:
    """Every repository name the runner group admits."""
    names: set[str] = set()
    page = 1
    while True:
        data = api(f"orgs/{owner}/actions/runner-groups/{group}/repositories?per_page=100&page={page}")
        batch = [r["name"] for r in data["repositories"]]  # type: ignore[index]
        names.update(batch)
        if len(batch) < 100:
            return names
        page += 1


def runner_group_findings(api: Api, owner: str, names: list[str], group: int = RUNNER_GROUP) -> list[str]:
    """One finding per connector repository the self-hosted runner group does not admit (PIPE-GATES-R116)."""
    if not names:
        return []
    try:
        members = runner_group_members(api, owner, group)
    except urllib.error.HTTPError as exc:
        return [
            f"runner group {group}: cannot read members (HTTP {exc.code}; the token needs organization administration read)"
        ]
    return [
        f"{name}: not in runner group {group}; its release jobs would queue with no runner "
        f"(scripts/apply_repo_ci_settings.sh adds it)"
        for name in names
        if name not in members
    ]


def pages_findings(api: Api, owner: str, names: list[str]) -> list[str]:
    """One finding per connector repository whose Pages site is not enabled for workflow builds (PIPE-GATES-R116)."""
    found: list[str] = []
    for name in names:
        try:
            site = api(f"repos/{owner}/{name}/pages")
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                found.append(f"{name}: cannot read the Pages site (HTTP {exc.code})")
                continue
            if api(f"repos/{owner}/{name}").get("archived"):  # type: ignore[union-attr]
                continue
            site = None
        if not site or site.get("build_type") != "workflow":  # type: ignore[union-attr]
            found.append(
                f"{name}: Pages is not enabled for workflow builds; its first release's pages deploy would fail "
                f"(scripts/apply_repo_ci_settings.sh enables it)"
            )
    return found


def main(argv: list[str] | None = None, api: Api | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", default=[], help="audit only these repository names")
    args = parser.parse_args(argv)
    owner, names = registry_repos()
    names = args.repo or names
    if api is None:
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            print("ruleset audit: CANNOT RUN: GH_TOKEN is not set", file=sys.stderr)
            return 2
        api = github_api(token)
    for name, reason in EXCLUDE.items():
        print(f"excluded: {name} ({reason})")
    findings = audit(api, owner, names)
    connectors = [n for n in connector_repos() if n in names and n not in EXCLUDE]
    findings.extend(runner_group_findings(api, owner, connectors))
    findings.extend(pages_findings(api, owner, connectors))
    for line in findings:
        print(f"DRIFT {line}")
    print(f"ruleset audit: {len(findings)} drift finding(s) across {len(names)} repositories")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
