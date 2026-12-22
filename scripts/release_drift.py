"""Report a package whose version on main was never published (PIPE-RELEASE-R027).

``python scripts/release_drift.py`` reads the organization registry the architecture explorer
uses. For each registered repository that publishes to the package index it compares the
``[project].version`` in ``pyproject.toml`` on the default branch with the releases on the index.
A repository publishes when the index has its project or when one of its own workflows runs a
publish (a call of a shared publishing workflow or a direct upload step). A repository that does
neither, such as a tool repository consumers install from git, is out of scope. A repository
drifts when its version is unpublished and the head commit of the default branch is older than
the grace period. The report lists each drift; the exit code is 1.

For the same repositories it reports the newest ``v<MAJOR.MINOR.PATCH>`` tag whose version the
index does not serve (PIPE-RELEASE-R018.7): the release stopped after its tag. A tag younger than
two hours is printed as ``PENDING`` and does not fail the run, because its release may still run.
An older tag below a published one is not reported, because a newer version is out. The script
never tags, publishes or edits anything.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import tomllib
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

REGISTRY = Path(__file__).resolve().parent / "architecture_explorer" / "registry.json"
GRACE = timedelta(hours=24)
TAG_GRACE = timedelta(hours=2)
RELEASE_TAG = re.compile(r"refs/tags/v(\d+)\.(\d+)\.(\d+)")
# A transient server error or timeout is retried with bounded exponential backoff.
TRANSIENT = frozenset({500, 502, 503, 504})
ATTEMPTS = 5
BACKOFF = 2.0
# A workflow publishes when it calls a shared publishing workflow by reference or uploads itself.
# A reusable definition (``workflow_call``) is not a publish of the repository that defines it.
PUBLISHES = re.compile(
    r"uses:\s*\S+/\.github/workflows/(?:python|connector|maturin)_pipeline\.ya?ml@"
    r"|pypa/gh-action-pypi-publish|\btwine\s+upload\b|\buv\s+publish\b|\bmaturin\s+publish\b"
)
REUSABLE = re.compile(r"(?m)^\s*workflow_call\s*:")


def normalize(name: str) -> str:
    """The index's normalized project name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _get(url: str, token: str | None = None, raw: bool = False) -> bytes | None:
    """GET a URL; None for a 404; transient 5xx and timeouts retry up to ATTEMPTS times."""
    headers = {"User-Agent": "release-drift"}
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    if raw:
        headers["Accept"] = "application/vnd.github.raw"
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as resp:  # noqa: S310 - https only
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code not in TRANSIENT or attempt == ATTEMPTS - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == ATTEMPTS - 1:
                raise
        time.sleep(BACKOFF * 2**attempt)
    raise AssertionError("unreachable")


def main_state(slug: str, owner: str, token: str | None, get=_get) -> tuple[str, str, datetime] | None:
    """(project name, version, head commit time) of the default branch; None without a static version."""
    api = f"https://api.github.com/repos/{owner}/{slug}"
    meta = get(api, token)
    text = get(f"{api}/contents/pyproject.toml", token, True)
    if meta is None or text is None:
        return None
    branch = json.loads(meta)["default_branch"]
    project = tomllib.loads(text.decode()).get("project", {})
    if "name" not in project or "version" not in project:
        return None
    head = json.loads(get(f"{api}/commits/{branch}", token) or b"{}")
    when = datetime.fromisoformat(head["commit"]["committer"]["date"].replace("Z", "+00:00"))
    return project["name"], project["version"], when


def published(name: str, get=_get) -> set[str] | None:
    """Versions on the index; None when the project is not there."""
    body = get(f"https://pypi.org/pypi/{normalize(name)}/json")
    return None if body is None else set(json.loads(body)["releases"])


def has_publish_workflow(slug: str, owner: str, token: str | None, get=_get) -> bool:
    """True when a workflow of the repository itself publishes to the package index."""
    api = f"https://api.github.com/repos/{owner}/{slug}/contents/.github/workflows"
    listing = get(api, token)
    for item in json.loads(listing) if listing else []:
        if not item["name"].endswith((".yml", ".yaml")):
            continue
        text = (get(f"{api}/{item['name']}", token, True) or b"").decode()
        if PUBLISHES.search(text) and not REUSABLE.search(text):
            return True
    return False


def is_archived(slug: str, owner: str, token: str | None, get=_get) -> bool:
    meta = get(f"https://api.github.com/repos/{owner}/{slug}", token)
    return meta is None or bool(json.loads(meta).get("archived"))


def newest_tag(slug: str, owner: str, token: str | None, get=_get) -> tuple[str, dict] | None:
    """(version, git object) of the highest release tag; None without one."""
    refs = json.loads(get(f"https://api.github.com/repos/{owner}/{slug}/git/matching-refs/tags/v", token) or b"[]")
    found = [
        (tuple(map(int, match.groups())), ref["object"]) for ref in refs if (match := RELEASE_TAG.fullmatch(ref["ref"]))
    ]
    if not found:
        return None
    version, target = max(found, key=lambda item: item[0])
    return ".".join(map(str, version)), target


def tag_time(slug: str, owner: str, token: str | None, target: dict, get=_get) -> datetime:
    """When a tag was set: the annotated tag's own time, or its commit's time for a plain ref."""
    kind, field = ("tags", "tagger") if target["type"] == "tag" else ("commits", "committer")
    document = json.loads(
        get(f"https://api.github.com/repos/{owner}/{slug}/git/{kind}/{target['sha']}", token) or b"{}"
    )
    return datetime.fromisoformat(document[field]["date"].replace("Z", "+00:00"))


def unpublished_tags(registry: dict, now: datetime, token: str | None = None, get=_get) -> tuple[list[str], list[str]]:
    """(unpublished, pending): one line per repository whose newest release tag the index does not serve."""
    owner = registry["owner"]
    late: list[str] = []
    pending: list[str] = []
    for entry in registry["repositories"]:
        slug = entry["slug"]
        if is_archived(slug, owner, token, get):
            continue
        state = main_state(slug, owner, token, get)
        tag = newest_tag(slug, owner, token, get) if state else None
        if state is None or tag is None:
            continue
        name, (version, target) = state[0], tag
        versions = published(name, get)
        if versions is None and not has_publish_workflow(slug, owner, token, get):
            continue
        if version in (versions or ()):
            continue
        when = tag_time(slug, owner, token, target, get)
        line = f"{slug}: v{version} was tagged {when:%Y-%m-%d %H:%M}Z, and the index does not serve {name} {version}"
        (late if now - when > TAG_GRACE else pending).append(line)
    return late, pending


def audit(registry: dict, now: datetime, token: str | None = None, get=_get, grace: timedelta = GRACE) -> list[str]:
    """One line per drifting repository."""
    owner, findings = registry["owner"], []
    for entry in registry["repositories"]:
        slug = entry["slug"]
        if is_archived(slug, owner, token, get):
            continue
        state = main_state(slug, owner, token, get)
        if state is None:
            continue
        name, version, when = state
        versions = published(name, get)
        if versions is None and not has_publish_workflow(slug, owner, token, get):
            continue
        if versions is not None and version in versions:
            continue
        if now - when <= grace:
            continue
        seen = "not on the index" if versions is None else "unpublished"
        findings.append(f"{slug}: main has {name} {version} ({seen}); head is {when:%Y-%m-%d %H:%M}Z")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    args = parser.parse_args(argv)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    now, token = datetime.now(UTC), os.environ.get("GITHUB_TOKEN")
    findings = audit(registry, now, token)
    for line in findings:
        print(f"DRIFT {line}")
    late, pending = unpublished_tags(registry, now, token)
    for line in late:
        print(f"UNPUBLISHED {line}")
    for line in pending:
        print(f"PENDING {line}")
    print(f"release tags: {len(late)} repositories with a tag the index does not serve, {len(pending)} pending")
    print(f"release drift: {len(findings)} repositories with an unpublished version on main")
    return 1 if findings or late else 0


if __name__ == "__main__":
    sys.exit(main())
