"""Wait until PyPI serves one exact version through both the JSON API and the simple index (PIPE-RELEASE-R012.3).

An install right after an upload can fail with a resolver error because the simple index, which pip and uv
read, lags the JSON API. This waits on that condition and fails with "index not updated" naming which of the
two still lacks the version, instead of letting the install report a resolver error.

Usage: wait_for_pypi_version.py <package> <version> [--timeout SECONDS] [--interval SECONDS]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable

Get = Callable[[str, dict[str, str]], str]
Clock = Callable[[], float]


def http_get(url: str, headers: dict[str, str]) -> str:
    """One GET; a missing page is an empty string, any other failure propagates."""
    request = urllib.request.Request(url, headers={"User-Agent": "pipelines-wait-for-pypi", **headers})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed https host
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return ""
        raise


def missing_from(package: str, version: str, get: Get, base: str = "https://pypi.org") -> list[str]:
    """The indexes that do not yet list this exact version: any of ``json`` and ``simple``."""
    missing: list[str] = []
    if not get(f"{base}/pypi/{package}/{version}/json", {}):
        missing.append("json")
    simple = get(f"{base}/simple/{package}/", {"Accept": "application/vnd.pypi.simple.v1+json"})
    files = [f.get("filename", "") for f in json.loads(simple).get("files", [])] if simple else []
    if not any(version_in(name, version) for name in files):
        missing.append("simple")
    return missing


def version_in(filename: str, version: str) -> bool:
    """True when a wheel or sdist file name carries exactly this version."""
    stem = filename[:-7] if filename.endswith(".tar.gz") else filename
    parts = stem.split("-")
    return len(parts) >= 2 and parts[1] == version


def wait(
    package: str,
    version: str,
    timeout: float,
    interval: float,
    get: Get = http_get,
    sleep: Callable[[float], None] = time.sleep,
    clock: Clock = time.monotonic,
) -> list[str]:
    """Poll until both indexes list the version; return the indexes still missing at the deadline (empty on success)."""
    deadline = clock() + timeout
    while True:
        missing = missing_from(package, version, get)
        if not missing or clock() >= deadline:
            return missing
        sleep(interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package")
    parser.add_argument("version")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--interval", type=float, default=15.0)
    args = parser.parse_args(argv)
    version = args.version.removeprefix("v")  # a release tag name is accepted as is
    missing = wait(args.package, version, args.timeout, args.interval)
    if missing:
        print(
            f"::error::index not updated: {args.package}=={version} is not yet listed by the PyPI "
            f"{' and '.join(missing)} index after {args.timeout:.0f}s; this is index lag, not a resolver error",
            file=sys.stderr,
        )
        return 1
    print(f"PyPI lists {args.package}=={version} in the JSON API and the simple index")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
