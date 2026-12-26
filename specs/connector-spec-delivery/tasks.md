# Tasks — PIPE-CONNSPEC

- Confirm the standard rows PIPE-CONNSPEC-R001 to PIPE-CONNSPEC-R005 against the core implementation.

- Limit new PIPE-CONNSPEC-R001 landing attribution to explicit declarations, with regression tests and preserved legacy receipt validation.

- PIPE-CONNSPEC-R006: preserve moved retired IDs using shared parsing; run positive and misleading-prose regressions.

- Refuse spec-status generation with incomplete shallow history before any writes; verify legacy and current receipts survive a full-history fetch while reverted and unreachable receipts are rejected.

- **PIPE-CONNSPEC-R009:** Requirement state read from the engine (rollup).
- **PIPE-CONNSPEC-R009.1:** Wiring.
- **PIPE-CONNSPEC-R009.2:** Hot-path proof.

- PIPE-CONNSPEC-R011: support explicit retired standard-ID aliases with current-row validation, preserved historical evidence and unchanged unknown/unbound trailer refusal.

- **PIPE-CONNSPEC-R012:** Row-level Depends-on.
- **PIPE-CONNSPEC-R013:** Priority from competency questions.
- **PIPE-CONNSPEC-R014:** Priority, frontier, and unserved from the organization aggregate.
- **PIPE-CONNSPEC-R015:** Derived release bundles.
- **PIPE-CONNSPEC-R016:** Architecture page delivery views.
- **PIPE-CONNSPEC-R017:** Credit the real landing commit of a delivered row.
- [ ] T001 PIPE-CONNSPEC-R001 Generated status with three hooks and four states.
- [ ] T002 PIPE-CONNSPEC-R001.1 Dependency-only automated commits pass the trailer check.
- [ ] T393 PIPE-CONNSPEC-R001.2 Never-bound evidence withdrawal.
- [ ] T003 PIPE-CONNSPEC-R002 Test binding forms.
- [ ] T007 PIPE-CONNSPEC-R006 Preserve retired identities across spec ownership moves.
- [ ] T008 PIPE-CONNSPEC-R007 CI checks changed prose.
- [ ] T009 PIPE-CONNSPEC-R175 Every repository ships one-command agent setup.
- [ ] T010 PIPE-CONNSPEC-R176 Every repository carries the standard tool-neutral AGENTS.md section.
- [ ] T011 PIPE-CONNSPEC-R177 The agent-contract check is warn-level first.
- [ ] T086 PIPE-CONNSPEC-R008 Canonical title determines generated spec identity.
- [ ] T087 PIPE-CONNSPEC-R009 Requirement state read from the engine (rollup).
- [ ] T088 PIPE-CONNSPEC-R009.1 Wiring.
- [ ] T089 PIPE-CONNSPEC-R009.2 Hot-path proof.
- [ ] T090 PIPE-CONNSPEC-R010 Binding suggester ranks existing tests for unverified rows.
- [ ] T091 PIPE-CONNSPEC-R011 Explicit retired standard-ID aliases.
- [ ] T092 PIPE-CONNSPEC-R012 Row-level Depends-on.
- [ ] T093 PIPE-CONNSPEC-R013 Priority from competency questions.
- [ ] T094 PIPE-CONNSPEC-R014 Priority, frontier, and unserved from the organization aggregate.
- [ ] T095 PIPE-CONNSPEC-R015 Derived release bundles.
- [ ] T096 PIPE-CONNSPEC-R016 Architecture page delivery views.
- [ ] T476 PIPE-CONNSPEC-R017 Credit the real landing commit of a delivered row through a proved attribution.
- [x] T394 PIPE-CONNSPEC-R018 Map the `CITY` prefix to arbora-city.
- [ ] T395 PIPE-CONNSPEC-R001.3 Imported-history boundary for `spec-trailers`.
- [ ] T396 PIPE-CONNSPEC-R178 Deliver `seismic-events-mcp` adopts the standard spec-delivery method and page.
- [ ] T401 PIPE-CONNSPEC-R179 Deliver `flight-sources-mcp` adopts the standard spec-delivery method and page.
- [ ] T406 PIPE-CONNSPEC-R180 Deliver `orbital-catalog-mcp` adopts the standard spec-delivery method and page.
- [ ] T411 PIPE-CONNSPEC-R181 Deliver `maritime-ais-mcp` adopts the standard spec-delivery method and page.
- [ ] T416 PIPE-CONNSPEC-R182 Deliver `weather-observations-mcp` adopts the standard spec-delivery method and page.
- [ ] T421 PIPE-CONNSPEC-R183 Deliver `wildfire-firms-mcp` adopts the standard spec-delivery method and page.
- [ ] T426 PIPE-CONNSPEC-R184 Deliver `air-quality-connector` adopts the standard spec-delivery method and page.
- [ ] T431 PIPE-CONNSPEC-R185 Deliver `public-cameras-mcp` adopts the standard spec-delivery method and page.
- [ ] T436 PIPE-CONNSPEC-R186 Deliver `earth-observation-mcp` adopts the standard spec-delivery method and page.
- [ ] T441 PIPE-CONNSPEC-R187 Deliver `geo-news-mcp` adopts the standard spec-delivery method and page.
- [ ] T446 PIPE-CONNSPEC-R188 Deliver `transit-mobility-mcp` adopts the standard spec-delivery method and page.
- [ ] T451 PIPE-CONNSPEC-R189 Deliver `launches-mcp` adopts the standard spec-delivery method and page.
- [ ] T456 PIPE-CONNSPEC-R190 Deliver `static-infra-content` adopts the standard spec-delivery method and page.
- [x] T461 [US1] PIPE-CONNSPEC-R191.1 model the status computation in `formal/models/spec-status-field.lean`, prove `st/formal_field_is_typed` under the pinned toolchain, and wire the bound test. Bound test: `tests/formal/test_formal_field.py::test_every_formal_row_names_one_theorem`.
- [x] T462 [US1] PIPE-CONNSPEC-R191.2 model the status computation in `formal/models/spec-status-proof.lean`, prove `st/verified_requires_current_proof` under the pinned toolchain, and wire the bound test. Bound test: `tests/formal/test_proof_bound_status.py::test_stale_proof_downgrades_the_row`.
- [x] T463 [US1] PIPE-CONNSPEC-R191.3 model the status computation in `formal/models/spec-graph-laws.lean`, prove `st/spec_graph_laws` under the pinned toolchain, and wire the bound test. Bound test: `tests/formal/test_spec_graph_laws.py::test_laws_hold_over_a_sample_tree`.
- [x] T464 [US1] PIPE-CONNSPEC-R192.1 model the status computation in `formal/models/spec-status-lattice.lean`, prove `st/status_computation_is_a_lattice` under the pinned toolchain, and wire the bound test. Bound test: `tests/formal/test_status_lattice.py::test_computed_status_is_the_meet`.
- [x] T465 [US1] PIPE-CONNSPEC-R191.2 The gate provisions the absent pinned toolchain under the data-dir elan home or refuses with FORMAL_PROVISION_FAILED; bind the provision, refusal, drifted-pin and untouched-registry cases to `tests/hooks/test_formal_proofs.py`.
- [x] T466 [US1] PIPE-CONNSPEC-R191.1 Declare the sha256 of every archive the formal mechanism downloads and runs — the per-platform bootstrap installer and the per-platform toolchain release — in `formal/toolchain.toml`, and refuse a byte mismatch with FORMAL_TOOLCHAIN_MISMATCH before executing anything.
- [x] T467 [US1] PIPE-CONNSPEC-R191.2 Provision from the verified archives: run the verified bootstrap binary under the data-dir elan home, link the verified toolchain archive as the pinned release, version-verify the installed binary, and bind the fake-archive, drift and idempotency cases to `tests/hooks/test_formal_proofs.py`.
- [ ] T468 [US1] PIPE-CONNSPEC-R193 Add the cross-connector use cases check to the spec-standard gate and bind its tests.
- [ ] T469 [US1] PIPE-CONNSPEC-R194 Add the two rule sections to the connector standard reference and bind the standard test.
- [ ] T470 [US1] PIPE-CONNSPEC-R195 Add the overlap search section (fewest connectors wins) to the connector standard reference and bind the standard test.
- [ ] T471 [US1] PIPE-CONNSPEC-R196 Bind the duplicate-ID refusal to `tests/hooks/test_spec_decomposition.py::test_duplicate_id_in_requirements_fires` and the clean pass to `::test_clean_spec_passes`.
- [ ] T472 [US1] PIPE-CONNSPEC-R197 State the fewest-connectors rule, the overlap test and the hard-cutover merge procedure in the Connectors row and a `## Connector consolidation` section of `reference/ecosystem-boundaries.md`, and bind the standard test.
- [ ] T473 [US1] PIPE-CONNSPEC-R198 Add the `## Merging overlapping connectors` section (hard cutover, RETIRED rows with pointers) to `reference/connector-surface.md` and bind the standard test.
- [ ] T474 [US1] PIPE-CONNSPEC-R199 Add the Overlap check refusal to the spec-standard gate (`pipelines_hooks/specs/overlap_check.py`) and bind its tests.
- [ ] T475 [US1] PIPE-CONNSPEC-R200 Ship the repository development skill under `skills/pipelines-development`.
- [ ] T477 PIPE-CONNSPEC-R001.4 A `Spec:` value separates IDs by commas, whitespace or a slash.
- [ ] T479 PIPE-CONNSPEC-R001.5 A rollup parent named in a trailer is proven by its children.
- [ ] T480 PIPE-CONNSPEC-R203 The status generator applies a demotion report: a failing bound test demotes a VERIFIED row to LANDED.
- [ ] T481 [US1] PIPE-CONNSPEC-R204 State the condensed MCP surface in `reference/connector-surface.md`.
- [ ] T482 [US1] PIPE-CONNSPEC-R205 The `connector-api-parity` member reads the served surface census (`pipelines_hooks/connector/api_parity.py`, `pipelines_hooks/connector/served_tools.py`).
- [ ] T481 PIPE-CONNSPEC-R202 The pinned prover toolchain moves to Lean 4.37.1.
- [x] T483 [US1] PIPE-CONNSPEC-R001.6 Leave withdrawn IDs out of a commit's landings, with a test.
