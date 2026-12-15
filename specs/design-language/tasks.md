# PIPE-DESIGN — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. The task number and the row ID are required.
`[P]` marks a task that may run in parallel. `[US1]` names the user story. Order tasks producer first.

- [x] T001 [US3] PIPE-DESIGN-R001 Author `templates/design-language/tokens.json` with the eight token groups: color, type, spacing, material, motion, floors, fallback, state.
- [x] T002 [P] [US3] PIPE-DESIGN-R001 Build `scripts/sync_design_tokens.py` sync/check on the `scripts/sync_mkdocs_theme.py` pattern, sharing the value-comparison helper with the gate.
- [x] T003 [US3] PIPE-DESIGN-R001 Add `tests/test_design_tokens.py::test_canonical_source_covers_every_token_group` and the sync/check contract tests.
- [x] T004 [P] [US1] PIPE-DESIGN-R002 Fill the color group: brand anchor `#04bd88` with foreground `#16251a`, dark pair `#f1f5eb`/`#121c17`, semantic colors; add the brand-pair contrast test.
- [x] T005 [P] [US1] PIPE-DESIGN-R003 Fill the material group: chrome, control, reading levels with blur, alpha, elevation and edge values per medium; add the levels test.
- [x] T006 [P] [US1] PIPE-DESIGN-R004 Fill the motion group: fast/context/panel durations, one easing, press 0.97/180 ms, reduced-motion rule; add the motion test.
- [x] T007 [P] [US2] PIPE-DESIGN-R005 Fill the fallback group: plain-CSS/opaque, no-color, static-renderer, forced-colors triggers per medium; add the fallback test.
- [x] T008 [P] [US2] PIPE-DESIGN-R006 Fill the floors group: 4.5:1 pairs, non-color status rule, focus, 44 px coarse targets, 40-column keyboard help, text sizing; add the floors test.
- [x] T009 [P] [US1] PIPE-DESIGN-R007 Fill the type and spacing groups: one type scale, one spacing scale, same-origin font rule, compact/comfortable density; add the scales test.
- [x] T010 [P] [US2] PIPE-DESIGN-R008 Fill the state group: seven states with distinct text and the interrupt rule; add the vocabulary test.
- [x] T011 [US3] PIPE-DESIGN-R016 Add `pipelines_hooks/design/tokens.py` and its `GATES` entry; wire the check into the shared gate set; add `tests/hooks/test_design_tokens.py::test_drift_fails_the_check` with a planted-violation case.
- [x] T012 [P] [US3] PIPE-DESIGN-R015 Add `tests/test_design_language_absorption.py::test_absorbed_rows_keep_ids_and_owning_families`.
- [ ] T013 PIPE-DESIGN-R010 Land the tuig conformance lane in the tuig repository: palette alignment, drift test, retained contrast and no-color proofs; first reference implementation.
- [ ] T014 [P] [US1] PIPE-DESIGN-R009 Land the overstory conformance lane: token audit against the source, material/preview proofs retained, seed acceptance debt proceeding in parallel.
- [x] T015 [P] [US1] PIPE-DESIGN-R011 Land the axil conformance lane: re-anchor the token source, regenerate, prove no diff.
- [x] T016 [P] [US1] PIPE-DESIGN-R013 Land the Pages theme lane: material tiers, brand anchor and motion rules in `extra.css`; byte-identical sync and strict build stay green.
- [ ] T017 [US1] PIPE-DESIGN-R012 Confirm the explorer reference equality and land the `PIPE-PAGES-R049/R050` `Depends:` wiring after this family is active on the default branch.
- [ ] T018 PIPE-DESIGN-R014 Keep the arbora-city lane deferred; revisit when the owner lifts the deferral; no engine change before then.
- [x] T019 PIPE-DESIGN-R001 Register the family: `specs/README.md` index row and bullet and declare its `Part:` line.
- [x] T020 PIPE-DESIGN-R001 Fill `checklists/requirements.md`, run the spec gates on every changed file, and land with `Spec:` trailers.
- [ ] T021 [US1] PIPE-DESIGN-R017 Redefine the design-tokens gate explorer surface as the structural derivation check over the published package and bind the planted-literal test.
