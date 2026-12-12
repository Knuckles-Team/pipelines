# Test contract — PIPE-CONNSPEC

| ID | Requirement | Test and expected result |
|---|---|---|
| P-1 | FR-1 | The files named in PIPE-CONNSPEC-R001 to PIPE-CONNSPEC-R005 exist in this repository and the reference workflows call the reusable Pages workflow. |
| P-2 | FR-2 | For each connector, the check in each child requirement passes on its default branch. |
| N-1 | FR-2 | A connector missing any child is reported as SPECIFIED by the rollup, never as complete. |
| PIPE-CONNSPEC-R006 | `test_moved_retired_identity_uses_shared_status_parser` | A retired historical ID passes; two active misleading-prose variants fail. |

PIPE-CONNSPEC-R001 is also bound by tests/hooks/test_spec_landing_attribution.py: explicit declarations retain the actual commit SHA; pending siblings, prose-only mentions and none exemption reasons do not land. Range, shorthand and multiple-trailer cases remain supported. Existing spec-status tests retain legacy receipt idempotence and revert coverage.

PIPE-CONNSPEC-R001 also binds tests/hooks/test_spec_repository_identity.py: remote ownership corrects stale worktree names for new and legacy status files, live receipts survive migration and regeneration, and absent or ambiguous remotes retain safe fallback behavior.

PIPE-CONNSPEC-R001 also binds `test_verified_rollup_carries_its_childrens_evidence` in tests/hooks/test_spec_status.py. A rollup that reaches VERIFIED names its children's landing commits and bound tests. A LANDED rollup names their landing commits.

PIPE-CONNSPEC-R001 is also bound by the pending-merge tests in tests/hooks/test_spec_status.py. They assert actual landing SHAs and test bindings from both parents, exclude the `Spec: none` exemption and synthetic context from evidence, preserve HEAD/index/MERGE_HEAD, cover explicit-head use even with unresolved conflicts, and fail closed for default unresolved or worktree/index-mismatch cases.

## Requirement state read from the engine

| Row | Proving test |
|---|---|
| `PIPE-CONNSPEC-R009` | See each child. |
| `PIPE-CONNSPEC-R009.1` | `tests/hooks/test_engine_state.py::test_difference_names_rows` |
| `PIPE-CONNSPEC-R009.2` | `tests/hooks/test_engine_state.py::test_generator_and_engine_agree` |

PIPE-CONNSPEC-R011 binds tests/hooks/test_spec_standard_aliases.py: exact renumbering preserves historical landings and test bindings; historical and current trailer ranges pass. Active or retired source rows (including retired-first active duplicates), missing or retired targets, prose-only targets, chains, cycles and prefix collisions refuse. Unbound targets and unknown trailers still fail. Unlisted children do not inherit an exact alias. Existing alias tests continue to pass.

PIPE-CONNSPEC-R012 binds tests/hooks/test_goal_priority.py: Row-level Depends-on.
PIPE-CONNSPEC-R013 binds tests/hooks/test_goal_priority.py: Priority from competency questions.
PIPE-CONNSPEC-R014 binds tests/hooks/test_goal_priority.py: Priority, frontier, and unserved from the organization aggregate.
PIPE-CONNSPEC-R015 binds tests/hooks/test_goal_priority.py: Derived release bundles.
PIPE-CONNSPEC-R016 binds tests/test_architecture_delivery.py: Architecture page delivery views.

PIPE-CONNSPEC-R001 is also bound by `tests/hooks/test_spec_trailers.py::test_stale_push_base_excludes_unknown_trailer_already_in_origin_main` and `::test_stale_push_base_still_rejects_unknown_trailer_added_by_branch`. They prove current-main inherited IDs are ignored even with an older pushed-over base, while new branch trailers and current requirement bindings remain enforced.

## Entries added for rows without a prior entry

| Test ID | Requirement | Expected observation |
|---|---|---|
| T-PIPE-CONNSPEC-R001.1 | PIPE-CONNSPEC-R001.1 | Test: `tests/test_spec_trailers.py::test_dependency_only_bot_commit_passes` and `::test_bot_commit_touching_code_fails`. |
| T-PIPE-CONNSPEC-R001.2 | PIPE-CONNSPEC-R001.2 | `tests/hooks/test_spec_withdrawal.py`: a plan-only or task-reopening withdrawal of an ID unbound at the merge base and HEAD passes after code commits in the range; a binding at HEAD or the merge base, a missing plan reason, a checked or missing task, or any other path in the declaring commit fails with its own message; the binding-removal case is unchanged. |

## Entries added for rows without a prior entry

| Test ID | Requirement | Expected observation |
|---|---|---|
| T-PIPE-CONNSPEC-R004 | PIPE-CONNSPEC-R004 | Each named workflow file exists in its repository and calls `Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@main` with `spec_dashboard_enabled: true`. |

## Planned tests

These rows have no bound test yet. Each names the test that will prove it.

| Row | Planned test |
|---|---|
| `PIPE-CONNSPEC-R001.1` | `tests/hooks/test_spec_trailers.py::test_dependency_only_bot_commit_passes` and `::test_bot_commit_touching_code_fails` |
| `PIPE-CONNSPEC-R004` | `tests/test_core_reference_callers_pages.py::test_core_callers_enable_spec_dashboard` |
| `PIPE-CONNSPEC-R005` | `tests/test_core_reference_callers.py::test_core_development_skills_carry_delivery_contract_section`. This test is planned. |
| `PIPE-CONNSPEC-R157.2` | `tests/test_connector_consumer_remeasure_20261028.py::test_repository_manager_hook_row_qualifies` |
| `PIPE-CONNSPEC-R178` | `tests/test_connector_consumer_r178_r179.py::test_seismic_events_consumer_receipt` (planned): the bounded collector receipt for `seismic-events-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R178.1`, `PIPE-CONNSPEC-R178.2`, `PIPE-CONNSPEC-R178.3`, `PIPE-CONNSPEC-R178.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R179` | `tests/test_connector_consumer_r178_r179.py::test_flight_sources_consumer_receipt` (planned): the bounded collector receipt for `flight-sources-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R179.1`, `PIPE-CONNSPEC-R179.2`, `PIPE-CONNSPEC-R179.3`, `PIPE-CONNSPEC-R179.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R180` | `tests/test_connector_consumer_r180_r190.py::test_orbital_catalog_consumer_receipt` (planned): the bounded collector receipt for `orbital-catalog-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R180.1`, `PIPE-CONNSPEC-R180.2`, `PIPE-CONNSPEC-R180.3`, `PIPE-CONNSPEC-R180.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R181` | `tests/test_connector_consumer_r180_r190.py::test_maritime_ais_consumer_receipt` (planned): the bounded collector receipt for `maritime-ais-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R181.1`, `PIPE-CONNSPEC-R181.2`, `PIPE-CONNSPEC-R181.3`, `PIPE-CONNSPEC-R181.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R182` | `tests/test_connector_consumer_r180_r190.py::test_weather_observations_consumer_receipt` (planned): the bounded collector receipt for `weather-observations-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R182.1`, `PIPE-CONNSPEC-R182.2`, `PIPE-CONNSPEC-R182.3`, `PIPE-CONNSPEC-R182.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R183` | `tests/test_connector_consumer_r180_r190.py::test_wildfire_firms_consumer_receipt` (planned): the bounded collector receipt for `wildfire-firms-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R183.1`, `PIPE-CONNSPEC-R183.2`, `PIPE-CONNSPEC-R183.3`, `PIPE-CONNSPEC-R183.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R184` | `tests/test_connector_consumer_r180_r190.py::test_air_quality_consumer_receipt` (planned): the bounded collector receipt for `air-quality-connector` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R184.1`, `PIPE-CONNSPEC-R184.2`, `PIPE-CONNSPEC-R184.3`, `PIPE-CONNSPEC-R184.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R185` | `tests/test_connector_consumer_r180_r190.py::test_public_cameras_consumer_receipt` (planned): the bounded collector receipt for `public-cameras-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R185.1`, `PIPE-CONNSPEC-R185.2`, `PIPE-CONNSPEC-R185.3`, `PIPE-CONNSPEC-R185.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R186` | `tests/test_connector_consumer_r180_r190.py::test_earth_observation_consumer_receipt` (planned): the bounded collector receipt for `earth-observation-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R186.1`, `PIPE-CONNSPEC-R186.2`, `PIPE-CONNSPEC-R186.3`, `PIPE-CONNSPEC-R186.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R187` | `tests/test_connector_consumer_r180_r190.py::test_geo_news_consumer_receipt` (planned): the bounded collector receipt for `geo-news-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R187.1`, `PIPE-CONNSPEC-R187.2`, `PIPE-CONNSPEC-R187.3`, `PIPE-CONNSPEC-R187.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R188` | `tests/test_connector_consumer_r180_r190.py::test_transit_mobility_consumer_receipt` (planned): the bounded collector receipt for `transit-mobility-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R188.1`, `PIPE-CONNSPEC-R188.2`, `PIPE-CONNSPEC-R188.3`, `PIPE-CONNSPEC-R188.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R189` | `tests/test_connector_consumer_r180_r190.py::test_launches_consumer_receipt` (planned): the bounded collector receipt for `launches-mcp` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R189.1`, `PIPE-CONNSPEC-R189.2`, `PIPE-CONNSPEC-R189.3`, `PIPE-CONNSPEC-R189.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
| `PIPE-CONNSPEC-R190` | `tests/test_connector_consumer_r180_r190.py::test_static_infra_content_consumer_receipt` (planned): the bounded collector receipt for `static-infra-content` joins the fixture train once the connector's pull request merges and its Pages site publishes (the qualification style of `tests/test_connector_consumer_r168_177.py`); four leaf proofs, one per child: `PIPE-CONNSPEC-R190.1`, `PIPE-CONNSPEC-R190.2`, `PIPE-CONNSPEC-R190.3`, `PIPE-CONNSPEC-R190.4` — the `specs/` tree computes, the three spec hooks are listed, the Pages caller enables the dashboard, and the development skill carries the Delivery contract section. |
PIPE-CONNSPEC-R017 binds tests/hooks/test_spec_landing_attribution.py: a proved attribution lands and verifies the row; each refusal (non-hex, unreachable, no marker added, docs-only, marker removed, reverted) names the row and leaves it SPECIFIED; a trailer landing is kept beside an attribution.
PIPE-CONNSPEC-R018 binds tests/hooks/test_repository_identity.py: a `CITY-` row and a `Spec: CITY-` trailer resolve to `arbora-city`.
PIPE-CONNSPEC-R001.3 binds tests/hooks/test_spec_trailers_imported.py: imported commits with unknown IDs are excluded and counted; a bad local commit after the merge and the merge itself still fail; an unknown merge or parent sha, a non-parent, a non-merge, a first parent, a related parent and a wildcard entry are each refused with their code.

## Row test entries

- `PIPE-CONNSPEC-R191.1`: `tests/formal/test_formal_field.py::test_every_formal_row_names_one_theorem`: the theorem checks against the current model content; a planted malformed clause is rejected with FORMAL_CHECK_FAILED.
- `PIPE-CONNSPEC-R191.2`: `tests/formal/test_proof_bound_status.py::test_stale_proof_downgrades_the_row`: the theorem checks against the current model content; a planted VERIFIED without a current check is rejected with FORMAL_CHECK_FAILED. The gate's provision cases bind the row: an absent pinned toolchain is provisioned through `pipelines_hooks/formal/provision.py` and then checked; a provisioning that cannot complete refuses with FORMAL_PROVISION_FAILED and a nonzero exit.
- `PIPE-CONNSPEC-R191.3`: `tests/formal/test_spec_graph_laws.py::test_laws_hold_over_a_sample_tree`: the theorem checks against the current model content; a planted cyclic or contradictory tree is rejected with FORMAL_CHECK_FAILED.
- `PIPE-CONNSPEC-R192.1`: `tests/formal/test_status_lattice.py::test_computed_status_is_the_meet`: the theorem checks against the current model content; a planted non-monotone aggregation is rejected with FORMAL_CHECK_FAILED.


## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-CONNSPEC-R191.1` | n/a: malformed model content is refused by the toolchain pin before any theorem runs | n/a: the theorem has no row dependency; the rows it proves own their inputs | n/a: the field parse is a pure function in the model | n/a: a failed theorem fails the run; nothing partial lands | n/a: the check is deterministic over the model content | n/a: the check budget is set by the engine's formal-verification family | n/a: a gate and test surface with no tenant scope | PIPE-CONNSPEC-R191.1 (a behaviour change stales the verdict through the content-hash binding) |
| `PIPE-CONNSPEC-R191.2` | n/a: malformed model content is refused by the toolchain pin before any theorem runs | an absent toolchain is provisioned by the mechanism; a provisioning that cannot complete refuses with FORMAL_PROVISION_FAILED | n/a: the status computation is a pure function of the recorded checks | n/a: a failed theorem fails the run; nothing partial lands | n/a: the check is deterministic over the model content | n/a: the check budget is set by the engine's formal-verification family | n/a: a gate and test surface with no tenant scope | PIPE-CONNSPEC-R191.2 (a behaviour change stales the verdict through the content-hash binding) |
| `PIPE-CONNSPEC-R191.3` | n/a: malformed model content is refused by the toolchain pin before any theorem runs | n/a: the theorem has no row dependency; the rows it proves own their inputs | n/a: the laws are properties of the tree, not of an order | n/a: a failed theorem fails the run; nothing partial lands | n/a: the check is deterministic over the model content | n/a: the check budget is set by the engine's formal-verification family | n/a: a gate and test surface with no tenant scope | PIPE-CONNSPEC-R191.3 (a behaviour change stales the verdict through the content-hash binding) |
| `PIPE-CONNSPEC-R192.1` | n/a: malformed model content is refused by the toolchain pin before any theorem runs | n/a: the theorem has no row dependency; the rows it proves own their inputs | n/a: the aggregation is confluent in the model | n/a: a failed theorem fails the run; nothing partial lands | n/a: the check is deterministic over the model content | n/a: the check budget is set by the engine's formal-verification family | n/a: a gate and test surface with no tenant scope | PIPE-CONNSPEC-R192.1 (a behaviour change stales the verdict through the content-hash binding) |
