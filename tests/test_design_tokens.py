"""The fleet design language: the canonical token source and its conformance proofs.

One tracked source (``templates/design-language/tokens.json``) defines the glass
theme for every surface. These tests prove the source itself (rows R001-R008),
the shared Pages theme that carries it (R013), and the two consumer surfaces
that already render from it — the tuig terminal palette (R010) and the axil
desktop token mirror (R011) — from bounded, pinned fixture receipts. The
consumer receipts embed the consumers' own source bytes at their default-branch
commits; nothing here touches the network or a sibling checkout.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pipelines_hooks.design.tokens import (
    GROUPS,
    THEME_REL,
    TOKENS_REL,
    load_tokens,
    main as tokens_main,
    normalize,
    rust_constants,
    theme_block,
)
from scripts.sync_design_tokens import main as sync_main
from scripts.sync_mkdocs_theme import sync_theme

ROOT = Path(__file__).parents[1]
SOURCE = ROOT / TOKENS_REL
EXPLORER = ROOT / "scripts" / "architecture_explorer" / "template.html"
FIXTURE = Path(__file__).parent / "fixtures" / "design_language" / "consumer_surfaces.json"

#: The receipt pins (default-branch commits observed when the fixture was built).
EXPECTED_TUIG_SHA = "fbebcc925d754c6bad8cb02735aac6d80589dd3e"
EXPECTED_AXIL_SHA = "210780da31f46b62a5bb810326be6348edeab96a"


def _source() -> dict[str, Any]:
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def _evidence() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _fixture_text(repo: dict[str, Any], relative: str) -> str:
    """One fixture file's bytes, proven immutable by its pinned length and digest."""
    document = repo["files"][relative]
    assert document["encoding"] == "base64"
    content = base64.b64decode(document["data"], validate=True)
    assert len(content) == document["bytes"]
    assert hashlib.sha256(content).hexdigest() == document["sha256"]
    return content.decode("utf-8")


def _leaves(value: Any, path: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], Any]]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _leaves(item, (*path, str(key)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _leaves(item, (*path, str(index)))
    else:
        yield path, value


def _strings(value: Any) -> Iterator[str]:
    for _, item in _leaves(value):
        if isinstance(item, str):
            yield item


def _luminance(color: str) -> float:
    channels = [int(color[offset : offset + 2], 16) / 255 for offset in (1, 3, 5)]

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(foreground: str, background: str) -> float:
    first, second = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (first + 0.05) / (second + 0.05)


# ---------------------------------------------------------------------------
# The canonical source (PIPE-DESIGN-R001 to R008).
# ---------------------------------------------------------------------------


@pytest.mark.spec("PIPE-DESIGN-R001")
def test_canonical_source_covers_every_token_group() -> None:
    tokens = load_tokens(SOURCE)
    groups = tokens["groups"]
    assert set(groups) == set(GROUPS)
    for group in GROUPS:
        assert isinstance(groups[group], dict), group
        assert groups[group], group
    # Every leaf is a concrete scalar: a color, a duration, a ratio, a level,
    # a flag, or a named vocabulary entry — never null and never empty.
    leaf_count = 0
    for group in GROUPS:
        for path, value in _leaves(groups[group]):
            leaf_count += 1
            assert value is not None, f"{group}: {'/'.join(path)}"
            if isinstance(value, str):
                assert value.strip(), f"{group}: {'/'.join(path)}"
            else:
                assert isinstance(value, (bool, int, float)), f"{group}: {'/'.join(path)}: {value!r}"
    assert leaf_count >= 100, leaf_count
    # The groups that carry the visual language resolve to typed values.
    for value in _strings(groups["color"]):
        assert re.fullmatch(r"#[0-9a-f]{6}", value), value
    motion = groups["motion"]
    for name in ("fast", "context", "panel", "spring_back_within"):
        assert re.fullmatch(r"\d+ms", motion[name]), name
    assert re.fullmatch(r"cubic-bezier\([^()]*\)", motion["easing"])
    for level, values in groups["material"]["levels"].items():
        assert re.fullmatch(r"\d+px", values["blur"]), level
        for side in ("light", "dark"):
            fill = values[f"fill_{side}"]
            assert re.fullmatch(r"rgb\(\d+ \d+ \d+ / \d+(?:\.\d+)?\)", fill), (level, side, fill)
    for value in _strings(groups["spacing"]):
        assert re.fullmatch(r"\d+(?:\.\d+)?rem", value), value


@pytest.mark.spec("PIPE-DESIGN-R002")
def test_brand_anchor_pair_meets_contrast_in_both_modes() -> None:
    color = _source()["groups"]["color"]
    accent = color["brand_anchor"]["accent"]
    on_accent = color["brand_anchor"]["on_accent"]
    foreground = color["dark_neutral_pair"]["foreground"]
    background = color["dark_neutral_pair"]["background"]
    assert (accent, on_accent) == ("#04bd88", "#16251a")
    assert (foreground, background) == ("#f1f5eb", "#121c17")
    # The action pair is the fleet accent in both themes: its text meets 4.5:1
    # on the accent itself, and the dark neutral pair meets the floor on its own.
    assert _contrast(on_accent, accent) >= 4.5
    assert _contrast(foreground, background) >= 4.5
    # Semantic danger and warning colors stay independent of the accent.
    assert color["danger"] != accent
    assert color["warning"] != accent


@pytest.mark.spec("PIPE-DESIGN-R003")
def test_material_levels_define_blur_alpha_and_elevation() -> None:
    material = _source()["groups"]["material"]
    levels = material["levels"]
    assert set(levels) == {"chrome", "control", "reading"}
    alphas: dict[str, float] = {}
    for level, values in levels.items():
        assert re.fullmatch(r"\d+px", values["blur"]), level
        for side in ("light", "dark"):
            for part in ("fill", "edge", "highlight"):
                assert re.fullmatch(r"rgb\(\d+ \d+ \d+ / \d+(?:\.\d+)?\)", values[f"{part}_{side}"]), (
                    level,
                    part,
                    side,
                )
            assert re.fullmatch(r"0 16px 40px rgb\(0 0 0 / \d+(?:\.\d+)?\)", values[f"elevation_{side}"]), (level, side)
        match = re.fullmatch(r"rgb\(\d+ \d+ \d+ / (\d+(?:\.\d+)?)\)", values["fill_light"])
        assert match, level
        alpha = float(match.group(1))
        # A surface layered on glass stays translucent: no fill is opaque.
        assert 0 < alpha < 1, level
        alphas[level] = alpha
    # The reading level carries the most opaque fill so text keeps its contrast.
    assert alphas["chrome"] < alphas["control"] < alphas["reading"]
    # Every medium translates the one material; opacity appears only under
    # reduced transparency or forced colors.
    assert set(material["translations"]) == {"web", "pages", "terminal", "desktop", "city"}
    assert material["opaque_only_under"] == ["reduced transparency", "forced colors"]
    assert set(material["desktop_tones"]) == {"base", "raised"}


@pytest.mark.spec("PIPE-DESIGN-R004")
def test_motion_scale_and_reduced_motion_rule_are_declared() -> None:
    motion = _source()["groups"]["motion"]
    assert motion["fast"] == "60ms"
    assert motion["context"] == "110ms"
    assert motion["panel"] == "160ms"
    assert motion["easing"] == "cubic-bezier(.34,1.56,.64,1)"
    assert motion["press_scale"] == 0.97
    assert motion["spring_back_within"] == "180ms"
    assert motion["interruptible"] is True
    assert motion["state_commits_independently"] is True
    assert motion["uses"] == "transforms and opacity only"
    assert "first paint" in motion["reduced_motion"]
    assert motion["in_app_override"]
    # The reference implementation carries the same press and flight rules.
    template = EXPLORER.read_text(encoding="utf-8")
    assert "transform:scale(.97)" in template
    assert "transition-duration:60ms" in template
    assert "cubic-bezier(.34,1.56,.64,1)" in template
    # The shared theme carries the reduced-motion rule.
    assert "@media (prefers-reduced-motion: reduce)" in (ROOT / THEME_REL).read_text(encoding="utf-8")


@pytest.mark.spec("PIPE-DESIGN-R005")
def test_every_medium_declares_an_opaque_or_plain_css_fallback() -> None:
    fallback = _source()["groups"]["fallback"]
    assert set(fallback) == {"web", "pages", "canopy", "terminal", "desktop", "city"}
    for medium, declaration in fallback.items():
        assert declaration["artifact"].strip(), medium
        assert declaration["trigger"].strip(), medium


@pytest.mark.spec("PIPE-DESIGN-R006")
def test_floor_pairs_meet_the_contrast_minimum() -> None:
    floors = _source()["groups"]["floors"]
    minimum = floors["contrast_minimum"]
    assert minimum == 4.5
    color = _source()["groups"]["color"]
    assert _contrast(color["brand_anchor"]["on_accent"], color["brand_anchor"]["accent"]) >= minimum
    assert _contrast(color["dark_neutral_pair"]["foreground"], color["dark_neutral_pair"]["background"]) >= minimum
    assert floors["status_never_color_alone"] is True
    assert floors["visible_focus_indicator"] is True
    assert floors["dialogs_trap_and_restore_focus"] is True
    assert floors["coarse_pointer_target_min"] == "44px"
    assert floors["keyboard_help_wrap_columns"] == 40
    assert floors["text_sizing_max"] == 2.0


@pytest.mark.spec("PIPE-DESIGN-R007")
def test_type_and_spacing_scales_are_complete() -> None:
    steps = ("meta", "ui", "body", "title", "heading", "display")
    type_group = _source()["groups"]["type"]
    assert set(type_group["steps"]) == set(steps)
    assert set(type_group["leadings"]) == set(steps)
    for step in steps:
        assert re.fullmatch(r"\d+(?:\.\d+)?rem", type_group["steps"][step]), step
        assert re.fullmatch(r"\d+(?:\.\d+)?rem", type_group["leadings"][step]), step
    assert type_group["measure_reading"] == "72ch"
    assert type_group["fonts_same_origin"] is True
    spacing = _source()["groups"]["spacing"]
    assert set(spacing["steps"]) == {"1", "2", "3", "4", "6", "8"}
    for value in spacing["steps"].values():
        assert re.fullmatch(r"\d+(?:\.\d+)?rem", value), value
    assert set(spacing["radius"]) == {"control", "surface", "chrome"}
    density = spacing["density"]
    assert set(density) == {"compact", "comfortable"}
    for mode in density.values():
        assert set(mode) == {"control_height", "record_height", "panel_padding"}
        for value in mode.values():
            assert re.fullmatch(r"\d+(?:\.\d+)?rem", value), value
    # A coarse pointer overrides compact spacing with the comfortable targets.
    assert spacing["coarse_pointer_override"]["control_height"] == density["comfortable"]["control_height"]
    assert spacing["text_never_shrinks_to_fit"] is True
    assert spacing["content_never_clipped"] is True


@pytest.mark.spec("PIPE-DESIGN-R008")
def test_state_vocabulary_covers_seven_states() -> None:
    state = _source()["groups"]["state"]
    seven = ("loading", "empty", "stale", "denied", "error", "success", "pending")
    assert {name for name in state if name != "interruptible_where_safe"} == set(seven)
    texts = [state[name] for name in seven]
    # Each state carries distinct text in addition to color.
    assert len(set(texts)) == 7
    assert texts == ["Loading…", "Nothing here yet.", "Stale.", "Denied.", "Error.", "Succeeded.", "Pending."]
    assert set(state["interruptible_where_safe"]) <= {"denied", "error"}


# ---------------------------------------------------------------------------
# The shared Pages theme (PIPE-DESIGN-R013).
# ---------------------------------------------------------------------------


@pytest.mark.spec("PIPE-DESIGN-R001")
def test_design_sync_renders_the_theme_block_and_detects_drift(tmp_path: Path) -> None:
    repository = tmp_path / "repo"
    (repository / "templates" / "design-language").mkdir(parents=True)
    (repository / "templates" / "mkdocs-theme").mkdir(parents=True)
    shutil.copyfile(SOURCE, repository / TOKENS_REL)
    shutil.copyfile(ROOT / THEME_REL, repository / THEME_REL)
    stylesheet = repository / THEME_REL
    # Sync renders the block from the source; a second sync is idempotent.
    assert sync_main(["sync", "--root", str(repository)]) == 0
    first = stylesheet.read_text(encoding="utf-8")
    assert theme_block(load_tokens(repository / TOKENS_REL)) in first
    assert sync_main(["sync", "--root", str(repository)]) == 0
    assert stylesheet.read_text(encoding="utf-8") == first
    # Check proves the committed block; a planted violation fails the check.
    assert sync_main(["check", "--root", str(repository)]) == 0
    stylesheet.write_text(
        first.replace("--dl-brand-accent: #04bd88;", "--dl-brand-accent: #7c3aed;", 1), encoding="utf-8"
    )
    assert sync_main(["check", "--root", str(repository)]) == 1
    # Sync repairs the drift; an unparsable source fails closed.
    assert sync_main(["sync", "--root", str(repository)]) == 0
    assert sync_main(["check", "--root", str(repository)]) == 0
    (repository / TOKENS_REL).write_text("{", encoding="utf-8")
    assert sync_main(["check", "--root", str(repository)]) == 2


@pytest.mark.spec("PIPE-DESIGN-R013")
def test_pages_theme_carries_the_material_tiers() -> None:
    stylesheet = (ROOT / THEME_REL).read_text(encoding="utf-8")
    # The rendered block from the canonical source is committed verbatim.
    assert theme_block(load_tokens(SOURCE)) in stylesheet
    for token in (
        "--dl-brand-accent",
        "--dl-brand-on-accent",
        "--dl-glass-chrome:",
        "--dl-glass-control:",
        "--dl-glass-reading:",
        "--dl-glass-chrome-blur",
        "--dl-glass-control-blur",
        "--dl-glass-reading-blur",
        "--dl-motion-fast",
        "--dl-motion-context",
        "--dl-motion-panel",
        "--dl-motion-easing",
        "--dl-motion-press-scale",
    ):
        assert token in stylesheet, token
    # The design sync and the byte-identical theme sync both stay clean.
    assert sync_main(["check", "--root", str(ROOT)]) == 0
    assert sync_theme(source_root=ROOT, repository_root=ROOT, content_source="pages", mode="check") == []


# ---------------------------------------------------------------------------
# Consumer receipts: the tuig terminal palette (PIPE-DESIGN-R010) and the
# axil desktop token mirror (PIPE-DESIGN-R011), at their pinned commits.
# ---------------------------------------------------------------------------


@pytest.mark.spec("PIPE-DESIGN-R010")
def test_tuig_canopy_palette_renders_the_canonical_dark_pair(tmp_path: Path) -> None:
    tuig = _evidence()["repos"]["tuig"]
    assert tuig["sha"] == EXPECTED_TUIG_SHA
    theme = _fixture_text(tuig, "native/tuig/src/theme_tokens.rs")
    presentation = _fixture_text(tuig, "native/tuig/src/presentation.rs")
    dark = load_tokens(SOURCE)["groups"]["color"]["dark_neutral_pair"]
    constants = rust_constants(theme)
    assert constants["CANOPY_FOREGROUND"] == {normalize(dark["foreground"])}
    assert constants["CANOPY_BACKGROUND"] == {normalize(dark["background"])}
    # The palette module derives from the published token package, not a hand edit.
    assert "AUTO-GENERATED by scripts/gen_theme_tokens.py" in theme
    assert "@knuckles-team/arbora-design-tokens" in theme
    # The no-color fallback stays and the contrast proofs stay bound.
    assert "if !no_color.is_empty()" in presentation
    assert "fn baseline_themes_render_readable_static_text" in presentation
    assert "fn canopy_border_text_meets_contrast_without_changing_other_themes" in presentation
    assert ">= 4.5" in presentation
    # The drift check passes on the fetched palette artifact.
    artifact = tmp_path / "theme_tokens.rs"
    artifact.write_text(theme, encoding="utf-8")
    assert tokens_main(["--root", str(ROOT), "--artifact", f"tuig={artifact}"]) == 0


@pytest.mark.spec("PIPE-DESIGN-R011")
def test_axil_tokens_match_the_canonical_source(tmp_path: Path) -> None:
    axil = _evidence()["repos"]["axil"]
    assert axil["sha"] == EXPECTED_AXIL_SHA
    mirror_text = _fixture_text(axil, "design-system/tokens.json")
    generated = _fixture_text(axil, "axil/qt/colors.py")
    generator = _fixture_text(axil, "design-system/gen_qss.py")
    axil_tests = _fixture_text(axil, "tests/test_design_tokens.py")
    mirror = json.loads(mirror_text)
    colors = mirror["colors"]
    groups = load_tokens(SOURCE)["groups"]
    expected = {
        "ACCENT_PRIMARY": groups["color"]["brand_anchor"]["accent"],
        "BUTTON_TEXT": groups["color"]["brand_anchor"]["on_accent"],
        "TEXT_MAIN": groups["color"]["dark_neutral_pair"]["foreground"],
        "BG_PRIMARY": groups["color"]["dark_neutral_pair"]["background"],
        "BG_SECONDARY": groups["material"]["desktop_tones"]["raised"],
    }
    # The default accent re-anchors from the off-brand purple to the brand anchor.
    for name, value in expected.items():
        assert colors[name] == value, name
    # The generated module carries the mirror values and names its writer.
    assert "AUTO-GENERATED by design-system/gen_qss.py from design-system/tokens.json" in generated
    for name, value in colors.items():
        assert f'{name} = "{value}"' in generated, name
    assert 'OUTPUT_PATH = ROOT / "axil" / "qt" / "colors.py"' in generator
    assert "OUTPUT_PATH.write_text(expected" in generator
    # The regeneration gate stays bound in the consumer.
    assert "def test_colors_match_generated_output" in axil_tests
    # Regeneration produces no diff: the pinned generator renders the committed
    # module byte for byte. Its render is pure; the generator is never fetched.
    namespace: dict[str, Any] = {"__file__": str(ROOT / "design-system" / "gen_qss.py")}
    exec(generator, namespace)  # noqa: S102 — the fixture's pinned, digest-verified source
    assert namespace["render"](colors=colors, font_size=mirror["typography"]["font_size_px"]) == generated
    # The drift check passes on the fetched mirror artifact.
    artifact = tmp_path / "tokens.json"
    artifact.write_text(mirror_text, encoding="utf-8")
    assert tokens_main(["--root", str(ROOT), "--artifact", f"axil={artifact}"]) == 0


@pytest.mark.spec("PIPE-DESIGN-R017")
def test_the_explorer_surface_refuses_a_returned_literal_and_a_missing_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repository = tmp_path / "repo"
    (repository / "templates" / "design-language").mkdir(parents=True)
    (repository / "templates" / "mkdocs-theme").mkdir(parents=True)
    (repository / "scripts" / "architecture_explorer").mkdir(parents=True)
    shutil.copyfile(SOURCE, repository / TOKENS_REL)
    shutil.copyfile(ROOT / THEME_REL, repository / THEME_REL)
    template = repository / "scripts" / "architecture_explorer" / "template.html"
    clean = EXPLORER.read_text(encoding="utf-8")
    template.write_text(clean, encoding="utf-8")
    assert tokens_main(["--root", str(repository)]) == 0
    # A returned colour literal fails and names the template and the literal.
    template.write_text(clean.replace(".canvas{background:", ".canvas{color:#e8e9e9;background:", 1), encoding="utf-8")
    assert tokens_main(["--root", str(repository)]) == 1
    captured = capsys.readouterr()
    assert "template.html" in captured.err and "#e8e9e9" in captured.err
    # A build-owned variable declared in the template fails as drift.
    template.write_text(clean.replace(":root{", ":root{--sheet:#f0f2ec;", 1), encoding="utf-8")
    assert tokens_main(["--root", str(repository)]) == 1
    captured = capsys.readouterr()
    assert "--sheet" in captured.err
    # A removed palette reference fails closed, naming the reference.
    template.write_text(clean.replace("var(--glass-shadow)", "none"), encoding="utf-8")
    assert tokens_main(["--root", str(repository)]) == 1
    captured = capsys.readouterr()
    assert "var(--glass-shadow)" in captured.err
    # The build-time injection marker is part of the contract.
    template.write_text(clean.replace("/*__TOKENS__*/", "", 1), encoding="utf-8")
    assert tokens_main(["--root", str(repository)]) == 1
    captured = capsys.readouterr()
    assert "__TOKENS__" in captured.err
