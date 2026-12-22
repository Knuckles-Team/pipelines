"""Read one JSON document of the package index: no redirect, a time limit and a bounded answer."""

from __future__ import annotations

import json
import re
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

PYPI = "https://pypi.org"
#: A project document lists every file of every version; one version is far smaller.
MAXIMUM = 64 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("PyPI redirect refused")


def read(name: str, version: str = "", *, base: str = PYPI, timeout: int = 20) -> dict | None:
    """The document of a project or of one version; None when the index has none (404)."""
    project = quote(re.sub(r"[-_.]+", "-", name).lower(), safe="")
    path = f"{project}/{quote(version, safe='')}" if version else project
    try:
        with build_opener(NoRedirect()).open(
            Request(f"{base.rstrip('/')}/pypi/{path}/json"), timeout=timeout
        ) as answer:
            raw = answer.read(MAXIMUM + 1)
    except HTTPError as error:
        if error.code == 404:
            return None
        raise
    if len(raw) > MAXIMUM:
        raise ValueError("the index answer exceeds the size limit")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("the index answer is no JSON object")
    return document
