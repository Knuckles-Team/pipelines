# PIPE-DESIGN — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Level | Setup and input | Expected observation | Evidence |
|---|---|---|---|---|---|
| T-001 | FR-001 | Unit | The planned `templates/design-language/tokens.json` after T001. | `tests/test_design_tokens.py::canonical_source_covers_every_token_group` (planned): the source parses and holds all eight groups; every value resolves to a concrete color, duration, ratio or level. | |
| T-002 | FR-002 | Unit | The planned color group. | `tests/test_design_tokens.py::brand_anchor_pair_meets_contrast_in_both_modes` (planned): the computed ratio of `#04bd88` on `#16251a` and of `#f1f5eb` on `#121c17` is at least 4.5 in both themes. | |
| T-003 | FR-003 | Unit + integration | The planned material group; the built explorer page. | `tests/test_design_tokens.py::material_levels_define_blur_alpha_and_elevation` (planned); existing `tests/test_architecture_explorer.py::test_every_surface_uses_a_glass_level_and_layers_stay_translucent` keeps proving the reference site. | |
| T-004 | FR-004 | Unit + integration | The planned motion group; the built explorer page. | `tests/test_design_tokens.py::motion_scale_and_reduced_motion_rule_are_declared` (planned); existing `tests/test_architecture_explorer.py::test_reduced_motion_disables_parallax_scale_and_pulse` keeps proving the reference site. | |
| T-005 | FR-005 | Unit + per-surface proof | The planned fallback group; each surface under its fallback trigger. | `tests/test_design_tokens.py::every_medium_declares_an_opaque_or_plain_css_fallback` (planned); consumer proofs: tuig no-color reset in `native/tuig/src/presentation.rs::baseline_themes_render_readable_static_text` (existing), overstory `src/components/__tests__/ThemeProvider.test.tsx::presents_legacy_glass_as_the_light_palette` (existing). | |
| T-006 | FR-006 | Unit + per-surface proof | The planned floors group; rendered surfaces. | `tests/test_design_tokens.py::floor_pairs_meet_the_contrast_minimum` (planned); existing consumer proofs `native/tuig/src/presentation.rs::baseline_themes_render_readable_static_text` (tuig) and `e2e/accessibility.spec.ts::keyboard_focus_descriptions_and_layout` (overstory). | |
| T-007 | FR-007 | Unit | The planned type and spacing groups. | `tests/test_design_tokens.py::type_and_spacing_scales_are_complete` (planned): every step and both density modes resolve; the same-origin font rule is declared. | |
| T-008 | FR-008 | Unit + rendered proof | The planned state group. | `tests/test_design_tokens.py::state_vocabulary_covers_seven_states` (planned); existing `src/components/ui/__tests__/status-message.test.tsx::StatusMessage` (overstory) proves the reference primitive. | |
| T-009 | FR-009 | Integration (consumer repo) | The overstory build with tokens derived from the source. | existing `src/__tests__/design-tokens.test.ts::design_system_token_audit` (overstory); planned `src/__tests__/design-tokens.test.ts::canonical_source_values_match` (overstory). Visual hook: the repeatable documentation screenshots of the seed. | |
| T-010 | FR-010 | Integration (consumer repo) | The tuig build with palettes aligned to the source. | existing `native/tuig/src/presentation.rs::canopy_border_text_meets_contrast_without_changing_other_themes` (tuig); planned `native/tuig/src/presentation.rs::palette_levels_match_the_canonical_source` (tuig). Visual hook: the deterministic test-backend frame snapshots of the existing tests. | |
| T-011 | FR-011 | Integration (consumer repo) | The axil generator run over the re-anchored token source. | existing `tests/test_design_tokens.py::test_colors_match_generated_output` (axil): regeneration produces no diff; planned `tests/test_design_tokens.py::tokens_match_the_canonical_source` (axil). Negative: a hand-edited color constant fails. Visual hook: the widget screenshots kept in the axil repository. | |
| T-012 | FR-012 | Integration | The built explorer page. | existing `tests/test_architecture_explorer.py::test_every_surface_uses_a_glass_level_and_layers_stay_translucent`; `tests/test_architecture_explorer.py::test_the_page_stays_within_ten_percent_and_inlines_no_document` keeps the weight budget; `scripts/architecture_explorer/motion_capture.cjs` records the flight. | |
| T-013 | FR-013 | Integration | The theme assets after materialization. | `tests/test_design_tokens.py::test_pages_theme_carries_the_material_tiers`. | |
| T-014 | FR-014 | Deferred (consumer repo) | The city DOM operator chrome when the deferral lifts. | planned `e2e/operator-surface.browser.ts::operator_surface_renders_the_material` (arbora-city, planned). Engine budgets and scene proofs stay untouched by this row. | |
| T-015 | FR-015 | Unit | Both requirements files plus this family's. | `tests/test_design_language_absorption.py::absorbed_rows_keep_ids_and_owning_families` (planned): `PIPE-PAGES-R049` and `PIPE-PAGES-R050` still own their bound tests in `specs/ecosystem-pages-parity/requirements.md`; no absorbed ID is redefined here. | |
| T-016 | FR-016 | Hook contract | A planted token drift in a surface artifact copy; an unparsable source. | `tests/hooks/test_design_tokens.py::drift_fails_the_check` (planned): drift exits 1 naming surface and token; an unparsable source exits 2; a clean tree exits 0; an empty surface set fails. | |

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001` (source validation refuses a partial group) | n/a: no prerequisite rows | n/a: author-time file edit | n/a: a partial source fails the group test, never a silent skip | n/a: deterministic file comparison | n/a: no network at run time | n/a: tracked file, no credentials | `PIPE-DESIGN-R015` (a rename moves through the spec alias rules) |
| `PIPE-DESIGN-R002` | `PIPE-DESIGN-R001` (an invalid color value fails source validation) | `PIPE-DESIGN-R001` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` (drift on a re-anchored surface fails the gate) |
| `PIPE-DESIGN-R003` | `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001` | n/a | n/a | n/a | n/a: a medium that cannot blur declares levels instead | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R004` | `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R005` | `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R003` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R006` | `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R007` | `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R008` | `PIPE-DESIGN-R001` | `PIPE-DESIGN-R001` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R009` | `PIPE-DESIGN-R016` (drift fails the gate) | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R003`, `PIPE-DESIGN-R004`, `PIPE-DESIGN-R007` | n/a: consumer lane owns its merge order | n/a: one artifact drift fails the whole check | n/a | n/a | n/a: public consumer repositories, read-only fetch | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R010` | `PIPE-DESIGN-R016` | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R003`, `PIPE-DESIGN-R005`, `PIPE-DESIGN-R006` | n/a | n/a | n/a | n/a: the drift test reads a vendored copy; no network | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R011` | `PIPE-DESIGN-R016` | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R002` | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R012` | `PIPE-DESIGN-R016` | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R003`, `PIPE-DESIGN-R004` | n/a | n/a | n/a | n/a | n/a | n/a: rows stay; no migration |
| `PIPE-DESIGN-R013` | `PIPE-DESIGN-R016`; the token sync fails on one changed byte | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R002`, `PIPE-DESIGN-R003` | n/a: author-time file edit | n/a: a failed check names the drifted file | n/a: the same source yields the same stylesheet | n/a: no network at run time | n/a: tracked file | `PIPE-DESIGN-R016` |
| `PIPE-DESIGN-R014` | n/a: deferred; no input reaches it | `PIPE-DESIGN-R001`, `PIPE-DESIGN-R003`, `PIPE-DESIGN-R004`, `PIPE-DESIGN-R005`, `PIPE-DESIGN-R006` | n/a | n/a | n/a | n/a | n/a | n/a: deferred with the surface |
| `PIPE-DESIGN-R015` | `PIPE-DESIGN-R015` (a redefined absorbed ID fails the test) | n/a: the mapping states a rule, not a prerequisite | n/a | n/a | n/a | n/a | n/a | `PIPE-DESIGN-R015` (the rule itself governs renames) |
| `PIPE-DESIGN-R016` | `PIPE-DESIGN-R016` (planted drift exits 1; unparsable source exits 2) | `PIPE-DESIGN-R001` | n/a: single-pass deterministic run | n/a: one missing surface artifact fails closed | n/a: re-run changes nothing | n/a | n/a: read-only fetch of public repositories | `PIPE-DESIGN-R016` (an empty surface set fails, never passes) |
| `PIPE-DESIGN-R017` | `PIPE-DESIGN-R017` (a literal returned to the template exits 1 and names the template) | `PIPE-DESIGN-R016` (the canonical source stays the theme surface's prerequisite) | n/a: single-pass deterministic run | n/a: a missing required reference fails closed, never passes | n/a: re-run changes nothing | n/a: the check reads committed files and sets no bound of its own | n/a: read-only check of committed files | `PIPE-DESIGN-R017` (the structural check replaces the value comparison; the theme surface keeps its comparison) |

## Negative and boundary cases

- A planted token change in one surface artifact exits 1 and names the surface and the token (T-016).
- An unparsable or group-incomplete canonical source exits 2, never a silent pass (T-001, T-016).
- A surface whose artifact no longer derives from the source fails closed; no surface is skipped (T-016).
- An empty surface set fails the check; a check that discovers zero artifacts is a failure, not a pass (T-016).
- A re-anchored axil accent with a hand-edited color constant fails the regeneration test (T-011).
- One changed byte in a committed theme copy fails the sync check (T-013).
- A no-color terminal renders with terminal defaults and no color dependence (T-005, T-006).
- Reduced motion removes nonessential motion from first paint; status feedback stays visible (T-004, T-005).
- An absorbed row cited by a `Depends:` amendment that is not yet active on the default branch fails the dependency check (ordering rule, T-012, T-017).

## Quality and release proof

- Focused: `uv run --frozen python -m pytest -q tests/test_design_tokens.py tests/test_design_language_absorption.py tests/hooks/test_design_tokens.py`.
- Spec gates: `pipelines-hook spec-standard`, `pipelines-hook spec-decomposition`, `pipelines-hook spec-status`, `pipelines-hook spec-trailers` on the changed files.
- Full: `uvx pre-commit run --config .config/pre-commit.yaml --all-files --hook-stage pre-commit`; complexity, duplication and type gates green with no baseline entry.
- Theme: `python scripts/sync_design_tokens.py check` green after any theme edit.
- Consumer lanes record revision, environment, output link and pass/fail per surface in their own repositories; a source test is not served acceptance.
- pipelines is not released; a merge to `main` is the delivery.

## Row test entries

- `PIPE-DESIGN-R001`: `tests/test_design_tokens.py::test_canonical_source_covers_every_token_group` observes that every token group resolves to concrete values.
- `PIPE-DESIGN-R013`: `tests/test_design_tokens.py::test_pages_theme_carries_the_material_tiers` observes the material tiers and a clean token sync in the committed stylesheet.
- `PIPE-DESIGN-R017`: `tests/test_design_tokens.py::test_the_explorer_surface_refuses_a_returned_literal_and_a_missing_reference` observes the structural explorer check: a planted colour literal in the template and a removed token reference each exit 1 naming the template, and the clean template exits 0.
