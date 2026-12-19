"""The Canopy palette from the design language v2 tokens (PIPE-PAGES-R122).

The explorer draws its canvas, glass, waves, layers and states from the palette this module computes, so the
standalone page matches the ecosystem site in both themes. ``design-v2-tokens.json`` holds the hex values of the v2
light and dark token blocks; the front site keeps ``tokens-v2.css`` and a test there fails when the two differ.
Every output is a pick or a mix of two of those values. Standard library only.
"""

from __future__ import annotations

import json
from pathlib import Path

TOKENS = Path(__file__).resolve().parent / "design-v2-tokens.json"
LAYERS = ("person", "entry", "gateway", "control", "core", "server", "source", "delivery", "unmapped")
STATES = ("verified", "landed", "specified", "retired")


def _rgb(value: str) -> tuple[int, int, int]:
    return (int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16))


def _mix(a: str, b: str, part: float) -> str:
    x, y = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round(p + (q - p) * part):02x}" for p, q in zip(x, y, strict=True))


def _rgba(value: str, alpha: float) -> str:
    r, g, b = _rgb(value)
    return f"rgb({r} {g} {b} / {alpha:g})"


def blocks() -> dict[str, dict[str, str]]:
    """The hex tokens of the light and the dark theme, by name."""
    return json.loads(TOKENS.read_text(encoding="utf-8"))


def palette(t: dict[str, str], dark: bool) -> dict[str, str]:
    """One theme's Canopy variables."""

    def s(n: int) -> str:
        return t[f"series-{n}"]

    o: dict[str, str] = {}
    o["--bg"] = t["surf-0"]
    o["--sheet"] = _mix(t["surf-1"], t["surf-0"], 0.5)
    o["--surface"] = t["surf-1"]
    o["--fg"] = t["ink-1"]
    o["--muted"] = t["ink-3"]
    o["--faint"] = _mix(t["ink-3"], t["surf-0"], 0.2)
    o["--line"] = t["line"]
    o["--grid"] = _mix(t["line"], t["surf-0"], 0.5)
    o["--edge"] = t["line-strong"]
    o["--edge-halo"] = _rgba(t["surf-0"] if dark else t["surf-1"], 0.7)
    o["--accent"] = t["lagoon-ink"]
    o["--focus"] = t["lagoon-vivid"]
    o["--band-a"] = t["surf-3"]
    o["--band-b"] = o["--sheet"]
    o["--atmosphere"] = t["glacier-soft"]
    o["--ocean-top"] = _mix(t["surf-3"], t["glacier-soft"], 0.5)
    o["--ocean-bottom"] = _mix(t["glacier-soft"], t["lagoon-soft"], 0.35)
    o["--ocean-dim"] = _rgba(t["surf-0"], 0)
    o["--wave-1a"] = _mix(t["lagoon-soft"], t["glacier-soft"], 0.35)
    o["--wave-1b"] = _mix(t["glacier-soft"], t["surf-4"], 0.25)
    o["--wave-2a"] = _mix(t["surf-1"], t["lagoon-vivid"], 0.18)
    o["--wave-2b"] = _mix(t["lagoon-vivid"], t["glacier-soft"], 0.5)
    o["--wave-3a"] = _mix(t["surf-3"], t["glacier-vivid"], 0.22)
    o["--wave-3b"] = _mix(t["surf-3"], t["glacier-vivid"], 0.4)
    o["--node-top"] = _rgba(t["surf-1"], 0.76 if dark else 0.9)
    o["--node-bottom"] = _rgba(t["surf-2"] if dark else t["surf-3"], 0.7)
    o["--node-edge"] = _rgba(t["line-strong"] if dark else t["line"], 0.9)
    o["--node-shadow"] = _rgba(t["shadow"], 0.25 if dark else 0.12)
    for level, fill, alpha in (
        ("reading", t["surf-1"], 0.8 if dark else 0.78),
        ("control", t["surf-3"], 0.66 if dark else 0.7),
        ("chrome", t["surf-2"] if dark else t["surf-0"], 0.62),
    ):
        o[f"--glass-{level}"] = _rgba(fill, alpha)
    edge = t["line-strong"] if dark else t["surf-1"]
    o["--glass-edge"] = _rgba(edge, 0.32 if dark else 0.8)
    for level, alpha in (
        {"chrome": 0.3, "control": 0.24, "reading": 0.34}.items()
        if dark
        else {
            "chrome": 0.8,
            "control": 0.7,
            "reading": 0.85,
        }.items()
    ):
        o[f"--glass-{level}-edge"] = _rgba(edge, alpha)
    for level, alpha in (
        {"chrome": 0.16, "control": 0.12, "reading": 0.18}.items()
        if dark
        else {
            "chrome": 0.7,
            "control": 0.6,
            "reading": 0.75,
        }.items()
    ):
        o[f"--glass-{level}-hi"] = _rgba(t["ink-1"] if dark else t["surf-1"], alpha)
    o["--glass-shadow"] = f"0 8px 32px {_rgba(t['shadow'], 0.4 if dark else 0.14)}"
    o["--glass-selected"] = _rgba(t["lagoon-solid"], 0.24)
    o["--glass-active"] = _rgba(t["lagoon-solid"], 0.32)
    o["--button-neutral"] = _rgba(t["surf-3"], 0.7)
    o["--button-hover"] = _rgba(t["surf-4"], 0.8)
    o["--button-active"] = _rgba(t["surf-4"], 0.95)
    o["--selection"] = _rgba(t["lagoon-solid"], 0.25)
    o["--motion-on"] = _rgba(t["jungle-solid"], 0.9)
    layer = {
        "person": _mix(s(6), s(1), 0.5),
        "entry": s(1),
        "gateway": s(4),
        "control": s(2),
        "core": _mix(s(2), s(6), 0.5),
        "server": s(3),
        "source": s(5),
        "delivery": s(6),
        "unmapped": s(7),
    }
    for name in LAYERS:
        o[f"--l-{name}"] = layer[name]
        o[f"--t-{name}"] = _rgba(layer[name], 0.22)
    state = {
        "verified": t["jungle-solid"],
        "landed": t["glacier-solid"],
        "specified": s(4),
        "retired": _mix(t["berry-solid"], t["lagoon-solid"], 0.25),
    }
    for name in STATES:
        o[f"--p-{name}"] = state[name]
        o[f"--s-{name}"] = _mix(state[name], t["ink-1"], 0.3)
    ladder = (t["ink-3"], s(5), s(4), s(3), s(2), s(1), t["jungle-ink"])
    for index, value in enumerate(ladder):
        o[f"--sdd-{index}"] = value
    return o


def css() -> str:
    """The palette block that follows the package tokens: light, explicit dark and system dark."""
    both = blocks()
    light = "".join(f"{k}:{v};" for k, v in palette(both["light"], False).items())
    dark = "".join(f"{k}:{v};" for k, v in palette(both["dark"], True).items())
    return (
        '/* computed from the design language v2 tokens; do not edit by hand */'
        f':root{{{light}}}:root[data-theme="dark"]{{{dark}}}'
        f"@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark}}}}}"
    )
