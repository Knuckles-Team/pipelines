"""The live-fleet probe (PIPE-PAGES-R103)."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.connector_pages_probe import failures, inspect, probe  # noqa: E402

PAGES = {
    "https://x/a/": '<link href="/assets/hub/v1/connector.css"><div data-cx-bar></div><h1>a-mcp</h1>',
    "https://x/b/": "<h1>Vendor B</h1>",
    "https://x/c/": "<div data-cx-bar></div><h1>wrong</h1>",
}


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _opener(request, timeout=0):
    url = request.full_url
    if url not in PAGES:
        raise OSError("unreachable")
    return _Response(PAGES[url].encode())


@pytest.mark.spec("PIPE-PAGES-R103")
def test_the_probe_names_every_page_that_lacks_the_bar() -> None:
    registry = {
        "connectors": [
            {"id": "a-mcp", "name": "a-mcp", "page_url": "https://x/a/"},
            {"id": "b-mcp", "name": "b-mcp", "page_url": "https://x/b/"},
            {"id": "c-mcp", "name": "c-mcp", "page_url": "https://x/c/"},
            {"id": "d-mcp", "name": "d-mcp", "page_url": None},
            {"id": "e-mcp", "name": "e-mcp", "page_url": "https://x/e/"},
        ]
    }
    results = probe(registry, opener=_opener)
    assert results[0] == {"id": "a-mcp", "page": "https://x/a/", "name": "a-mcp", "bar": 1, "major": 1, "h1": "a-mcp"}
    bad = failures(results)
    assert len(bad) == 4 and bad[0].startswith("b-mcp: connector bar count 0")
    assert any(line.startswith("c-mcp: heading 'wrong'") for line in bad)
    assert "d-mcp: no page published" in bad and any(line.startswith("e-mcp:") for line in bad)
    assert inspect("<h1> a <b>b</b> </h1>")["h1"] == "a b"
    json.dumps(results)
