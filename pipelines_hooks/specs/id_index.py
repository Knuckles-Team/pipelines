"""spec-id-index: write the cross-repo spec row ID index that plan-conformance resolves foreign IDs against.

The index is JSON ``{"repos": {"<repo>": ["<row ID>", ...]}}``: every row ID that a
``specs/*/requirements.md`` of each organization repository defines on its default branch. It is read
from the GitHub API (``GITHUB_TOKEN`` raises the rate limit) and is the same data the architecture
explorer reads. Refresh it by re-running ``pipelines-hook spec-id-index --out <path>``; CI does this
before the spec gates whenever a plan changes. A 5xx answer and a rate-limit answer are transient:
every request retries them with bounded exponential backoff. The build also records each finished
repository in ``<out>.checkpoint``, so a rerun skips them and a finished build removes the file.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.settings import setting
from pipelines_hooks.specs.ids import ROW_RE

OWNER = "Knuckles-Team"
API = "https://api.github.com"
CHECKPOINT_SUFFIX = ".checkpoint"
#: The attempts per request are bounded, and the delay doubles after every failed attempt.
ATTEMPTS = 4
BASE_DELAY = 1.0
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


def _pause(seconds: float) -> None:
    """The wait between two attempts of one request; a test injects a recorder instead of sleeping."""
    time.sleep(seconds)


def _retryable(exc: urllib.error.HTTPError) -> bool:
    """A 5xx answer, a 429 and a rate-limited 403 are transient; every other status is final."""
    if exc.code in RETRY_STATUSES:
        return True
    return exc.code == 403 and exc.headers.get("X-RateLimit-Remaining") == "0"


def _get(url: str, token: str, accept: str = "application/vnd.github+json") -> bytes:
    attempt = 0
    while True:
        attempt += 1
        req = urllib.request.Request(url, headers={"User-Agent": "spec-id-index", "Accept": accept})  # noqa: S310 - fixed https host
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
                return resp.read()
        except urllib.error.HTTPError as exc:
            if attempt >= ATTEMPTS or not _retryable(exc):
                raise
            _pause(BASE_DELAY * 2 ** (attempt - 1))


def _repos(token: str) -> dict[str, str]:
    """Non-archived organization repositories, the ``.github`` front-door repository included -> default branch."""
    found: dict[str, str] = {}
    page = 1
    while True:
        batch = json.loads(_get(f"{API}/orgs/{OWNER}/repos?per_page=100&page={page}", token))
        found.update({r["name"]: r["default_branch"] for r in batch if not r.get("archived")})
        if len(batch) < 100:
            return found
        page += 1


def _read(name: str, branch: str, path: str, token: str) -> str:
    """A file's text: raw content first (no API quota), the contents API for a repository raw cannot see."""
    try:
        return _get(f"https://raw.githubusercontent.com/{OWNER}/{name}/{branch}/{path}", "").decode(errors="replace")
    except urllib.error.HTTPError:
        raw = _get(f"{API}/repos/{OWNER}/{name}/contents/{path}?ref={branch}", token, "application/vnd.github.raw")
        return raw.decode(errors="replace")


def _repo_ids(name: str, branch: str, token: str) -> list[str]:
    try:
        tree = json.loads(_get(f"{API}/repos/{OWNER}/{name}/git/trees/{branch}?recursive=1", token))
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 409):  # an empty repository or one the token cannot read holds no readable specs
            return []
        raise
    paths = [e["path"] for e in tree.get("tree", []) if e.get("type") == "blob" and e["path"].startswith("specs/")]
    ids: set[str] = set()
    for path in paths:
        parts = path.split("/")
        if len(parts) == 3 and parts[2] == "requirements.md" and not parts[1].startswith("_"):
            text = _read(name, branch, path, token)
            ids.update(m.group(1) for m in map(ROW_RE.match, text.splitlines()) if m)
    return sorted(ids)


def _load_checkpoint(checkpoint: Path | None) -> dict[str, list[str]]:
    """The repositories a previous run of this build finished; empty when no checkpoint exists."""
    if checkpoint is None or not checkpoint.exists():
        return {}
    return json.loads(checkpoint.read_text(encoding="utf-8"))["repos"]


def _save_checkpoint(checkpoint: Path | None, done: dict[str, list[str]]) -> None:
    if checkpoint is not None:
        checkpoint.write_text(json.dumps({"repos": done}, sort_keys=True) + "\n", encoding="utf-8")


def build_index(token: str, *, checkpoint: Path | None = None) -> dict[str, list[str]]:
    """Every repository's row IDs; repositories without specs are left out.

    ``checkpoint`` records each finished repository, so a rerun skips the repositories it holds and a
    finished build removes it. A repository the organization no longer lists is not carried over.
    """
    out: dict[str, list[str]] = {}
    try:
        done = _load_checkpoint(checkpoint)
        repos = _repos(token)
        out = {name: ids for name, ids in done.items() if name in repos}
        for name, branch in sorted(repos.items()):
            if name in out:
                continue
            out[name] = _repo_ids(name, branch, token)
            _save_checkpoint(checkpoint, out)
        if checkpoint is not None:
            checkpoint.unlink(missing_ok=True)
    except (OSError, ValueError, KeyError) as exc:
        raise CannotRun(f"cannot read the organization's specs from GitHub: {exc}") from exc
    return {name: ids for name, ids in out.items() if ids}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="spec-id-index", description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    index = build_index(setting("GITHUB_TOKEN"), checkpoint=args.out.with_name(args.out.name + CHECKPOINT_SUFFIX))
    args.out.write_text(json.dumps({"repos": index}, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    print(f"spec-id-index: wrote {sum(map(len, index.values()))} IDs of {len(index)} repositories to {args.out}")
    return 0
