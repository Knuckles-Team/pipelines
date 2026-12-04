"""Three result stores and the trust rule (PIPE-GATES-R110.3).

``local`` is a directory of the repository's git common dir, shared by every worktree. ``ci`` is the directory
the CI cache restores and saves. ``engine`` is read only: the verdict records the CI token publishes. A record
is used only when its producer is the tier's producer, so CI never believes a developer's machine and a
developer's machine never writes what CI trusts.
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

from pipelines_hooks.cli_env import in_ci
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text
from pipelines_hooks.results.model import SCHEMA, CheckKey, CheckResult
from pipelines_hooks.verdict_publish import post_operation, target_from_environment

CI_DIRECTORY = ".pipelines-results"
LOCAL_DIRECTORY = "pipelines-results"
#: The stat-keyed memo of file digests, in the local directory.
DIGEST_MEMO = ".digests.json"
#: The served operation that answers a verdict lookup by gate id and input digest (PIPE-GATES-R004.1 records).
ENGINE_LOOKUP_OPERATION = "source.gate_verdict_lookup"
PRODUCER = {"local": "local", "ci": "ci", "engine": "ci"}
READABLE = {"local": ("local", "ci", "engine"), "ci": ("ci", "engine")}


class ResultStore(Protocol):
    """One tier: read a result by check and key, and record one."""

    tier: str

    def get(self, check: str, key: CheckKey) -> CheckResult | None: ...

    def put(self, result: CheckResult) -> bool: ...


def now_utc() -> datetime:
    return datetime.now(UTC)


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def trusted(result: CheckResult, tier: str, mode: str, now: datetime, *, key: CheckKey, max_age_days: int) -> bool:
    """Whether ``result`` may satisfy a check in ``mode``: right tier, producer, outcome, schema, key and age."""
    if tier not in READABLE[mode] or result.outcome != "pass" or result.schema != SCHEMA:
        return False
    if result.producer != PRODUCER[tier] or result.key != key.digest or result.check != key.check:
        return False
    try:
        created = datetime.strptime(result.created_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        return False
    return created <= now + timedelta(minutes=5) and now - created < timedelta(days=max_age_days)


def _name(check: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", check)


class DirectoryStore:
    """Content addressed records ``<directory>/<check>/<key>.json``; a record is written once, atomically."""

    tier = "local"

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def _path(self, check: str, key_hex: str) -> Path:
        return self._directory / _name(check) / f"{key_hex}.json"

    def get(self, check: str, key: CheckKey) -> CheckResult | None:
        try:
            return CheckResult.from_json(json.loads(self._path(check, key.hex).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None

    def put(self, result: CheckResult) -> bool:
        target = self._path(result.check, result.key.removeprefix("sha256:"))
        target.parent.mkdir(parents=True, exist_ok=True)
        scratch = target.with_name(f".{target.name}.{os.getpid()}.{uuid.uuid4().hex}")
        scratch.write_text(json.dumps(result.to_json(), sort_keys=True), encoding="utf-8")
        os.replace(scratch, target)
        return True


def local_directory(root: Path) -> Path:
    """``<git common dir>/pipelines-results``: shared by every worktree of the repository."""
    common = Path(git_text(root, ("rev-parse", "--git-common-dir")).strip())
    return (common if common.is_absolute() else root / common) / LOCAL_DIRECTORY


class LocalStore(DirectoryStore):
    tier = "local"

    def __init__(self, root: Path) -> None:
        super().__init__(local_directory(root))


class CiStore(DirectoryStore):
    """The directory CI restores and saves; only a CI job writes it."""

    tier = "ci"

    def __init__(self, root: Path) -> None:
        super().__init__(root / CI_DIRECTORY)
        self._root = root

    def put(self, result: CheckResult) -> bool:
        if not in_ci():
            print(f"RESULT_UNTRUSTED: {result.check}: nothing outside CI writes the ci store", file=sys.stderr)
            return False
        self._directory.mkdir(parents=True, exist_ok=True)
        ignore = self._directory / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")
        return super().put(result)


class EngineStore:
    """Read only: the verdicts the CI token published, found by gate id and input digest."""

    tier = "engine"

    def get(self, check: str, key: CheckKey) -> CheckResult | None:
        target = target_from_environment()
        if target is None:
            return None
        try:
            found = post_operation(
                target.endpoint, target.token, ENGINE_LOOKUP_OPERATION, {"gate_id": check, "input_digest": key.digest}
            )
        except OSError:
            return None
        if not isinstance(found, dict) or found.get("verdict") != "pass":
            return None
        return CheckResult(
            check=check,
            key=key.digest,
            outcome="pass",
            producer="ci",
            duration_s=float(found.get("duration_ms", 0)) / 1000,
            created_at=str(found.get("created_at", "")),
        )

    def put(self, result: CheckResult) -> bool:
        return False


def readable_stores(mode: str, root: Path) -> list[ResultStore]:
    """The tiers ``mode`` reads, in trust order; the local tier is never among them in CI."""
    if mode not in READABLE:
        raise CannotRun(f"unknown result mode {mode!r}; the modes are local and ci")
    built: dict[str, ResultStore] = {"ci": CiStore(root), "engine": EngineStore()}
    if mode == "local":
        built["local"] = LocalStore(root)
    return [built[tier] for tier in READABLE[mode]]


def writable_store(mode: str, root: Path) -> ResultStore:
    """The one tier ``mode`` may write: ``ci`` in CI, ``local`` anywhere else."""
    return CiStore(root) if mode == "ci" else LocalStore(root)


def lookup(stores: list[ResultStore], mode: str, key: CheckKey, max_age_days: int) -> tuple[CheckResult, str] | None:
    """The first trusted green result of the tiers, with its tier; an untrusted record is logged and skipped."""
    for store in stores:
        found = store.get(key.check, key)
        if found is None:
            continue
        if trusted(found, store.tier, mode, now_utc(), key=key, max_age_days=max_age_days):
            return found, store.tier
        print(f"RESULT_UNTRUSTED: {key.check} key={key.short} tier={store.tier}", file=sys.stderr)
    return None
