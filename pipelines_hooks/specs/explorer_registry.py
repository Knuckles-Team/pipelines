"""The architecture explorer registry, read from the pipelines checkout or from ``main`` (PIPE-PAGES-R063.2).

The ``Part:`` gate of the spec standard needs the registry's top-level part of each repository. In the
pipelines repository the working-tree registry is used; elsewhere the public file on ``main`` is read
without authentication.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

OWNER = "Knuckles-Team"
EXPLORER = "scripts/architecture_explorer"
REGISTRY_URL = f"https://raw.githubusercontent.com/{OWNER}/pipelines/main/{EXPLORER}/registry.json"
TIMEOUT_SECONDS = 15


class RegistryUnavailable(Exception):
    """The explorer registry could not be read."""


def fetch_json(url: str) -> dict:
    """One public JSON document from the pipelines ``main`` branch."""
    request = urllib.request.Request(url, headers={"User-Agent": "spec-standard"})  # noqa: S310 - fixed https host
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            document = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError) as exc:
        raise RegistryUnavailable(f"{url}: {exc}") from exc
    if not isinstance(document, dict):
        raise RegistryUnavailable(f"{url}: not a JSON object")
    return document


def explorer_name(slug: str, registry: dict) -> str:
    """The name the explorer keys this repository's rows by: its registry ``name``, else the slug itself."""
    for entry in registry.get("repositories", []):
        if slug in (entry.get("slug"), entry.get("name")):
            return str(entry["name"])
    return slug
