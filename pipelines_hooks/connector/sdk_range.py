"""``pipelines-connector sdk-range``: the SDK a published connector release really takes.

An SDK rebuild installs the published wheel, and the wheel states the SDK versions it
accepts. A new SDK outside that range never reaches the image, so an image tagged with it
would name an SDK it does not hold (PIPE-RELEASE-R001.14).
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from collections.abc import Iterable, Sequence
from typing import Any

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

from pipelines_hooks.core.distributions import SDK, distribution, normalized
from pipelines_hooks.core.errors import CannotRun

#: The extras a connector image installs.
IMAGE_EXTRAS = ("", "mcp", "agent")


def accepted_range(requires_dist: Iterable[str]) -> SpecifierSet:
    """The SDK versions every requirement of an image install accepts together."""
    found: list[SpecifierSet] = []
    for text in requires_dist:
        requirement = Requirement(text)
        if normalized(requirement.name) != distribution(SDK):
            continue
        marker = requirement.marker
        if marker is None or any(marker.evaluate({"extra": extra}) for extra in IMAGE_EXTRAS):
            found.append(requirement.specifier)
    if not found:
        raise CannotRun(f"the release does not require {distribution(SDK)}")
    joined = SpecifierSet()
    for specifier in found:
        joined &= specifier
    return joined


def newest_accepted(accepted: SpecifierSet, published: Iterable[str]) -> str:
    """The newest published final SDK version in the range; empty when there is none."""
    versions = []
    for text in published:
        try:
            versions.append(Version(text))
        except InvalidVersion:
            continue
    fitting = [version for version in versions if not version.is_prerelease and version in accepted]
    return str(max(fitting)) if fitting else ""


def _index(path: str) -> dict[str, Any]:
    with urllib.request.urlopen(f"https://pypi.org/pypi/{path}/json", timeout=60) as answer:
        document: dict[str, Any] = json.load(answer)
    return document


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipelines-connector sdk-range", description=__doc__)
    parser.add_argument("--name", required=True, help="distribution name of the connector")
    parser.add_argument("--version", required=True, help="published release of the connector")
    parser.add_argument("--sdk", required=True, help="SDK version the rebuild was asked for")
    args = parser.parse_args(argv)
    accepted = accepted_range(_index(f"{args.name}/{args.version}")["info"]["requires_dist"] or [])
    if Version(args.sdk) in accepted:
        print("accepted")
        return 0
    newest = newest_accepted(accepted, _index(distribution(SDK))["releases"])
    print(f"{args.name} {args.version} accepts {distribution(SDK)} {accepted} (newest: {newest or 'none'})")
    return 0
