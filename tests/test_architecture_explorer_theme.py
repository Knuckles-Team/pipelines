"""The Canopy build carries the pinned design theme (PIPE-PAGES-R072.3).

The template holds no colour literal: ``build.template_source`` injects the
verified token block and the derived Canopy palette, both resolved from the
pinned package at build time and verified against the lock. These tests
observe the two emitted blocks on a fixture build and prove the derivation
oracle — every mapped colour is a documented function of the package tokens.
"""

import copy
import re

import pytest

from scripts import pages_tokens
from scripts.architecture_explorer import build as explorer
from scripts.architecture_explorer import palette_v2
from tests import theme_fixture

LITERAL = re.compile(r"(?<!&)\#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|rgba?\(\s*\d|%23[0-9a-fA-F]{3,8}")

# The colour-literal scan the dashboard theme test applies to its own output.
# The two injected blocks are removed first: they carry the verified concrete
# values by contract, everything else must speak in variables.


def _channels(value: str) -> tuple:
    """The RGB channels and alpha of a concrete derived value (#rrggbb or rgb())."""
    value = value.strip()
    if value.startswith("#"):
        return (*(int(value[i : i + 2], 16) for i in (1, 3, 5)), 1.0)
    nums = [float(n) for n in re.findall(r"[\d.]+", value)]
    return (int(nums[0]), int(nums[1]), int(nums[2]), nums[3] if len(nums) > 3 else 1.0)


def _fill_channels(value: str) -> tuple:
    """The RGB channels of a package material fill such as ``rgb(255 255 252 / 92%)``."""
    nums = [int(n) for n in re.findall(r"\d+", value)[:3]]
    return tuple(nums)


def _mix(first: tuple, second: tuple, part: float) -> tuple:
    """The package resolver's blend: ``part`` is the share of the second colour."""
    return tuple(round(a + (b - a) * part) for a, b in zip(first, second))


def _package_colour(section: str, name: str, theme: str) -> tuple:
    entry = theme_fixture.FIXTURE_TOKENS[section][name]
    value = entry["$extensions"]["dark"] if theme == "dark" else entry["$value"]
    return _channels(value)[:3]


@pytest.mark.spec("PIPE-PAGES-R072.3")
def test_build_emits_the_token_block_and_a_derived_palette_without_literals() -> None:
    source = explorer.template_source()
    injected = pages_tokens.explorer_theme_css() + "\n" + palette_v2.css()
    assert source.count(injected) == 1
    assert "/*__TOKENS__*/" not in source
    # Both blocks: the verified package theme and the derived Canopy palette.
    assert (
        f"/* {theme_fixture.PACKAGE} {theme_fixture.VERSION}: verified against the lock; do not edit by hand. */"
        in source
    )
    assert (
        f"/* canopy palette derived from {theme_fixture.PACKAGE} {theme_fixture.VERSION}; do not edit by hand. */"
        in source
    )
    # The derived palette is concrete: the canvas and the waves consume it.
    palette = pages_tokens.derive_canopy(theme_fixture.FIXTURE_TOKENS)
    for theme in ("light", "dark"):
        assert f"--sheet:{palette[theme]['--sheet']};--surface:" in source
        assert f"--glass-reading:{palette[theme]['--glass-reading']};--glass-control:" in source
    assert "fill:var(--wave-1a)" in source and "fill:var(--wave-3b)" in source
    assert ".canvas{background:color-mix(in srgb,var(--surface) 10%,transparent);" in source
    # No colour literal survives anywhere else in the built source.
    scan = source.replace(injected, "")
    for match in LITERAL.finditer(scan):
        line = scan.count("\n", 0, match.start()) + 1
        pytest.fail(f"raw colour literal {match.group(0)!r} at built-source line {line}")


@pytest.mark.spec("PIPE-PAGES-R072.3")
def test_the_derived_palette_follows_the_package_tokens() -> None:
    palette = pages_tokens.derive_canopy(theme_fixture.FIXTURE_TOKENS)
    for theme in ("light", "dark"):
        out = palette[theme]
        assert len(out) == 79, theme
        # Ground and ink are pure mappings of the package colour family.
        assert _channels(out["--bg"])[:3] == _package_colour("color", "background", theme)
        assert _channels(out["--surface"])[:3] == _package_colour("color", "card", theme)
        assert _channels(out["--sheet"])[:3] == _mix(
            _package_colour("color", "card", theme), _package_colour("color", "background", theme), 0.5
        )
        assert _channels(out["--fg"])[:3] == _package_colour("color", "foreground", theme)
        assert _channels(out["--muted"])[:3] == _package_colour("color", "muted-foreground", theme)
        assert _channels(out["--faint"])[:3] == _mix(
            _package_colour("color", "muted-foreground", theme), _package_colour("color", "background", theme), 0.2
        )
        assert _channels(out["--line"])[:3] == _package_colour("color", "border", theme)
        assert _channels(out["--grid"])[:3] == _mix(
            _package_colour("color", "border", theme), _package_colour("color", "background", theme), 0.5
        )
        assert _channels(out["--edge"])[:3] == _package_colour("color", "input", theme)
        accent = _mix(_package_colour("color", "ring", theme), _package_colour("color", "foreground", theme), 0.45)
        assert _channels(out["--focus"])[:3] == _package_colour("color", "ring", theme)
        assert _channels(out["--accent"])[:3] == accent
        assert _channels(out["--selection"])[:3] == accent and out["--selection"].endswith("/ .25)")
        # The halo pairs the theme-aware edge material at a fixed alpha.
        halo_source = "material-edge" if theme == "light" else "glass-field-floor"
        halo = _channels(out["--edge-halo"])
        assert halo[:3] == _package_colour("color", halo_source, theme) and halo[3] == 0.70
        # Ocean and waves mix the atmosphere family; nodes carry the glass fills.
        assert _channels(out["--ocean-top"])[:3] == _mix(
            _package_colour("color", "atmosphere-light", theme),
            _package_colour("color", "glass-field-blue", theme),
            0.5,
        )
        assert _channels(out["--wave-2b"])[:3] == _mix(
            _package_colour("color", "ring", theme), _package_colour("color", "glass-field-blue", theme), 0.5
        )
        control = _fill_channels(
            theme_fixture.FIXTURE_TOKENS["material"]["glass-control"]["$extensions"]["dark"]
            if theme == "dark"
            else theme_fixture.FIXTURE_TOKENS["material"]["glass-control"]["$value"]
        )
        chrome = _fill_channels(
            theme_fixture.FIXTURE_TOKENS["material"]["glass-chrome"]["$extensions"]["dark"]
            if theme == "dark"
            else theme_fixture.FIXTURE_TOKENS["material"]["glass-chrome"]["$value"]
        )
        secondary = _fill_channels(
            theme_fixture.FIXTURE_TOKENS["material"]["glass-secondary"]["$extensions"]["dark"]
            if theme == "dark"
            else theme_fixture.FIXTURE_TOKENS["material"]["glass-secondary"]["$value"]
        )
        ladder = {
            "reading": 0.76 if theme == "light" else 0.80,
            "control": 0.68 if theme == "light" else 0.65,
            "chrome": 0.60,
        }
        for level, alpha in ladder.items():
            glass = _channels(out[f"--glass-{level}"])
            source_fill = {"reading": control, "control": chrome, "chrome": secondary}[level]
            assert glass[:3] == source_fill and glass[3] == alpha, (theme, level)
        node_top = _channels(out["--node-top"])
        assert node_top[:3] == control and node_top[3] == (0.86 if theme == "light" else 0.76)
        node_bottom = _channels(out["--node-bottom"])
        assert node_bottom[:3] == chrome and node_bottom[3] == (0.63 if theme == "light" else 0.70)
        # States and the delivery ladder are mixes of the package families.
        assert _channels(out["--p-verified"])[:3] == _package_colour("color", "status-success", theme)
        assert _channels(out["--p-retired"])[:3] == _mix(
            _package_colour("color", "destructive", theme), _package_colour("color", "chart-2", theme), 0.25
        )
        assert _channels(out["--s-verified"])[:3] == _mix(
            _package_colour("color", "status-success", theme), _package_colour("color", "foreground", theme), 0.3
        )
        assert _channels(out["--t-person"])[:3] == _mix(
            _package_colour("color", "chart-4", theme), _package_colour("color", "ring", theme), 0.5
        )
        assert _channels(out["--t-person"])[3] == 0.22
        assert _channels(out["--sdd-0"])[:3] == _package_colour("color", "muted-foreground", theme)
        assert _channels(out["--sdd-3"])[:3] == _mix(
            _package_colour("color", "chart-1", theme), _package_colour("color", "chart-3", theme), 0.5
        )
        assert _channels(out["--sdd-6"])[:3] == _package_colour("color", "status-success", theme)
        assert _channels(out["--motion-on"])[:3] == _package_colour("color", "status-success-surface", theme)
        assert out["--motion-on"].endswith("/ .9)")
    # The glass shadow composes the package's own shadow layers per theme.
    assert "--glass-shadow:0 1px 2px rgb(30 52 41 / 8%),0 4px 16px rgb(30 52 41 / 6%);" in (
        pages_tokens.canopy_css(palette, version=theme_fixture.VERSION)
    )
    dark_block = pages_tokens.canopy_css(palette, version=theme_fixture.VERSION).split(':root[data-theme="dark"]{', 1)[
        1
    ]
    assert "0 1px 2px rgb(0 8 4 / 30%)" in dark_block


@pytest.mark.spec("PIPE-PAGES-R072.3")
def test_a_dark_missing_control_fill_falls_back_to_the_dark_chrome_fill() -> None:
    # The published package's glass-control has no dark variant: the derivation
    # must fall back to the dark chrome fill instead of leaking the light value.
    tokens = copy.deepcopy(theme_fixture.FIXTURE_TOKENS)
    tokens["material"]["glass-control"].pop("$extensions")
    out = pages_tokens.derive_canopy(tokens)["dark"]
    chrome = _fill_channels(tokens["material"]["glass-chrome"]["$extensions"]["dark"])
    assert _channels(out["--glass-reading"])[:3] == chrome
    assert _channels(out["--node-top"])[:3] == chrome
    # The light theme is untouched by the missing dark variant.
    light = pages_tokens.derive_canopy(tokens)["light"]
    assert _channels(light["--glass-reading"])[:3] == _fill_channels(tokens["material"]["glass-control"]["$value"])
