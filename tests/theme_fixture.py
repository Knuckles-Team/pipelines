"""The fabricated design-token package payload: every token test stays network-free.

The fixture package is synthetic — recognisable values whose mixes are
hand-checkable — and carries every token :mod:`scripts.pages_tokens` reads, so
a build under test resolves the full derivation without a registry call. The
real pinned download lives only in CI (see ``scripts/pages_tokens.py``).
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import tarfile

PACKAGE = "@knuckles-team/arbora-design-tokens"
VERSION = "0.1.0"

FIXTURE_CSS = """\
/* fixture package token CSS */
:root {
  --background: #e9ede5;
  --foreground: #111111;
  --card: #f7f8f2;
  --border: #c5cfc1;
  --secondary: #e6ebe1;
  --muted-foreground: #111111;
  --destructive: #6b2b26;
  --status-info: #1a3f53;
  --status-info-surface: #e0ecdd;
  --text-meta: 0.75rem;
  --text-ui: 0.875rem;
  --text-ui-leading: 1.25rem;
  --text-title: 1.125rem;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --radius-control: 0.5rem;
  --target-comfortable: 2.75rem;
  --text-body: 1rem;
  --motion-ease: cubic-bezier(0.2, 0, 0, 1);
}

.dark {
  --background: #121c17;
  --foreground: #f1f5eb;
  --card: #1c2a22;
  --border: #405344;
  --secondary: #16231c;
  --muted-foreground: #c2d2bd;
  --destructive: #f0b0a6;
  --status-info: #a8d3e8;
  --status-info-surface: #2b422d;
}
"""


def _colour(value: str, dark: str | None = None) -> dict:
    node: dict = {"$type": "color", "$value": value}
    if dark is not None:
        node["$extensions"] = {"dark": dark}
    return node


def _fill(value: str, dark: str | None = None) -> dict:
    node: dict = {"$type": "color", "$value": value}
    if dark is not None:
        node["$extensions"] = {"dark": dark}
    return node


# Every token derive_canopy reads. The values mirror the published package's
# structure — a pale sage ground, deep teal ink, saturated chart and status
# families, translucent glass fills — so the derivation and the contrast
# invariants are exercised on a realistic miniature, and every mix stays
# computable in the oracle tests.
FIXTURE_TOKENS = {
    "color": {
        "background": _colour("#e9ede5", "#121c17"),
        "foreground": _colour("#111111", "#f1f5eb"),
        "card": _colour("#f7f8f2", "#1c2a22"),
        "muted-foreground": _colour("#111111", "#c2d2bd"),
        "border": _colour("#c5cfc1", "#405344"),
        "input": _colour("#414b45", "#d9e4d4"),
        "material-edge": _colour("#ffffff", "#829680"),
        "ring": _colour("#173f4d", "#9acfe1"),
        "secondary": _colour("#e6ebe1", "#16231c"),
        "atmosphere-light": _colour("#faf3de", "#343c29"),
        "atmosphere-sage": _colour("#b5c5ab", "#243d2e"),
        "glass-field-blue": _colour("#87aaba", "#324d60"),
        "glass-field-floor": _colour("#45685b", "#152d25"),
        "popover": _colour("#ffffff", "#27372d"),
        "chart-1": _colour("#264233", "#adc99f"),
        "chart-2": _colour("#1a3f53", "#a8d3e8"),
        "chart-3": _colour("#4a3708", "#edd08a"),
        "chart-4": _colour("#6b2b26", "#f0b0a6"),
        "chart-5": _colour("#443c30", "#d6c8ae"),
        "destructive": _colour("#6b2b26", "#f0b0a6"),
        "status-success": _colour("#234633", "#b5d6a8"),
        "status-info": _colour("#1a3f53", "#a8d3e8"),
        "status-warning": _colour("#4a3708", "#edd08a"),
        "status-success-surface": _colour("#e0ecdd", "#2b422d"),
    },
    "material": {
        "glass-control": _fill("rgb(255 255 252 / 92%)", "rgb(35 55 44 / 94%)"),
        "glass-chrome": _fill("rgb(247 248 242 / 82%)", "rgb(22 33 27 / 86%)"),
        "glass-secondary": _fill("rgb(247 248 242 / 82%)", "rgb(22 33 27 / 86%)"),
        "button-neutral": _fill("rgb(184 207 185 / 64%)", "rgb(61 86 66 / 88%)"),
        "button-neutral-hover": _fill("rgb(173 201 177 / 78%)", "rgb(67 94 72 / 92%)"),
        "button-neutral-active": _fill("rgb(159 191 164 / 84%)", "rgb(73 101 78 / 96%)"),
    },
    "shadow": {
        "glass-shadow": {
            "$type": "shadow",
            "$value": [
                {"color": "rgb(30 52 41 / 8%)", "offsetX": "0", "offsetY": "1px", "blur": "2px"},
                {"color": "rgb(30 52 41 / 6%)", "offsetX": "0", "offsetY": "4px", "blur": "16px"},
            ],
            "$extensions": {
                "dark": [
                    {"color": "rgb(0 8 4 / 30%)", "offsetX": "0", "offsetY": "1px", "blur": "2px"},
                    {"color": "rgb(0 8 4 / 20%)", "offsetX": "0", "offsetY": "4px", "blur": "16px"},
                ]
            },
        },
    },
}


def tarball(
    css: str = FIXTURE_CSS,
    tokens: dict | None = None,
    *,
    members: tuple[str, ...] = ("tokens.css", "tokens.json"),
) -> bytes:
    """A gzipped tarball shaped like the registry package, built in test.

    Deterministic (zeroed gzip and member timestamps): two builds of the
    fixture are byte-identical, so an integrity pinned in one test verifies
    the payload another test built.
    """
    buffer = io.BytesIO()
    payloads = {
        "tokens.css": css.encode("utf-8"),
        "tokens.json": json.dumps(tokens if tokens is not None else FIXTURE_TOKENS).encode("utf-8"),
    }
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as gzipped:
        with tarfile.open(fileobj=gzipped, mode="w") as archive:
            for member in members:
                data = payloads[member]
                info = tarfile.TarInfo(f"package/{member}")
                info.size = len(data)
                info.mtime = 0
                archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def integrity(payload: bytes) -> str:
    return "sha512-" + base64.b64encode(hashlib.sha512(payload).digest()).decode()


def lock(payload: bytes, **changes) -> dict:
    pin = {
        "package": PACKAGE,
        "version": VERSION,
        "tarball": f"https://registry.npmjs.org/{PACKAGE}/-/{PACKAGE.split('/')[-1]}-{VERSION}.tgz",
        "integrity": integrity(payload),
    }
    pin.update(changes)
    return pin


def opener(payload: bytes):
    """A ``urlopen`` stand-in that serves the fixture bytes once."""

    def serve(request, timeout=30):
        assert request.full_url.startswith("https://registry.npmjs.org/")
        return io.BytesIO(payload)

    return serve
