# Canonical design tokens for the tuig terminal surface

Provider: pipelines PIPE-DESIGN-R001
Consumer: tuig TUIG-RUNTIME-R008

## Wire shape

The record that crosses the seam is the canonical token source `templates/design-language/tokens.json` (JSON): the color group (brand anchor, dark neutral pair) and the material group (palette levels and border treatment). The consumer artifact is the `THEMES` palette table in `native/tuig/src/presentation.rs`: foreground and background pairs per named palette, plus the border treatment for the fleet palette. The terminal translation is declared, not assumed: palette levels and border glyphs stand in for blur, which a terminal renderer does not have. The no-color mode is the surface's opaque-fallback analogue and stays.

## Refusal codes

- Exit 1: a palette value differs from the canonical source (drift); the finding names the palette and the token.
- Exit 2: the canonical source is absent or unparsable, or a palette name resolves to no value; the check fails closed.

## Authoritative types

The token schema lives in `templates/design-language/tokens.json` with its validation in the planned `pipelines_hooks/design/tokens.py`. Tuig keeps `native/tuig/src/presentation.rs` as the rendered artifact; `ThemeSelection` selects a palette by name and its tests bind the contrast floor and the no-color fallback. The drift test in tuig reads a vendored digest-pinned copy of the source, so the gate stays network-independent.

## Test vectors

Existing `native/tuig/src/presentation.rs::baseline_themes_render_readable_static_text` and `native/tuig/src/presentation.rs::canopy_border_text_meets_contrast_without_changing_other_themes`; planned `native/tuig/src/presentation.rs::palette_levels_match_the_canonical_source`; planned `tests/hooks/test_design_tokens.py::drift_fails_the_check`.
