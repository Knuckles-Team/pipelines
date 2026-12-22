"""Plan and create the tag of a green version bump on main (PIPE-RELEASE-R018.3, R018.6).

``python3 -I release_autotag.py --root . --repository OWNER/NAME --sha SHA`` runs in the
connector pipeline after the full main suite passed on ``SHA`` and refuses a ``SHA`` with a failed or cancelled check. It reads ``[project].version``
and plans the tag ``v<version>`` for ``SHA``, unless the version is not ``MAJOR.MINOR.PATCH``,
the tag exists on another commit or the package index serves the version. A new version that is
not higher than every released tag and index version is refused (PIPE-RELEASE-R018.5). It writes ``tag=<tag or empty>`` to
``$GITHUB_OUTPUT`` and creates nothing. Every skip is a notice and exit 0; a refusal and an unreadable API or index exit 1.
With ``--create TAG`` it creates that annotated tag on ``SHA`` through the API. The publish job calls
it after every check of the built files. A tag that already stands on ``SHA`` is the tag of an earlier
attempt and is accepted; anything else that prevents the tag exits 1, so nothing is published without it.
With ``--gated`` it only answers whether the full gates already passed on the content of ``SHA``, as
``gated=true|false`` (PIPE-RELEASE-R018.4); the pipeline runs them itself on ``false``.
A read or write refused for its rate limit is repeated after the wait the answer names, for at
most ``RETRY_BUDGET`` seconds in one run.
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
from pathlib import Path

API = "https://api.github.com"
PYPI = "https://pypi.org/pypi"
RELEASE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class AlreadyExists(Exception):
    """The tag ref was created by someone else between the check and the write."""


def _key(version: str) -> tuple[int, int, int] | None:
    match = RELEASE.match(version)
    return None if match is None else (int(match[1]), int(match[2]), int(match[3]))


def newest_release(tags: set[str], published: set[str]) -> str | None:
    """The newest MAJOR.MINOR.PATCH among the v* tags and the index versions."""
    versions = {tag.removeprefix("v") for tag in tags if tag.startswith("v")} | published
    keyed = [(key, version) for version in versions if (key := _key(version)) is not None]
    return max(keyed)[1] if keyed else None


class Refused(Exception):
    """The version is new but not higher than a release already out (PIPE-RELEASE-R018.5)."""


def decide(version: str, tags: set[str], published: set[str]) -> tuple[str | None, str]:
    """(tag to create or None, reason); raises ``Refused`` for a version below a release."""
    if _key(version) is None:
        return None, f"version {version!r} is not MAJOR.MINOR.PATCH; nothing to tag"
    tag = f"v{version}"
    if tag in tags:
        return None, f"tag {tag} already exists"
    if version in published:
        return None, f"the package index already serves {version}"
    newest = newest_release(tags, published)
    if newest is not None and _key(version) <= _key(newest):
        raise Refused(
            f"refusing {version}: not higher than the released {newest}; bump main past it (VERSION_BELOW_RELEASED)"
        )
    return tag, f"{version} is new and green"


def _request(url: str, token: str | None = None, data: dict | None = None) -> bytes:
    headers = {"User-Agent": "release-autotag", "Accept": "application/vnd.github+json"}
    if token and url.startswith(API):
        headers["Authorization"] = f"Bearer {token}"
    body = None if data is None else json.dumps(data).encode()
    request = urllib.request.Request(url, data=body, headers=headers, method="GET" if data is None else "POST")
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - https only
        return response.read()


#: Seconds one run may wait for rate limits; the job has 10 minutes for everything.
RETRY_BUDGET = 300
#: The wait when a rate-limit answer names none.
DEFAULT_WAIT = 60


def rate_limit_wait(error: urllib.error.HTTPError, now: float) -> int | None:
    """Seconds to wait before repeating a rate-limited request, or None for any other error."""
    headers = error.headers or {}
    exhausted = headers.get("X-RateLimit-Remaining") == "0"
    after = headers.get("Retry-After", "")
    limited = error.code == 429 or (
        error.code == 403 and (exhausted or bool(after) or "rate limit" in f"{error.reason} {_body(error)}".lower())
    )
    if not limited:
        return None
    if after.isdecimal():
        return max(1, int(after))
    reset = headers.get("X-RateLimit-Reset", "")
    if exhausted and reset.isdecimal():
        return max(1, int(reset) - int(now) + 1)
    return DEFAULT_WAIT


def _body(error: urllib.error.HTTPError) -> str:
    return error.read().decode("utf-8", "replace") if error.fp else ""


class PatientRequest:
    """``send``, repeated after a rate limit until the waits of this run would exceed the budget."""

    def __init__(self, send=_request, sleep=time.sleep, clock=time.time, budget: int = RETRY_BUDGET) -> None:
        self.send, self.sleep, self.clock, self.budget = send, sleep, clock, budget

    def __call__(self, url: str, token: str | None = None, data: dict | None = None) -> bytes:
        while True:
            try:
                return self.send(url, token, data)
            except urllib.error.HTTPError as error:
                wait = rate_limit_wait(error, self.clock())
                if wait is None:
                    raise
                if wait > self.budget:
                    print(f"::error::rate limit: the answer asks for {wait} s and {self.budget} s of waiting are left")
                    raise
            print(f"::notice::rate limit: repeating the request in {wait} s")
            self.budget -= wait
            self.sleep(wait)


def remote_tags(repository: str, token: str, request=_request) -> dict[str, dict]:
    """Each ``v*`` tag with the git object its ref names."""
    try:
        refs = json.loads(request(f"{API}/repos/{repository}/git/matching-refs/tags/v", token))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise
    return {ref["ref"].removeprefix("refs/tags/"): ref["object"] for ref in refs}


def tag_commit(repository: str, target: dict, token: str, request=_request) -> str:
    """The commit a tag ref names, through its annotated tag object when it has one."""
    if target["type"] == "tag":
        target = json.loads(request(f"{API}/repos/{repository}/git/tags/{target['sha']}", token))["object"]
    return target["sha"]


def index_versions(name: str, request=_request) -> set[str]:
    normalized = re.sub(r"[-_.]+", "-", name).lower()
    try:
        return set(json.loads(request(f"{PYPI}/{normalized}/json"))["releases"])
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return set()
        raise


BAD_CONCLUSIONS = {"failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale"}


def check_runs(repository: str, sha: str, token: str, request=_request) -> list[dict]:
    """Every check run of ``sha`` (PIPE-RELEASE-R018.4).

    The job token needs no ``checks: read``: connector repositories are public, and a public
    check run is readable with any token. The token gives the job its own rate limit instead of
    the one that every anonymous job behind the runner's address shares. Any read error propagates,
    and an answer without every check run is an error, so a commit whose checks cannot be read is
    never tagged. This job is itself a check run of ``sha``, so an empty list is never complete.
    """
    runs: list[dict] = []
    page = 1
    while True:
        url = f"{API}/repos/{repository}/commits/{sha}/check-runs?per_page=100&page={page}"
        body = json.loads(request(url, token))
        found, total = body["check_runs"], body["total_count"]
        runs += found
        if len(found) < 100:
            break
        page += 1
    if not runs or len(runs) < total:
        raise ValueError(f"read {len(runs)} of {total} check runs of {sha}; the commit is not tagged")
    return runs


def failed_checks(repository: str, sha: str, token: str, request=_request) -> list[str]:
    """Names of the completed check runs of ``sha`` that did not succeed (PIPE-RELEASE-R018.4)."""
    runs = check_runs(repository, sha, token, request)
    return sorted(
        {r["name"] for r in runs if r.get("status") == "completed" and r.get("conclusion") in BAD_CONCLUSIONS}
    )


#: The check of the full gates: job ``gates`` of gates_pipeline.yml, called by job ``gates`` of connector_pr_pipeline.yml.
GATES = "gates / gates"


def _passed(runs: list[dict], suffix: str) -> bool:
    """Whether a check with this name exists and every run of it succeeded."""
    ends = [r.get("conclusion") for r in runs if f" / {r['name']}".endswith(f" / {suffix}")]
    return bool(ends) and set(ends) == {"success"}


def _changes_version_file(repository: str, number: int, token: str, request=_request) -> bool:
    page = 1
    while True:
        files = json.loads(request(f"{API}/repos/{repository}/pulls/{number}/files?per_page=100&page={page}", token))
        if any(entry["filename"] == "pyproject.toml" for entry in files):
            return True
        if len(files) < 100:
            return False
        page += 1


def gated(repository: str, sha: str, token: str, request=_request) -> bool:
    """Whether the full gates passed on the content of ``sha`` (PIPE-RELEASE-R018.4).

    Either this pipeline ran them on ``sha`` itself, or they passed on the head of a merged pull request
    whose files are the files of ``sha``. The pull request must change ``pyproject.toml``: the gates look at
    what a pull request changes, so a later one says nothing about a version that was pushed past them.
    Any read error propagates, so an unreadable answer never counts as passed.
    """
    if _passed(check_runs(repository, sha, token, request), f"release-gates / {GATES}"):
        print(f"::notice::the full gates passed on {sha}")
        return True

    def tree(commit: str) -> str:
        return json.loads(request(f"{API}/repos/{repository}/git/commits/{commit}", token))["tree"]["sha"]

    for pull in json.loads(request(f"{API}/repos/{repository}/commits/{sha}/pulls?per_page=100", token)):
        head = pull["head"]["sha"]
        if (
            pull["merged_at"]
            and tree(head) == tree(sha)
            and _changes_version_file(repository, pull["number"], token, request)
            and _passed(check_runs(repository, head, token, request), GATES)
        ):
            print(f"::notice::the full gates passed on pull request {pull['number']}, which has the files of {sha}")
            return True
    print(f"::notice::no green full gates for the files of {sha}; this run runs them before it publishes")
    return False


def create_tag(repository: str, tag: str, sha: str, token: str, request=_request) -> None:
    """Annotated tag object, then its ref; a ref that already exists raises AlreadyExists."""
    obj = json.loads(
        request(
            f"{API}/repos/{repository}/git/tags",
            token,
            {"tag": tag, "message": f"Release {tag}", "object": sha, "type": "commit"},
        )
    )
    try:
        request(f"{API}/repos/{repository}/git/refs", token, {"ref": f"refs/tags/{tag}", "sha": obj["sha"]})
    except urllib.error.HTTPError as error:
        if error.code == 422:
            raise AlreadyExists(tag) from error
        raise


def run(root: Path, repository: str, sha: str, token: str, request=None, create: str = "") -> str:
    """The planned (or, with ``create``, the now existing) tag of ``sha``, or '' with the reason printed; ``Refused`` below a release."""
    request = request or PatientRequest()
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    if "name" not in project or not isinstance(project.get("version"), str):
        print("::notice::no static [project] name and version; nothing to tag")
        return ""
    # The planned tag names the version of the checked files; the checkout may still hold another one.
    version = create.removeprefix("v") if create else project["version"]
    tags = remote_tags(repository, token, request)
    standing = tags.get(f"v{version}")
    if standing is not None and tag_commit(repository, standing, token, request) == sha:
        print(f"::notice::tag v{version} already stands on {sha}; this run continues its release")
        return f"v{version}"
    published = index_versions(project["name"], request)
    tag, reason = decide(version, set(tags), published)
    if tag is None:
        stranded = standing is not None and version not in published
        print(
            f"::warning::{reason} on another commit, and the index does not serve it"
            if stranded
            else f"::notice::{reason}"
        )
        return ""
    bad = failed_checks(repository, sha, token, request)
    if bad:
        print(f"::notice::{sha} has a failed or cancelled check ({', '.join(bad)}); {tag} is not tagged")
        return ""
    if not create:
        print(f"::notice::{tag} is planned for {sha}; it is created once the built files pass every check")
        return tag
    try:
        create_tag(repository, tag, sha, token, request)
    except AlreadyExists:
        print(f"::notice::tag {tag} was created concurrently; nothing to publish here")
        return ""
    print(f"::notice::tagged {tag} on {sha}; this run publishes it")
    return tag


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--repository", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--create", default="", metavar="TAG", help="create this planned tag; empty only plans")
    parser.add_argument("--gated", action="store_true", help="only answer whether the full gates passed on --sha")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", args.sha):
        print("::error::--sha must be a full commit SHA")
        return 1
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        print("::error::GH_TOKEN is required to read and create tags")
        return 1
    output = os.environ.get("GITHUB_OUTPUT")
    if args.gated:
        answer = str(gated(args.repository, args.sha, token, PatientRequest())).lower()
        if output:
            with open(output, "a", encoding="utf-8") as handle:
                handle.write(f"gated={answer}\n")
        return 0
    code = 0
    try:
        tag = run(args.root, args.repository, args.sha, token, create=args.create)
    except Refused as refusal:
        print(f"::error::{refusal}")
        tag, code = "", 1
    if args.create and tag != args.create:
        print(f"::error::{args.create} is not on {args.sha}; nothing is published")
        code = 1
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"tag={tag}\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
