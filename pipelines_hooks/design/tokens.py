"""The design-tokens conformance gate (PIPE-DESIGN-R016).

One canonical token source (``templates/design-language/tokens.json``) feeds every
surface. This module loads the source, renders the shared theme's design-language
block, and compares each surface artifact against the source value by value:

- built-in surfaces checked inside this repository: the Canopy explorer template
  (the material reference) and the shared MkDocs theme stylesheet;
- consumer surfaces supplied as already-fetched artifacts (``--artifact
  name=path``): the overstory stylesheet, the tuig palette and the axil token
  mirror. The gate never touches the network; the fetch is the caller's job, the
  same split the Pages fleet parity checker uses.

Exit status: 0 clean, 1 drift (each finding names the surface and the token),
2 cannot run (source or artifact absent or unparsable). ``scripts/sync_design_tokens.py``
shares :func:`theme_block` and :func:`load_tokens`, so the sync and the gate hold
one comparison.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from pipelines_hooks.core.errors import CannotRun

TOKENS_REL = "templates/design-language/tokens.json"
THEME_REL = "templates/mkdocs-theme/extra.css"
EXPLORER_REL = "scripts/architecture_explorer/template.html"

#: The eight token groups every source must hold (PIPE-DESIGN-R001).
GROUPS = ("color", "type", "spacing", "material", "motion", "floors", "fallback", "state")

BLOCK_BEGIN = "/* design-language:begin */"
BLOCK_END = "/* design-language:end */"

LEVELS = ("chrome", "control", "reading")

#: (artifact token, token-source path, additional accepted values): every accepted
#: value must appear among the artifact's normalized values for the token. The
#: explorer fills, edges and highlights carry a light and a dark value; both
#: must appear in the template.
_EXPLORER_EXPECTED: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = (
    [(f"--glass-{level}", ("material", "levels", level, "fill_light"), ("fill_dark",)) for level in LEVELS]
    + [(f"--glass-{level}-edge", ("material", "levels", level, "edge_light"), ("edge_dark",)) for level in LEVELS]
    + [
        (f"--glass-{level}-hi", ("material", "levels", level, "highlight_light"), ("highlight_dark",))
        for level in LEVELS
    ]
    + [(f"--glass-{level}-blur", ("material", "levels", level, "blur"), ()) for level in LEVELS]
)

_THEME_EXPECTED: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = [
    ("--dl-brand-accent", ("color", "brand_anchor", "accent"), ()),
    ("--dl-brand-on-accent", ("color", "brand_anchor", "on_accent"), ()),
    ("--dl-brand-dark-surface", ("color", "dark_neutral_pair", "foreground"), ()),
    ("--dl-brand-dark-ground", ("color", "dark_neutral_pair", "background"), ()),
]
for _level in LEVELS:
    _THEME_EXPECTED += [
        (f"--dl-glass-{_level}", ("material", "levels", _level, "fill_light"), ("fill_dark",)),
        (f"--dl-glass-{_level}-edge", ("material", "levels", _level, "edge_light"), ("edge_dark",)),
        (f"--dl-glass-{_level}-hi", ("material", "levels", _level, "highlight_light"), ("highlight_dark",)),
        (f"--dl-glass-{_level}-blur", ("material", "levels", _level, "blur"), ()),
        (f"--dl-glass-{_level}-elevation", ("material", "levels", _level, "elevation_light"), ("elevation_dark",)),
    ]
_THEME_EXPECTED += [
    ("--dl-glass-desktop-base", ("material", "desktop_tones", "base"), ()),
    ("--dl-glass-desktop-raised", ("material", "desktop_tones", "raised"), ()),
    ("--dl-motion-fast", ("motion", "fast"), ()),
    ("--dl-motion-context", ("motion", "context"), ()),
    ("--dl-motion-panel", ("motion", "panel"), ()),
    ("--dl-motion-easing", ("motion", "easing"), ()),
    ("--dl-motion-press-scale", ("motion", "press_scale"), ()),
]

#: Consumer surfaces, checked only when the caller supplies a fetched artifact.
CONSUMER_SURFACES: dict[str, tuple[str, list[tuple[str, tuple[str, ...], tuple[str, ...]]]]] = {
    "overstory": (
        "css",
        [
            ("--primary", ("color", "brand_anchor", "accent"), ()),
            ("--primary-foreground", ("color", "brand_anchor", "on_accent"), ()),
            ("--background", ("color", "dark_neutral_pair", "background"), ()),
            ("--foreground", ("color", "dark_neutral_pair", "foreground"), ()),
            ("--text-meta", ("type", "steps", "meta"), ()),
            ("--space-4", ("spacing", "steps", "4"), ()),
            ("--motion-fast", ("motion", "fast"), ()),
            ("--motion-context", ("motion", "context"), ()),
            ("--motion-panel", ("motion", "panel"), ()),
            ("--motion-ease", ("motion", "easing"), ()),
        ],
    ),
    "tuig": (
        "rust",
        [
            ("CANOPY_FOREGROUND", ("color", "dark_neutral_pair", "foreground"), ()),
            ("CANOPY_BACKGROUND", ("color", "dark_neutral_pair", "background"), ()),
        ],
    ),
    "axil": (
        "json",
        [
            ("ACCENT_PRIMARY", ("color", "brand_anchor", "accent"), ()),
            ("BUTTON_TEXT", ("color", "brand_anchor", "on_accent"), ()),
            ("BG_PRIMARY", ("color", "dark_neutral_pair", "background"), ()),
            ("TEXT_MAIN", ("color", "dark_neutral_pair", "foreground"), ()),
            ("BG_SECONDARY", ("material", "desktop_tones", "raised"), ()),
        ],
    ),
}

BUILTIN_SURFACES: dict[str, tuple[str, str]] = {
    "explorer": (EXPLORER_REL, "css"),
    "theme": (THEME_REL, "css"),
}


def load_tokens(path: Path) -> dict[str, Any]:
    """Read the canonical source; every group must be present and the document parsable."""
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CannotRun(f"the token source is unreadable: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise CannotRun(f"the token source is not valid JSON: {exc}") from exc
    if not isinstance(loaded, dict) or not isinstance(loaded.get("groups"), dict):
        raise CannotRun("the token source has no groups object")
    missing = [name for name in GROUPS if name not in loaded["groups"]]
    if missing:
        raise CannotRun(f"the token source is missing token group(s): {', '.join(missing)}")
    return loaded


def _fmt(value: float) -> str:
    return f"{value:g}"


def normalize(value: str) -> str:
    """One canonical text form per value: case, whitespace, rgb alpha and decimals.

    ``rgb(255 255 255 / .60)``, ``rgb(255 255 255 / 0.60)`` and ``rgb(255 255 255 / 60%)``
    all normalize to ``rgb(255 255 255 / 0.6)``; hex colors only lose case.
    """
    text = " ".join(value.split()).lower()
    if text.startswith("#"):
        return text
    match = re.fullmatch(r"rgb\(\s*(\d+)\s+(\d+)\s+(\d+)\s*/\s*([^)]+)\)", text)
    if match:
        alpha = match.group(4).strip()
        number = float(alpha[:-1]) / 100 if alpha.endswith("%") else float(alpha)
        return f"rgb({match.group(1)} {match.group(2)} {match.group(3)} / {_fmt(number)})"
    return re.sub(r"\d+\.\d+|\.\d+", lambda m: _fmt(float(m.group())), text)


def _resolve(tokens: dict[str, Any], path: tuple[str, ...]) -> Any:
    value: Any = tokens["groups"]
    for key in path:
        if not isinstance(value, dict) or key not in value:
            raise CannotRun(f"the token source lacks {'/'.join(path)}")
        value = value[key]
    return value


def theme_block(tokens: dict[str, Any]) -> str:
    """Render the shared theme's design-language block from the canonical source."""

    def css_line(name: str, path: tuple[str, ...]) -> str:
        return f"  {name}: {_stringify(_resolve(tokens, path))};"

    lines: list[str] = [BLOCK_BEGIN, ":root {"]
    lines += [
        css_line("--dl-brand-accent", ("color", "brand_anchor", "accent")),
        css_line("--dl-brand-on-accent", ("color", "brand_anchor", "on_accent")),
        css_line("--dl-brand-dark-surface", ("color", "dark_neutral_pair", "foreground")),
        css_line("--dl-brand-dark-ground", ("color", "dark_neutral_pair", "background")),
    ]
    for level in LEVELS:
        lines += [
            css_line(f"--dl-glass-{level}", ("material", "levels", level, "fill_light")),
            css_line(f"--dl-glass-{level}-edge", ("material", "levels", level, "edge_light")),
            css_line(f"--dl-glass-{level}-hi", ("material", "levels", level, "highlight_light")),
            css_line(f"--dl-glass-{level}-blur", ("material", "levels", level, "blur")),
            css_line(f"--dl-glass-{level}-elevation", ("material", "levels", level, "elevation_light")),
        ]
    lines += [
        css_line("--dl-glass-desktop-base", ("material", "desktop_tones", "base")),
        css_line("--dl-glass-desktop-raised", ("material", "desktop_tones", "raised")),
        css_line("--dl-motion-fast", ("motion", "fast")),
        css_line("--dl-motion-context", ("motion", "context")),
        css_line("--dl-motion-panel", ("motion", "panel")),
        css_line("--dl-motion-easing", ("motion", "easing")),
        css_line("--dl-motion-press-scale", ("motion", "press_scale")),
    ]
    lines.append("}")
    lines.append("")
    lines.append('[data-md-color-scheme="slate"] {')
    for level in LEVELS:
        lines += [
            css_line(f"--dl-glass-{level}", ("material", "levels", level, "fill_dark")),
            css_line(f"--dl-glass-{level}-edge", ("material", "levels", level, "edge_dark")),
            css_line(f"--dl-glass-{level}-hi", ("material", "levels", level, "highlight_dark")),
            css_line(f"--dl-glass-{level}-elevation", ("material", "levels", level, "elevation_dark")),
        ]
    lines.append("}")
    lines.append("")
    lines += [
        ".dl-pressable {",
        "  transition: background-color var(--dl-motion-context) var(--dl-motion-easing),",
        "    transform var(--dl-motion-panel) var(--dl-motion-easing);",
        "}",
        "",
        ".dl-pressable:active {",
        "  transform: scale(var(--dl-motion-press-scale));",
        "}",
        "",
        "@media (prefers-reduced-motion: reduce) {",
        "  .dl-pressable {",
        "    transition: none;",
        "  }",
        "}",
        BLOCK_END,
    ]
    return "\n".join(lines)


def _stringify(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return _fmt(value)
    return str(value)


def css_properties(text: str) -> dict[str, set[str]]:
    """Every ``--name: value`` declaration, each name mapped to its normalized values."""
    found: dict[str, set[str]] = {}
    for match in re.finditer(r"(--)([A-Za-z0-9-]+)\s*:\s*([^;}]+)", text):
        found.setdefault(match.group(1) + match.group(2), set()).add(normalize(match.group(3)))
    return found


def rust_constants(text: str) -> dict[str, set[str]]:
    """Every ``pub const NAME: u32 = 0xrrggbb;`` as a normalized hex color."""
    found: dict[str, set[str]] = {}
    for match in re.finditer(r"pub const ([A-Z0-9_]+)\s*:\s*u32\s*=\s*0x([0-9a-fA-F]{6})", text):
        found.setdefault(match.group(1), set()).add(f"#{match.group(2).lower()}")
    return found


def json_colors(text: str) -> dict[str, set[str]]:
    """The axil role palette as normalized hex colors; a missing group is drift."""
    loaded = json.loads(text)
    colors = loaded.get("colors") if isinstance(loaded, dict) else None
    if not isinstance(colors, dict):
        raise DriftFinding("colors", "the artifact no longer derives from the token source")
    found: dict[str, set[str]] = {}
    for name, value in colors.items():
        if isinstance(value, str):
            found[name] = {normalize(value)}
    return found


class DriftFinding(Exception):
    """A surface artifact whose declared shape no longer derives from the source."""

    def __init__(self, token: str, detail: str) -> None:
        super().__init__(detail)
        self.token = token
        self.detail = detail


def _extract(kind: str, text: str) -> dict[str, set[str]]:
    if kind == "css":
        return css_properties(text)
    if kind == "rust":
        return rust_constants(text)
    if kind == "json":
        return json_colors(text)
    raise CannotRun(f"unknown artifact kind: {kind}")


def _compare(tokens: dict[str, Any], values: dict[str, set[str]], expected: list) -> list[str]:
    findings: list[str] = []
    for token, path, also in expected:
        try:
            primary = normalize(_stringify(_resolve(tokens, path)))
        except CannotRun as exc:
            findings.append(f"{token}: {exc}")
            continue
        accepted = {primary}
        for suffix in also:
            try:
                accepted.add(normalize(_stringify(_resolve(tokens, (*path[:-1], suffix)))))
            except CannotRun as exc:
                findings.append(f"{token}: {exc}")
        got = values.get(token)
        if got is None:
            findings.append(f"{token}: absent from the artifact")
        elif not accepted <= got:
            findings.append(f"{token}: expected {', '.join(sorted(accepted))}, got {', '.join(sorted(got))}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root holding the token source")
    parser.add_argument("--tokens", type=Path, default=None, help="path of the canonical token source")
    parser.add_argument(
        "--artifact",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="a fetched consumer surface artifact (one of: " + ", ".join(sorted(CONSUMER_SURFACES)) + ")",
    )
    args = parser.parse_args(argv)

    tokens_path = args.tokens or args.root / TOKENS_REL
    try:
        tokens = load_tokens(tokens_path)
    except CannotRun as exc:
        print(f"design-tokens: CANNOT RUN: {exc}", file=sys.stderr)
        return 2

    surfaces: list[tuple[str, Path, str, list]] = []
    for name, (relative, kind) in BUILTIN_SURFACES.items():
        path = args.root / relative
        if not path.is_file():
            print(f"design-tokens: CANNOT RUN: the {name} surface is absent at {relative}", file=sys.stderr)
            return 2
        surfaces.append((name, path, kind, _surface_expected(name)))
    for spec in args.artifact:
        name, separator, path_text = spec.partition("=")
        if not separator or name not in CONSUMER_SURFACES:
            print(
                f"design-tokens: CANNOT RUN: unknown artifact {spec!r}; expected NAME=PATH with NAME in "
                + ", ".join(sorted(CONSUMER_SURFACES)),
                file=sys.stderr,
            )
            return 2
        kind, expected = CONSUMER_SURFACES[name]
        surfaces.append((name, Path(path_text), kind, expected))

    findings: list[str] = []
    for name, path, kind, expected in surfaces:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"design-tokens: CANNOT RUN: the {name} artifact is unreadable: {exc}", file=sys.stderr)
            return 2
        try:
            values = _extract(kind, text)
        except DriftFinding as exc:
            findings.append(f"{name}: {exc.token}: {exc.detail}")
            continue
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            print(f"design-tokens: CANNOT RUN: the {name} artifact is unparsable: {exc}", file=sys.stderr)
            return 2
        findings += [f"{name}: {finding}" for finding in _compare(tokens, values, expected)]

    if findings:
        print("design-tokens: drift found:", file=sys.stderr)
        for finding in findings:
            print(f"  - {finding}", file=sys.stderr)
        return 1
    print(f"design-tokens: clean ({len(surfaces)} surface(s) match the canonical source)")
    return 0


def _surface_expected(name: str) -> list:
    if name == "explorer":
        return _EXPLORER_EXPECTED
    if name == "theme":
        return _THEME_EXPECTED
    raise CannotRun(f"unknown built-in surface: {name}")


if __name__ == "__main__":
    raise SystemExit(main())
