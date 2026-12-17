"""Audit the dependency policy across the organization (PIPE-GATES-R109.5).

``python scripts/dependency_audit.py`` reads the organization registry the architecture explorer
uses. For every non-archived repository it reads ``uv.lock`` and ``pnpm-lock.yaml`` from the
default branch through the GitHub API, then reports:

* ``DEP_VERSION_DIVERGED``: a package that two or more locks resolve at different versions;
* ``DEP_NOT_NEWEST``: a package resolved below the newest release on PyPI or npm;
* ``DEP_EXTRAS_STALE``: a difference between the extras table of the supply-chain gate
  (``pipelines_hooks/core/sdk_extras.py``) and the ``pyproject.toml`` of scion-sdk on main.

The API budget is shared by every lane, so the run is bounded and never polls. Repository metadata
arrives in GraphQL batches of ``BATCH`` repositories; each lock is one contents request; the run
refuses to start a request past ``MAX_CALLS``. The package indexes are not part of that budget.
With ``--issue`` the run opens or updates the one tracking issue of this repository, found by its
label, with the table. The script never edits another repository.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml
from packaging.version import InvalidVersion, Version

REGISTRY = Path(__file__).resolve().parent / "architecture_explorer" / "registry.json"
LABEL = "dependency-audit"
TITLE = "Dependency audit: one version per package, always the newest"
BATCH = 25
MAX_CALLS = 400
BODY_LIMIT = 60_000
TRANSIENT = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_AFTER = 60.0
ATTEMPTS = 4
BACKOFF = 2.0
HOST_INTERVAL = 0.2
SDK_REPOSITORY = "scion-sdk"
Get = Callable[[str, str | None, bytes | None, bool, str | None], bytes | None]


class BudgetExceeded(RuntimeError):
    """The run would exceed the GitHub request budget."""


def retry_after(exc: urllib.error.HTTPError) -> float:
    """Seconds a rate-limited server asks the client to wait, capped at ``MAX_RETRY_AFTER``."""
    try:
        return min(float(exc.headers.get("Retry-After", 0)), MAX_RETRY_AFTER)
    except (TypeError, ValueError):
        return 0.0


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


class Pacer:
    """Spaces the requests of every worker to one host and makes all of them honour a wait the host asked for.

    A package index that answers 429 to one worker is asking the whole client to slow down, so the
    wait is held for the host and not slept by that one worker while the others keep sending.
    """

    def __init__(self, interval: float = HOST_INTERVAL) -> None:
        self.interval, self._not_before, self._lock = interval, 0.0, threading.Lock()

    def wait(self) -> None:
        """Block until this host may be asked again, and reserve the next slot."""
        with self._lock:
            now = time.monotonic()
            start = max(now, self._not_before)
            self._not_before = start + self.interval
        if start > now:
            time.sleep(start - now)

    def hold(self, seconds: float) -> None:
        """Make every worker wait at least ``seconds`` from now before the next request."""
        with self._lock:
            self._not_before = max(self._not_before, time.monotonic() + seconds)


PACERS: dict[str, Pacer] = defaultdict(Pacer)


class Client:
    """A GitHub and package-index client that counts every GitHub request."""

    def __init__(self, token: str | None, max_calls: int = MAX_CALLS, get: Get | None = None) -> None:
        self.token, self.max_calls, self.calls, self._get = token, max_calls, 0, get or self._http

    def github(self, url: str, body: bytes | None = None, raw: bool = False, method: str | None = None) -> bytes | None:
        if self.calls >= self.max_calls:
            raise BudgetExceeded(f"more than {self.max_calls} GitHub requests")
        self.calls += 1
        return self._get(url, self.token, body, raw, method)

    def index(self, url: str) -> bytes | None:
        return self._get(url, None, None, False, None)

    @staticmethod
    def _http(url: str, token: str | None, body: bytes | None, raw: bool, method: str | None) -> bytes | None:
        headers = {"User-Agent": "dependency-audit"}
        if token and "api.github.com" in url:
            headers["Authorization"] = f"Bearer {token}"
        if raw:
            headers["Accept"] = "application/vnd.github.raw"
        pacer = PACERS[urllib.parse.urlsplit(url).netloc]
        for attempt in range(ATTEMPTS):
            delay = BACKOFF * 2**attempt
            pacer.wait()
            try:
                request = urllib.request.Request(url, data=body, headers=headers, method=method)
                with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - https only
                    return response.read()
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return None
                if exc.code not in TRANSIENT or attempt == ATTEMPTS - 1:
                    raise
                delay = max(delay, retry_after(exc))
            except (urllib.error.URLError, TimeoutError):
                if attempt == ATTEMPTS - 1:
                    raise
            pacer.hold(delay)
        raise AssertionError("unreachable")


def repository_state(client: Client, owner: str, slugs: list[str]) -> dict[str, dict]:
    """Archived flag, default branch and lock presence of every slug, ``BATCH`` per GraphQL request."""
    state: dict[str, dict] = {}
    for start in range(0, len(slugs), BATCH):
        chunk = slugs[start : start + BATCH]
        fields = (
            "isArchived defaultBranchRef{name} "
            'uv:object(expression:"HEAD:uv.lock"){... on Blob{oid}} '
            'pnpm:object(expression:"HEAD:pnpm-lock.yaml"){... on Blob{oid}}'
        )
        query = (
            "query{"
            + " ".join(
                f"r{i}:repository(owner:{json.dumps(owner)},name:{json.dumps(slug)}){{{fields}}}"
                for i, slug in enumerate(chunk)
            )
            + "}"
        )
        body = json.dumps({"query": query}).encode()
        reply = json.loads(client.github("https://api.github.com/graphql", body) or b"{}")
        for i, slug in enumerate(chunk):
            node = (reply.get("data") or {}).get(f"r{i}")
            if node:
                state[slug] = {
                    "archived": bool(node["isArchived"]),
                    "branch": (node.get("defaultBranchRef") or {}).get("name"),
                    "uv": node.get("uv") is not None,
                    "pnpm": node.get("pnpm") is not None,
                }
    return state


def uv_versions(text: str) -> dict[str, set[str]]:
    """Package -> resolved versions of a ``uv.lock``; the project's own entry is skipped."""
    found: dict[str, set[str]] = defaultdict(set)
    for package in tomllib.loads(text).get("package", []):
        source = package.get("source", {})
        if "version" not in package or "virtual" in source or "editable" in source:
            continue
        found[normalize(package["name"])].add(package["version"])
    return found


def pnpm_versions(text: str) -> dict[str, set[str]]:
    """Package -> resolved versions of a ``pnpm-lock.yaml`` (lockfile v6 to v9 key forms)."""
    found: dict[str, set[str]] = defaultdict(set)
    for key in (yaml.safe_load(text) or {}).get("packages", {}):
        spec = str(key).lstrip("/").split("(")[0]
        name, _, version = spec.rpartition("@")
        if name and version:
            found[name].add(version)
    return found


def read_locks(client: Client, owner: str, state: dict[str, dict]) -> dict[str, dict[str, dict[str, set[str]]]]:
    """Ecosystem ('pypi' or 'npm') -> repository -> package -> versions, for the non-archived repositories."""
    locks: dict[str, dict[str, dict[str, set[str]]]] = {"pypi": {}, "npm": {}}
    for slug, info in sorted(state.items()):
        if info["archived"] or not info["branch"]:
            continue
        for key, ecosystem, filename, parse in (
            ("uv", "pypi", "uv.lock", uv_versions),
            ("pnpm", "npm", "pnpm-lock.yaml", pnpm_versions),
        ):
            if not info[key]:
                continue
            url = f"https://api.github.com/repos/{owner}/{slug}/contents/{filename}?ref={info['branch']}"
            text = client.github(url, raw=True)
            if text:
                locks[ecosystem][slug] = parse(text.decode("utf-8"))
    return locks


def newest(client: Client, ecosystem: str, name: str) -> str | None:
    """The newest release the index serves for a package; ``None`` when it has none."""
    if ecosystem == "pypi":
        body = client.index(f"https://pypi.org/pypi/{name}/json")
        return json.loads(body)["info"]["version"] if body else None
    body = client.index(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}/latest")
    return json.loads(body).get("version") if body else None


def _version(text: str) -> Version | None:
    try:
        return Version(text)
    except InvalidVersion:
        return None


def audit(
    locks: dict[str, dict[str, dict[str, set[str]]]], latest: Callable[[str, str], str | None]
) -> list[tuple[str, str, str, str, dict[str, list[str]]]]:
    """Rows of (code, ecosystem, package, newest, version -> repositories)."""
    rows = []
    for ecosystem, repositories in locks.items():
        resolved: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        for slug, packages in repositories.items():
            for name, versions in packages.items():
                for version in versions:
                    resolved[name][version].append(slug)
        for name in sorted(resolved):
            versions = dict(resolved[name])
            top = latest(ecosystem, name)
            if len(versions) > 1:
                rows.append(("DEP_VERSION_DIVERGED", ecosystem, name, top or "unknown", versions))
            parsed = _version(top) if top else None
            behind = {v: r for v, r in versions.items() if parsed and (_version(v) or parsed) < parsed}
            if behind:
                rows.append(("DEP_NOT_NEWEST", ecosystem, name, top or "", behind))
    return rows


def _requirement_name(requirement: str) -> str:
    match = re.match(r"\s*([A-Za-z0-9._-]+)", requirement)
    return normalize(match.group(1)) if match else ""


def stale_table(client: Client, owner: str) -> list[str]:
    """Differences between the gate table and scion-sdk's published pyproject."""
    from pipelines_hooks.core.sdk_extras import SDK_BASE, SDK_EXTRAS

    text = client.github(f"https://api.github.com/repos/{owner}/{SDK_REPOSITORY}/contents/pyproject.toml", raw=True)
    if not text:
        return [f"DEP_EXTRAS_STALE: {SDK_REPOSITORY} pyproject.toml is not readable"]
    project = tomllib.loads(text.decode("utf-8")).get("project", {})
    published: dict[str, str] = {}
    for extra, items in project.get("optional-dependencies", {}).items():
        for item in items:
            name = _requirement_name(item)
            if name != SDK_REPOSITORY:
                published.setdefault(name, extra)
    base = {_requirement_name(item) for item in project.get("dependencies", [])}
    base -= set(published)
    problems = [
        f"DEP_EXTRAS_STALE: `{name}` is in extra `{extra}` of {SDK_REPOSITORY}, not in the gate table"
        for name, extra in sorted(published.items())
        if SDK_EXTRAS.get(name) != extra
    ]
    problems += [
        f"DEP_EXTRAS_STALE: `{name}` is in the gate table, not in {SDK_REPOSITORY}"
        for name in sorted(set(SDK_EXTRAS) - set(published))
    ]
    problems += [
        f"DEP_EXTRAS_STALE: `{name}` is a base dependency of {SDK_REPOSITORY}, not in the gate table"
        for name in sorted(base - SDK_BASE - {"medulla", "mcp-types", "httpx2"})
    ]
    return problems


def _cell(repositories: dict[str, list[str]], *, compact: bool) -> str:
    parts = []
    for version in sorted(repositories, key=lambda v: _version(v) or Version("0")):
        slugs = sorted(repositories[version])
        parts.append(f"`{version}` ({len(slugs)})" if compact else f"`{version}`: {', '.join(slugs)}")
    return "; ".join(parts)


def render(rows: list, stale: list[str], scanned: int, calls: int) -> str:
    """The issue body: counts, then one table per code; repository lists shrink to counts to fit."""
    for compact in (False, True):
        out = [
            f"{scanned} non-archived repositories read; {calls} GitHub requests.",
            "",
            "Policy: one version per package across the ecosystem, always the newest release. A consumer that "
            "cannot take it is ported; only a hard incompatibility, recorded in the consumer's `research.md` with "
            "the upstream issue link, is an exception (`reference/dependency-policy.md`).",
            "",
        ]
        for code in ("DEP_VERSION_DIVERGED", "DEP_NOT_NEWEST"):
            subset = [r for r in rows if r[0] == code]
            out += [f"## {code} ({len(subset)})", "", "| Package | Newest | Resolved (repositories) |", "|---|---|---|"]
            out += [f"| `{r[2]}` ({r[1]}) | `{r[3]}` | {_cell(r[4], compact=compact)} |" for r in subset]
            out.append("")
        out += [f"## DEP_EXTRAS_STALE ({len(stale)})", "", *(f"- {line}" for line in stale), ""]
        body = "\n".join(out)
        if len(body) <= BODY_LIMIT:
            return body
    return body[: BODY_LIMIT - 40] + "\n\n(truncated: see the run log)"


def upsert_issue(client: Client, owner: str, repository: str, body: str) -> str:
    """Update the one open tracking issue, or open it; two requests at most."""
    base = f"https://api.github.com/repos/{owner}/{repository}/issues"
    found = json.loads(client.github(f"{base}?state=open&labels={LABEL}&per_page=1") or b"[]")
    payload = json.dumps({"title": TITLE, "body": body} if found else {"title": TITLE, "body": body, "labels": [LABEL]})
    if found:
        url = f"{base}/{found[0]['number']}"
        client.github(url, payload.encode(), method="PATCH")
        return found[0]["html_url"]
    created = json.loads(client.github(base, payload.encode()) or b"{}")
    return created.get("html_url", "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    parser.add_argument("--issue", action="store_true", help="open or update the tracking issue")
    parser.add_argument("--repository", default="pipelines", help="repository that holds the tracking issue")
    parser.add_argument("--check", action="store_true", help="exit 1 when any finding exists")
    args = parser.parse_args(argv)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    owner = registry["owner"]
    client = Client(os.environ.get("GITHUB_TOKEN"))
    state = repository_state(client, owner, [entry["slug"] for entry in registry["repositories"]])
    locks = read_locks(client, owner, state)
    names = sorted({(eco, name) for eco, repos in locks.items() for pkgs in repos.values() for name in pkgs})
    with ThreadPoolExecutor(max_workers=4) as pool:
        latest = dict(zip(names, pool.map(lambda key: newest(client, *key), names), strict=True))
    rows = audit(locks, lambda eco, name: latest.get((eco, name)))
    stale = stale_table(client, owner)
    scanned = len({slug for repos in locks.values() for slug in repos})
    body = render(rows, stale, scanned, client.calls)
    print(body)
    if args.issue:
        print(f"issue: {upsert_issue(client, owner, args.repository, body)}")
    return 1 if args.check and (rows or stale) else 0


if __name__ == "__main__":
    sys.exit(main())
