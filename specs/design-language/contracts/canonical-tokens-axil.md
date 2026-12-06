# Canonical design tokens for the axil desktop surface

Provider: pipelines PIPE-DESIGN-R001
Consumer: axil AXIL-CLIENT-R013

## Wire shape

The record that crosses the seam is the canonical token source `templates/design-language/tokens.json` (JSON): the color group (brand anchor, neutral tiers) and the material group (flat tonal tiers, since a stylesheet for the desktop toolkit has no blur vocabulary). The consumer chain is axil `design-system/tokens.json` -> `design-system/gen_qss.py` `render` -> `axil/qt/colors.py` -> every panel. The generator output stays the only writer of the colors module. The default accent re-anchors from the off-brand purple to the brand anchor; the regeneration-no-diff rule proves convergence.

## Refusal codes

- Exit 1: the generated colors differ from the canonical source, or a hand-edited color constant is detected (drift); the finding names the token.
- Exit 2: the token source or the generated module is absent or unparsable; the check fails closed.

## Authoritative types

The token schema lives in `templates/design-language/tokens.json` with its validation in the planned `pipelines_hooks/design/tokens.py`. Axil keeps `design-system/tokens.json` as the tracked source mirror, `design-system/gen_qss.py` as the generator and `axil/qt/colors.py` as the generated artifact. Row `AXIL-CLIENT-R013` stays bound in axil.

## Test vectors

Existing axil `tests/test_design_tokens.py::test_colors_match_generated_output`; planned axil `tests/test_design_tokens.py::tokens_match_the_canonical_source`; planned `tests/hooks/test_design_tokens.py::drift_fails_the_check`.
