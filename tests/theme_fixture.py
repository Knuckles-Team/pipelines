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
  --background: #000000;
  --foreground: #fafafa;
  --card: #ffffff;
  --text-body: 1rem;
  --motion-ease: cubic-bezier(0.2, 0, 0, 1);
}

.dark {
  --background: #010101;
  --foreground: #fefefe;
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


# Every token derive_canopy reads, with values chosen so each mix is
# hand-checkable: e.g. sheet = mix(card, background, 0.5) = #808080.
FIXTURE_TOKENS = {
    "color": {
        "background": _colour("#000000", "#010101"),
        "foreground": _colour("#fafafa", "#fefefe"),
        "card": _colour("#ffffff", "#020202"),
        "muted-foreground": _colour("#808080", "#7f7f7f"),
        "border": _colour("#404040", "#414141"),
        "input": _colour("#606060", "#616161"),
        "material-edge": _colour("#ffffff", "#f0f0f0"),
        "ring": _colour("#000080", "#000070"),
        "secondary": _colour("#202020", "#212121"),
        "atmosphere-light": _colour("#ffe0c0", "#c0e0ff"),
        "atmosphere-sage": _colour("#008000", "#007000"),
        "glass-field-blue": _colour("#004080", "#004070"),
        "glass-field-floor": _colour("#002040", "#002030"),
        "popover": _colour("#ffffff", "#030303"),
        "chart-1": _colour("#100000", "#100010"),
        "chart-2": _colour("#200000", "#200010"),
        "chart-3": _colour("#300000", "#300010"),
        "chart-4": _colour("#400000", "#400010"),
        "chart-5": _colour("#500000", "#500010"),
        "destructive": _colour("#ff0000", "#fe0000"),
        "status-success": _colour("#00ff00", "#00fe00"),
        "status-info": _colour("#0000ff", "#0000fe"),
        "status-warning": _colour("#ffff00", "#fffe00"),
        "status-success-surface": _colour("#00ff00", "#01ff01"),
    },
    "material": {
        "glass-control": _fill("rgb(10 20 30 / 92%)", "rgb(11 21 31 / 94%)"),
        "glass-chrome": _fill("rgb(20 30 40 / 82%)", "rgb(21 31 41 / 86%)"),
        "glass-secondary": _fill("rgb(30 40 50 / 82%)", "rgb(31 41 51 / 86%)"),
        "button-neutral": _fill("rgb(40 50 60 / 64%)", "rgb(41 51 61 / 88%)"),
        "button-neutral-hover": _fill("rgb(50 60 70 / 78%)", "rgb(51 61 71 / 92%)"),
        "button-neutral-active": _fill("rgb(60 70 80 / 84%)", "rgb(61 71 81 / 96%)"),
    },
    "shadow": {
        "glass-shadow": {
            "$type": "shadow",
            "$value": [
                {"color": "rgb(1 2 3 / 8%)", "offsetX": "0", "offsetY": "1px", "blur": "2px"},
            ],
            "$extensions": {
                "dark": [
                    {"color": "rgb(4 5 6 / 30%)", "offsetX": "0", "offsetY": "2px", "blur": "4px"},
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
