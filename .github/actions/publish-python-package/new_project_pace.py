"""Refuse the first release of a new project while the account's limit for new projects is used up (PIPE-RELEASE-R018.8).

Usage: new_project_pace.py

The package index answers ``429 Too many new projects created`` above a limit it does not document. The limit in
force is ``LIMIT`` new projects in ``WINDOW`` per account (https://github.com/pypi/warehouse/issues/20665). The count
is read from the index and covers every project of the account, whichever run or repository created it. A refusal
names the time from which the release can be repeated. It runs before the tag, so it costs no version number. A
project the index already serves is not new and passes at once. The project name is read from ``pyproject.toml``
in the working directory; the account is the owner of ``REFERENCE_PROJECT``, which the same account publishes.
"""

from __future__ import annotations

import importlib.util
import sys
import tomllib
import xmlrpc.client
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

_READER = Path(__file__).resolve().parents[1] / "verify-release-version" / "pypi_index.py"
_spec = importlib.util.spec_from_file_location("pypi_index", _READER)
pypi_index = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pypi_index)

INDEX = "https://pypi.org/pypi"
LIMIT = 4
WINDOW = timedelta(hours=24)
REFERENCE_PROJECT = "scion-sdk"


def document(name: str) -> dict | None:
    """The index document of one project; None when the index has no such project."""
    return pypi_index.read(name, timeout=60)


def owned(user: str) -> set[str]:
    """Every project one account may publish to."""
    with xmlrpc.client.ServerProxy(INDEX) as index:
        rows = index.user_packages(user)
    if not isinstance(rows, list):
        raise ValueError("the index answered no list of projects")
    names = set()
    for row in rows:
        if not (isinstance(row, (list, tuple)) and len(row) == 2 and isinstance(row[1], str)):
            raise ValueError("the index answered a project in an unknown form")
        names.add(row[1])
    return names


def created(found: dict | None, now: datetime) -> datetime | None:
    """The first upload of a project; ``now`` when the index lists it but does not serve it yet."""
    if found is None:
        return now
    times = [item["upload_time_iso_8601"] for files in found["releases"].values() for item in files]
    return min(map(datetime.fromisoformat, times)) if times else None


def next_time(creations: list[datetime], now: datetime) -> datetime | None:
    """When the account may create a project again; None when it may now."""
    recent = sorted(moment for moment in creations if moment > now - WINDOW)
    return recent[-LIMIT] + WINDOW if len(recent) >= LIMIT else None


def check(
    name: str,
    now: datetime,
    read: Callable[[str], dict | None] = document,
    projects: Callable[[str], set[str]] = owned,
) -> datetime | None:
    """The time from which ``name`` can be released, or None when it can be released now."""
    if read(name) is not None:
        return None
    reference = read(REFERENCE_PROJECT)
    owners = {role["user"] for role in ((reference or {}).get("ownership") or {}).get("roles", [])}
    if not owners:
        raise ValueError(f"the index names no owner of {REFERENCE_PROJECT}")
    names = sorted(set().union(*map(projects, sorted(owners))))
    if not names:
        raise ValueError("the index lists no project of the account")
    with ThreadPoolExecutor(8) as pool:
        moments = [created(found, now) for found in pool.map(read, names)]
    return next_time([moment for moment in moments if moment is not None], now)


def main() -> int:
    name = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]["name"]
    try:
        until = check(name, datetime.now(UTC))
    except xmlrpc.client.Error as error:
        # The text of a fault can repeat the request, which names the account.
        print(f"::error::cannot count the new projects of the account: {type(error).__name__}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError) as error:
        print(f"::error::cannot count the new projects of the account: {error}", file=sys.stderr)
        return 1
    if until is not None:
        print(
            f"::error::{name} would be a new project, and the account created {LIMIT} in the last 24 hours. "
            f"Re-run the failed jobs of this run after {until:%Y-%m-%d %H:%M} UTC; nothing was uploaded or tagged "
            "by this attempt.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
