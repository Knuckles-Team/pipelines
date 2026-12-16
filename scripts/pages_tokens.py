#!/usr/bin/env python3
"""Pin the published design-token package and feed both generated Pages surfaces.

The lock file beside this module pins ``@knuckles-team/arbora-design-tokens``
by package name, exact version, registry tarball URL and sha512 integrity.
The resolver downloads the tarball, verifies the integrity before it parses
any member, and returns the package token CSS with its dark block
re-expressed for the fleet theme contract (the explicit dark selector plus
the system-preference media query).

On top of the raw token CSS, :func:`explorer_theme_css` adds the Canopy
palette: :func:`derive_canopy` computes every Canopy-specific colour — ocean,
bands, the three glass levels, node and layer palettes, state colours and
the delivery-mode colours — as concrete values per theme from the package
token JSON, because the explorer canvas reads computed style values and
cannot resolve ``color-mix()`` or ``var()`` chains itself.

There is no vendored copy of the package and no hand-copied token value:
the only source is the verified download, and every Canopy value is a
function of the package tokens. Standard library only. See PIPE-PAGES-R072.1.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import io
import json
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

LOCK_PATH = Path(__file__).resolve().with_name("pages-tokens.lock.json")

PACKAGE = "@knuckles-team/arbora-design-tokens"

# The explorer's layer bands and delivery states, in canvas drawing order.
LAYERS = ("person", "entry", "gateway", "control", "core", "server", "source", "delivery", "unmapped")
STATES = ("verified", "landed", "specified", "retired")


class TokenError(ValueError):
    """The pinned package could not be resolved, verified or parsed."""


def load_lock(path: Path = LOCK_PATH) -> dict:
    """Read the pin and refuse anything that is not an exact, verified pin."""
    lock = json.loads(path.read_text(encoding="utf-8"))
    name = lock.get("package", "")
    version = lock.get("version", "")
    tarball = lock.get("tarball", "")
    integrity = lock.get("integrity", "")
    if not name or not version:
        raise TokenError("the lock does not pin a package name and version")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise TokenError(f"the lock does not pin an exact version: {version!r}")
    if not tarball.startswith("https://registry.npmjs.org/") or not tarball.endswith(".tgz"):
        raise TokenError(f"the lock does not pin a registry tarball URL: {tarball!r}")
    if not integrity.startswith("sha512-"):
        raise TokenError(f"the lock does not pin a sha512 integrity: {integrity!r}")
    return lock


def verify_integrity(data: bytes, integrity: str) -> None:
    """Compare the download against the pinned sha512, in constant time."""
    expected = base64.b64decode(integrity.removeprefix("sha512-"), validate=True)
    actual = hashlib.sha512(data).digest()
    if not hmac.compare_digest(expected, actual):
        raise TokenError("the download does not match the pinned integrity")


def fetch_payload(lock: dict, *, opener=urllib.request.urlopen) -> bytes:
    """Download the pinned tarball once."""
    request = urllib.request.Request(lock["tarball"], headers={"User-Agent": "pipelines-pages-tokens/1.0"})
    with opener(request, timeout=30) as response:
        return response.read()


def _member(tarball: bytes, *, integrity: str, name: str) -> bytes:
    """Verify the bytes first, then read one member out of the tarball."""
    verify_integrity(tarball, integrity)
    with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as archive:
        extracted = archive.extractfile(archive.getmember(name))
        if extracted is None:
            raise TokenError("the package holds no parsable token payload")
        return extracted.read()


def extract_tokens_css(tarball: bytes, *, integrity: str) -> str:
    """Verify the bytes first, then read ``tokens.css`` out of the tarball."""
    return _member(tarball, integrity=integrity, name="package/tokens.css").decode("utf-8")


def extract_tokens_json(tarball: bytes, *, integrity: str) -> dict:
    """Verify the bytes first, then read the package token JSON out of it."""
    payload = _member(tarball, integrity=integrity, name="package/tokens.json")
    try:
        tokens = json.loads(payload)
    except ValueError as error:
        raise TokenError(f"the package token JSON does not parse: {error}") from error
    if not isinstance(tokens, dict) or "color" not in tokens:
        raise TokenError("the package token JSON holds no colour section")
    return tokens


def extract_tokens(tarball: bytes, *, integrity: str) -> tuple[str, dict]:
    """One verification, both members: the token CSS and the token JSON."""
    verify_integrity(tarball, integrity)
    css = extract_tokens_css(tarball, integrity=integrity)
    return css, extract_tokens_json(tarball, integrity=integrity)


_DECL_RE = re.compile(r"^--([\w-]+):\s*(.+?);$")
_BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def _compact(body: str) -> str:
    """Re-emit declarations compactly; every value stays byte-identical."""
    out = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        match = _DECL_RE.match(line)
        if match is None:
            raise TokenError(f"the token CSS holds an unparsable declaration: {line!r}")
        out.append(f"--{match.group(1)}:{match.group(2)};")
    if not out:
        raise TokenError("the token CSS holds no declarations")
    return "".join(out)


def theme_css(raw_css: str, *, package: str = PACKAGE, version: str) -> str:
    """Re-express the package tokens for the fleet theme contract.

    The light ``:root`` block is kept with its values untouched. The dark
    block is emitted twice: once for the explicit dark selector and once
    inside the system-preference media query, so a page with no script still
    follows the system theme and an explicit choice always wins.
    """
    bare = re.sub(r"/\*.*?\*/", "", raw_css, flags=re.DOTALL)
    blocks = {}
    for selector, body in _BLOCK_RE.findall(bare):
        blocks[selector.strip()] = _compact(body)
    if ":root" not in blocks or ".dark" not in blocks:
        raise TokenError("the token CSS holds no parsable light or dark block")
    light = blocks[":root"]
    dark = blocks[".dark"]
    header = f"/* {package} {version}: verified against the lock; do not edit by hand. */"
    return (
        f"{header}\n"
        f":root{{{light}}}\n"
        f':root[data-theme="dark"]{{{dark}}}\n'
        f"@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark}}}}}"
    )


def token_css(lock: dict | None = None, *, opener=urllib.request.urlopen) -> str:
    """The verified token block: fetch, verify, extract, re-express."""
    lock = lock if lock is not None else load_lock()
    tarball = fetch_payload(lock, opener=opener)
    raw_css = extract_tokens_css(tarball, integrity=lock["integrity"])
    return theme_css(raw_css, package=lock["package"], version=lock["version"])


# ---------------------------------------------------------------------------
# The Canopy derivation. Every mapping below is a documented function of the
# package tokens: the mix ratios, alpha hierarchy and per-theme constants are
# Canopy design parameters; every colour channel comes from the package. The
# canvas reads computed style values, so the output is concrete: opaque
# colours as #rrggbb, translucent ones as rgb(r g b / a).
# ---------------------------------------------------------------------------


def _value(tokens: dict, section: str, name: str) -> str:
    """The light value of one DTCG token, refusing anything else."""
    try:
        entry = tokens[section][name]
    except KeyError as error:
        raise TokenError(f"the package holds no {section}.{name} token: {error}") from error
    value = entry["$value"] if isinstance(entry, dict) else entry
    if not isinstance(value, str):
        raise TokenError(f"the package token {section}.{name} holds no scalar value")
    return value


def _light(tokens: dict, section: str, name: str) -> str:
    return _value(tokens, section, name)


def _dark(tokens: dict, section: str, name: str) -> str:
    entry = tokens[section][name]
    dark = entry.get("$extensions", {}).get("dark") if isinstance(entry, dict) else None
    if dark is None:
        raise TokenError(f"the package token {section}.{name} holds no dark value")
    return dark


_HEX_RE = re.compile(r"#([0-9a-fA-F]{6})\Z")
_RGB_RE = re.compile(r"rgb\((\d+)\s+(\d+)\s+(\d+)(?:\s*/\s*(\d+(?:\.\d+)?|\.\d+)%?)?\)")


def _channels(value: str) -> tuple[int, int, int] | None:
    """The opaque RGB channels of a package colour value, hex or rgb()."""
    value = value.strip()
    match = _HEX_RE.match(value)
    if match:
        hexed = match.group(1)
        return (*(int(hexed[i : i + 2], 16) for i in (0, 2, 4)),)  # type: ignore[return-value]
    match = _RGB_RE.match(value)
    if match:
        return (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    return None


def _opaque(tokens: dict, section: str, name: str, theme: str) -> tuple[int, int, int]:
    """The RGB channels of one package colour token under one theme."""
    value = _light(tokens, section, name) if theme == "light" else _dark(tokens, section, name)
    channels = _channels(value)
    if channels is None:
        raise TokenError(f"the package colour {section}.{name} does not parse: {value!r}")
    return channels


def _mix(first: tuple[int, int, int], second: tuple[int, int, int], part: float) -> tuple[int, int, int]:
    """Blend two opaque colours; ``part`` is the share of the second."""
    return tuple(round(a + (b - a) * part) for a, b in zip(first, second))  # type: ignore[return-value]


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % rgb


def _rgba(rgb: tuple[int, int, int], alpha: float) -> str:
    value = f"{alpha:g}"
    if value.startswith("0."):
        value = value[1:]
    return f"rgb({rgb[0]} {rgb[1]} {rgb[2]} / {value})"


def _fill_rgb(value: str) -> tuple[int, int, int]:
    """The RGB channels of a package material fill (alpha is carried apart)."""
    channels = _channels(value)
    if channels is None:
        raise TokenError(f"the package material fill does not parse: {value!r}")
    return channels


def _has_dark(tokens: dict, section: str, name: str) -> bool:
    entry = tokens[section][name]
    return isinstance(entry, dict) and "dark" in entry.get("$extensions", {})


def _material_fill(tokens: dict, name: str, theme: str) -> str:
    """One material fill under one theme; a token without a dark variant keeps
    its light value, which is why every caller names a dark fallback."""
    entry = tokens["material"].get(name)
    if not isinstance(entry, dict):
        raise TokenError(f"the package holds no material.{name} token")
    if theme == "dark" and _has_dark(tokens, "material", name):
        return entry["$extensions"]["dark"]
    return entry["$value"]


def _material_glass(tokens: dict, name: str, theme: str) -> str:
    """A glass material fill under one theme, refusing a light-only value in dark."""
    if theme == "dark" and not _has_dark(tokens, "material", name):
        raise TokenError(f"the package material.{name} holds no dark value")
    return _material_fill(tokens, name, theme)


def _shadow_css(tokens: dict, section: str, name: str, theme: str) -> str:
    """Compose the package shadow list into one box-shadow value."""
    entry = tokens[section][name]
    layers = entry.get("$extensions", {}).get("dark", entry["$value"]) if theme == "dark" else entry["$value"]
    if theme == "dark" and "dark" not in entry.get("$extensions", {}):
        raise TokenError(f"the package shadow {section}.{name} holds no dark value")
    parts = []
    for layer in layers:
        parts.append(f"{layer['offsetX']} {layer['offsetY']} {layer['blur']} {layer['color']}")
    if not parts:
        raise TokenError(f"the package shadow {section}.{name} holds no layers")
    return ",".join(parts)


def derive_canopy(tokens: dict) -> dict[str, dict[str, str]]:
    """The Canopy palette: one concrete value per variable and theme.

    The mappings are the documented Canopy design decisions over the package
    vocabulary; ``mix(a, b, part)`` blends in sRGB and the per-theme alpha
    constants keep the three glass levels distinct the way the explorer drew
    them. Nothing here copies a package value by hand: each output is
    computed from the parsed token values above.
    """
    palette: dict[str, dict[str, str]] = {"light": {}, "dark": {}}
    for theme in ("light", "dark"):
        pick = lambda section, name: _opaque(tokens, section, name, theme)  # noqa: E731
        out = palette[theme]

        # Ground and ink.
        out["--bg"] = _hex(pick("color", "background"))
        out["--sheet"] = _hex(_mix(pick("color", "card"), pick("color", "background"), 0.5))
        out["--surface"] = _hex(pick("color", "card"))
        out["--fg"] = _hex(pick("color", "foreground"))
        out["--muted"] = _hex(pick("color", "muted-foreground"))
        out["--faint"] = _hex(_mix(pick("color", "muted-foreground"), pick("color", "background"), 0.2))
        out["--line"] = _hex(pick("color", "border"))
        out["--grid"] = _hex(_mix(pick("color", "border"), pick("color", "background"), 0.5))
        out["--edge"] = _hex(pick("color", "input"))
        # The glyph halo pairs with the edge per theme: a light halo carries
        # the dark light-theme edge, a dark one the light dark-theme edge, so
        # both stay readable over any backdrop.
        halo = pick("color", "material-edge") if theme == "light" else pick("color", "glass-field-floor")
        out["--edge-halo"] = _rgba(halo, 0.70)
        accent_rgb = _mix(pick("color", "ring"), pick("color", "foreground"), 0.45)
        out["--accent"] = _hex(accent_rgb)
        out["--focus"] = _hex(pick("color", "ring"))
        out["--band-a"] = _hex(pick("color", "secondary"))
        out["--band-b"] = out["--sheet"]
        out["--atmosphere"] = _hex(pick("color", "glass-field-blue"))

        # The ocean: body gradient, wave bands and the dimming veil.
        out["--ocean-top"] = _hex(_mix(pick("color", "atmosphere-light"), pick("color", "glass-field-blue"), 0.5))
        out["--ocean-bottom"] = _hex(_mix(pick("color", "glass-field-blue"), pick("color", "atmosphere-sage"), 0.35))
        out["--ocean-dim"] = _rgba(pick("color", "glass-field-floor"), 0.0)
        out["--wave-1a"] = _hex(_mix(pick("color", "atmosphere-sage"), pick("color", "glass-field-blue"), 0.35))
        out["--wave-1b"] = _hex(_mix(pick("color", "glass-field-blue"), pick("color", "glass-field-floor"), 0.25))
        out["--wave-2a"] = _hex(_mix(pick("color", "popover"), pick("color", "ring"), 0.18))
        out["--wave-2b"] = _hex(_mix(pick("color", "ring"), pick("color", "glass-field-blue"), 0.5))
        out["--wave-3a"] = _hex(_mix(pick("color", "atmosphere-light"), pick("color", "chart-5"), 0.22))
        out["--wave-3b"] = _hex(_mix(pick("color", "atmosphere-light"), pick("color", "chart-5"), 0.40))

        # Nodes: package glass fills under the canvas alpha ladder, the node
        # rim from the material edge and a floor-tinted drop shadow. The
        # control fill has no dark variant in the package, so dark nodes take
        # the chrome fill instead; the light theme keeps its own value.
        control_fill = (
            _material_glass(tokens, "glass-control", theme)
            if theme == "light" or _has_dark(tokens, "material", "glass-control")
            else _material_glass(tokens, "glass-chrome", theme)
        )
        out["--node-top"] = _rgba(_fill_rgb(control_fill), 0.86 if theme == "light" else 0.76)
        out["--node-bottom"] = _rgba(
            _fill_rgb(_material_glass(tokens, "glass-chrome", theme)), 0.63 if theme == "light" else 0.70
        )
        out["--node-edge"] = _rgba(pick("color", "material-edge"), 0.90)
        out["--node-shadow"] = _rgba(pick("color", "glass-field-floor"), 0.12 if theme == "light" else 0.25)

        # The three glass levels: package fills under the explorer alpha ladder.
        fills = {
            "reading": (control_fill, 0.76 if theme == "light" else 0.80),
            "control": (_material_glass(tokens, "glass-chrome", theme), 0.68 if theme == "light" else 0.65),
            "chrome": (_material_glass(tokens, "glass-secondary", theme), 0.60),
        }
        for level, (fill, alpha) in fills.items():
            out[f"--glass-{level}"] = _rgba(_fill_rgb(fill), alpha)
        out["--glass-edge"] = _rgba(pick("color", "material-edge"), 0.80 if theme == "light" else 0.32)
        edges = (
            {"chrome": 0.80, "control": 0.70, "reading": 0.85}
            if theme == "light"
            else {
                "chrome": 0.30,
                "control": 0.24,
                "reading": 0.34,
            }
        )
        highs = (
            {"chrome": 0.70, "control": 0.60, "reading": 0.75}
            if theme == "light"
            else {
                "chrome": 0.16,
                "control": 0.12,
                "reading": 0.18,
            }
        )
        for level, alpha in edges.items():
            out[f"--glass-{level}-edge"] = _rgba(pick("color", "material-edge"), alpha)
        for level, alpha in highs.items():
            agent = pick("color", "popover") if theme == "light" else pick("color", "material-edge")
            out[f"--glass-{level}-hi"] = _rgba(agent, alpha)
        out["--glass-shadow"] = _shadow_css(tokens, "shadow", "glass-shadow", theme)
        out["--glass-selected"] = _rgba(accent_rgb, 0.24)
        out["--glass-active"] = _rgba(accent_rgb, 0.32)

        # Buttons, selection and the motion cue.
        out["--button-neutral"] = _material_glass(tokens, "button-neutral", theme)
        out["--button-hover"] = _material_glass(tokens, "button-neutral-hover", theme)
        out["--button-active"] = _material_glass(tokens, "button-neutral-active", theme)
        out["--selection"] = _rgba(accent_rgb, 0.25)
        out["--motion-on"] = _rgba(pick("color", "status-success-surface"), 0.90)

        # Layer bands, state colours and the delivery-mode ladder.
        layer_sources = {
            "person": (("chart-4", "ring"), 0.5),
            "entry": (("chart-1",), 0.0),
            "gateway": (("chart-3",), 0.0),
            "control": (("chart-2",), 0.0),
            "core": (("chart-2", "chart-4"), 0.5),
            "server": (("status-success",), 0.0),
            "source": (("chart-5",), 0.0),
            "delivery": (("chart-4",), 0.0),
            "unmapped": (("destructive",), 0.0),
        }
        layer_rgb: dict[str, tuple[int, int, int]] = {}
        for layer, (sources, part) in layer_sources.items():
            first = pick("color", sources[0])
            second = pick("color", sources[1]) if len(sources) > 1 else first
            layer_rgb[layer] = _mix(first, second, part) if part else first
        for layer in LAYERS:
            out[f"--l-{layer}"] = _hex(layer_rgb[layer])
            out[f"--t-{layer}"] = _rgba(layer_rgb[layer], 0.22)

        state_sources = {
            "verified": ("status-success", None),
            "landed": ("status-info", None),
            "specified": ("status-warning", None),
            "retired": ("destructive", ("chart-2", 0.25)),
        }
        state_rgb: dict[str, tuple[int, int, int]] = {}
        for state, (source, blend) in state_sources.items():
            base = pick("color", source)
            if blend:
                base = _mix(base, pick("color", blend[0]), blend[1])
            state_rgb[state] = base
        for state in STATES:
            out[f"--p-{state}"] = _hex(state_rgb[state])
            out[f"--s-{state}"] = _hex(_mix(state_rgb[state], pick("color", "foreground"), 0.3))

        # Delivery-mode ladder: no spec, specified, research-done, plan-accepted,
        # tasks-ready, implementing, verified.
        sdd_sources = (
            ("muted-foreground", None),
            ("chart-4", None),
            ("chart-3", None),
            ("chart-1", ("chart-3", 0.5)),
            ("chart-1", None),
            ("chart-2", None),
            ("status-success", None),
        )
        for index, (source, blend) in enumerate(sdd_sources):
            base = pick("color", source)
            if blend:
                base = _mix(base, pick("color", blend[0]), blend[1])
            out[f"--sdd-{index}"] = _hex(base)
    return palette


def canopy_css(palette: dict[str, dict[str, str]], *, package: str = PACKAGE, version: str) -> str:
    """Emit the derived palette under the fleet theme contract, concretely."""
    light = "".join(f"{name}:{value};" for name, value in palette["light"].items())
    dark = "".join(f"{name}:{value};" for name, value in palette["dark"].items())
    if not light or not dark:
        raise TokenError("the derived Canopy palette holds no declarations")
    header = f"/* canopy palette derived from {package} {version}; do not edit by hand. */"
    return (
        f"{header}\n"
        f":root{{{light}}}\n"
        f':root[data-theme="dark"]{{{dark}}}\n'
        f"@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark}}}}}"
    )


def explorer_theme_css(lock: dict | None = None, *, opener=urllib.request.urlopen) -> str:
    """The full explorer injection: the verified token block plus the derived palette."""
    lock = lock if lock is not None else load_lock()
    tarball = fetch_payload(lock, opener=opener)
    raw_css, tokens = extract_tokens(tarball, integrity=lock["integrity"])
    theme = theme_css(raw_css, package=lock["package"], version=lock["version"])
    derived = canopy_css(derive_canopy(tokens), package=lock["package"], version=lock["version"])
    return f"{theme}\n{derived}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--explorer",
        action="store_true",
        help="print the explorer injection (token block plus derived palette)",
    )
    args = parser.parse_args(argv)
    try:
        block = explorer_theme_css() if args.explorer else token_css()
    except TokenError as error:
        print(f"pages-tokens: {error}", file=sys.stderr)
        return 1
    print(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
