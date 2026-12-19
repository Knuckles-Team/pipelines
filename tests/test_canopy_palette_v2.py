"""The standalone Canopy page draws from the design language v2 palette (PIPE-PAGES-R122)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.architecture_explorer import palette_v2  # noqa: E402


@pytest.mark.spec("PIPE-PAGES-R122")
def test_the_v2_palette_covers_every_variable_the_package_palette_defines_in_both_themes() -> None:
    from scripts import pages_tokens as tokens

    lock = tokens.load_lock()
    assert lock["package"]  # the package palette still supplies the shell tokens
    both = palette_v2.blocks()
    light, dark = palette_v2.palette(both["light"], False), palette_v2.palette(both["dark"], True)
    assert set(light) == set(dark) and len(light) == 79
    assert light["--bg"] == both["light"]["surf-0"] and dark["--bg"] == both["dark"]["surf-0"]
    assert light["--l-entry"] != dark["--l-entry"]
    css = palette_v2.css()
    assert ':root[data-theme="dark"]' in css and "prefers-color-scheme:dark" in css
    assert not re.search(r"#6b7a5a|sage", css)


@pytest.mark.spec("PIPE-PAGES-R122")
def test_the_built_template_carries_the_v2_palette_after_the_package_block() -> None:
    from scripts.architecture_explorer import build

    source = build.template_source()
    assert source.index("canopy palette derived") < source.index("computed from the design language v2 tokens")
