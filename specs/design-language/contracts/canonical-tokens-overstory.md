# Canonical design tokens for the overstory web surface

Provider: pipelines PIPE-DESIGN-R001
Consumer: overstory OVERSTORY-DESIGN-R002

## Wire shape

The record that crosses the seam is the canonical token source `templates/design-language/tokens.json` (JSON). It holds eight groups: color, type, spacing, material, motion, floors, fallback and state. The consumer artifact is `src/index.css` in overstory: the same values carried as CSS custom properties under `:root` and `.dark`, consumed by the theme provider and the primitives. The comparison is value-level, not format-level: each token resolves to the same color, duration, ratio or level. The conformance check fetches the public consumer repository and compares artifact values with source values.

## Refusal codes

- Exit 1: a consumer artifact value differs from the canonical source (drift); the finding names the surface and the token.
- Exit 2: the canonical source or a consumer artifact is absent or unparsable; the check fails closed and never skips a surface.

## Authoritative types

The token schema lives in `templates/design-language/tokens.json` with its validation in the planned `pipelines_hooks/design/tokens.py`. Overstory keeps `src/index.css` as the rendered artifact; `src/__tests__/design-tokens.test.ts` audits it and `docs/design-system.md` documents it. The seed brand row `OVERSTORY-DESIGN-R013` stays bound in overstory.

## Test vectors

Planned `tests/test_design_tokens.py::canonical_source_covers_every_token_group`; existing overstory `src/__tests__/design-tokens.test.ts::design_system_token_audit` and `src/__tests__/design-tokens.test.ts::brand_primary_in_both_modes`; planned overstory `src/__tests__/design-tokens.test.ts::canonical_source_values_match`.
