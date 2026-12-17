# Test contract — PIPE-RELEASE

Use public synthetic candidate manifests and CI/registry responses. Unit and workflow tests require no cluster or secrets; a real release supplies separate exact-run evidence.

| ID | Requirement | Test and expected result |
|---|---|---|
| P-1 | FR-001 | Valid A → B → C manifest validates source/digest fields. |
| N-1 | FR-001 | Duplicate, missing dependency, self edge, or cycle fails before publication. |
| N-2 | FR-001 | Floating tag, malformed digest, or provenance mismatch fails closed. |
| P-2 | FR-002 | Required exact-commit checks pass and mark only that candidate eligible. |
| N-3 | FR-002 | Missing, skipped, failed, or wrong-commit check blocks candidate and descendants. |
| P-3 | FR-003 | Stable order publishes A then B then C and records hosted CI. |
| N-4 | FR-003 | Failed predecessor CI prevents next push and retains partial receipt. |
| N-5 | FR-003 | Same-digest retry is idempotent; changed commit/digest cannot resume old receipt. |
| P-4 | FR-004 | Digest-pinned manifest exactly matches qualified mapping. |
| N-6 | FR-004 | Wrong or floating workload reference names workload and blocks readiness. |
| P-5 | FR-005 | Dry-run, parser, ordering, and negative tests run without infrastructure secrets. |

Contract tests inspect immutable workflow/action pins, source binding, least-privilege permissions, exact CI polling, and digest handoff. Real acceptance also records registry digest, hosted run IDs, reviewed consumer manifest commit, and deployment-owner runtime evidence. Run YAML, pytest, CCCC, jscpd, Dupehound, and KISS on implementation. Mocked tests never imply a green release.

## Kernel wheel completeness and dependency loops

`tests/test_wheel_kernel_completeness.py::test_release_bundle_blocks_missing_kernel_wheel` must fail the bundle when a platform wheel is absent. `tests/hooks/test_dependency_cycles.py::test_supply_chain_hook_blocks_dependency_loop` must exit 1 on a group loop.

## Project version consistency

| ID | Requirement | Test and expected result |
|---|---|---|
| T-PIPE-RELEASE-R006.1 | PIPE-RELEASE-R006.1 | Run `tests/hooks/test_project_version_sync.py::test_project_version_inventory`. Accept a complete three-role inventory; reject unknown roles, duplicate locations and missing role coverage. |
| T-PIPE-RELEASE-R006.2 | PIPE-RELEASE-R006.2 | Run `tests/hooks/test_project_version_sync.py::test_project_version_values`. Equal values pass; independently changing metadata, source, documentation or canonical current version fails at the exact location. |
| T-PIPE-RELEASE-R006.3 | PIPE-RELEASE-R006.3 | Run `tests/hooks/test_project_version_sync.py::test_project_version_hook_wiring`. The installed CLI and published hook select the same snapshot and fail on an inconsistent unchanged declared surface. |
| T-PIPE-RELEASE-R006.4 | PIPE-RELEASE-R006.4 | Run `tests/hooks/test_project_version_sync.py::test_project_version_refusals`. Missing, malformed or competing configs and ambiguous extraction exit 2; mismatches exit 1 and cannot produce a passing receipt. |
| T-PIPE-RELEASE-R006.5 | PIPE-RELEASE-R006.5 | Run `tests/hooks/test_project_version_sync.py::test_project_version_evidence`. Evidence identifies the exact checked Git bytes and all three roles; unchecked cases have no successful verdict. |
| T-PIPE-RELEASE-R006.6 | PIPE-RELEASE-R006.6 | Run `tests/hooks/test_project_version_sync.py::test_project_version_sync_cli`. Assert real dispatcher/hook exit codes, exact locations, snapshot isolation, all-surface bumping and unchanged caller files during gate checks. |
| T-PIPE-RELEASE-R005.7 | PIPE-RELEASE-R005.7 | Run `tests/hooks/test_role_extra_closure.py::test_role_extra_closure_model`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R005.8 | PIPE-RELEASE-R005.8 | Run `tests/hooks/test_role_extra_closure.py::test_role_extra_closure_behavior`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R005.9 | PIPE-RELEASE-R005.9 | Run `tests/hooks/test_role_extra_closure.py::test_role_extra_closure_wiring`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R005.10 | PIPE-RELEASE-R005.10 | Run `tests/hooks/test_role_extra_closure.py::test_role_extra_closure_refusal`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R005.11 | PIPE-RELEASE-R005.11 | Run `tests/hooks/test_role_extra_closure.py::test_role_extra_closure_evidence`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R005.12 | PIPE-RELEASE-R005.12 | Run `tests/hooks/test_role_extra_closure.py::test_role_extra_closure_cli`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.1 | PIPE-RELEASE-R001.1 | Run `tests/hooks/test_release_phase_progress.py::test_release_phase_progress_model`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.2 | PIPE-RELEASE-R001.2 | Run `tests/hooks/test_release_phase_progress.py::test_release_phase_progress_behavior`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.3 | PIPE-RELEASE-R001.3 | Run `tests/hooks/test_release_phase_progress.py::test_release_phase_progress_wiring`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.4 | PIPE-RELEASE-R001.4 | Run `tests/hooks/test_release_phase_progress.py::test_release_phase_progress_refusal`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.5 | PIPE-RELEASE-R001.5 | Run `tests/hooks/test_release_phase_progress.py::test_release_phase_progress_evidence`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.6 | PIPE-RELEASE-R001.6 | Run `tests/hooks/test_release_phase_progress.py::test_release_phase_progress_cli`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R006.7 | PIPE-RELEASE-R006.7 | Run `tests/hooks/test_version_inventory_completeness.py::test_version_inventory_completeness_model`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R006.8 | PIPE-RELEASE-R006.8 | Planned test (the file exists, the test does not yet): Run `tests/hooks/test_version_inventory_completeness.py::test_version_inventory_completeness_behavior`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R006.9 | PIPE-RELEASE-R006.9 | Run `tests/hooks/test_version_inventory_completeness.py::test_version_inventory_completeness_wiring`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R006.10 | PIPE-RELEASE-R006.10 | Run `tests/hooks/test_version_inventory_completeness.py::test_version_inventory_completeness_refusal`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R006.11 | PIPE-RELEASE-R006.11 | Run `tests/hooks/test_version_inventory_completeness.py::test_version_inventory_completeness_evidence`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R006.12 | PIPE-RELEASE-R006.12 | Run `tests/hooks/test_version_inventory_completeness.py::test_version_inventory_completeness_cli`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.7 | PIPE-RELEASE-R001.7 | Run `tests/hooks/test_major_upgrade_pre_pin.py::test_major_upgrade_pre_pin_model`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.8 | PIPE-RELEASE-R001.8 | Run `tests/hooks/test_major_upgrade_pre_pin.py::test_major_upgrade_pre_pin_behavior`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.9 | PIPE-RELEASE-R001.9 | Run `tests/hooks/test_major_upgrade_pre_pin.py::test_major_upgrade_pre_pin_wiring`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.10 | PIPE-RELEASE-R001.10 | Run `tests/hooks/test_major_upgrade_pre_pin.py::test_major_upgrade_pre_pin_refusal`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.11 | PIPE-RELEASE-R001.11 | Run `tests/hooks/test_major_upgrade_pre_pin.py::test_major_upgrade_pre_pin_evidence`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R001.12 | PIPE-RELEASE-R001.12 | Run `tests/hooks/test_major_upgrade_pre_pin.py::test_major_upgrade_pre_pin_cli`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R007.1 | PIPE-RELEASE-R007.1 | Run `tests/test_gates_pipeline_contract.py::test_gates_workflow_inputs_all_default`. Assert the stated contract through its declared boundary. `test_gates_workflow_forwards_optional_uv_cache_path` checks the empty default and the setup action input. |
| T-PIPE-RELEASE-R007.2 | PIPE-RELEASE-R007.2 | Run `tests/test_gates_pipeline_contract.py::test_gates_workflow_scopes_to_the_diff_and_caps_time`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R007.3 | PIPE-RELEASE-R007.3 | Run `tests/test_gates_pipeline_contract.py::test_require_tag_defaults_off_and_guards_the_publish_step`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R007.4 | PIPE-RELEASE-R007.4 | Run `tests/test_gates_pipeline_contract.py::test_require_tag_refuses_a_branch_ref_and_names_it`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R007.5 | PIPE-RELEASE-R007.5 | Run `tests/hooks/test_fast_tests.py::test_fast_tests_reports_no_affected_tests`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R007.6 | PIPE-RELEASE-R007.6 | Run `tests/hooks/test_fast_tests.py::test_fast_tests_runs_only_the_affected_subset`. Assert the stated contract through its declared boundary. |
| T-PIPE-RELEASE-R007.7 | PIPE-RELEASE-R007.7 | Run `test_a_release_version_bump_forces_no_crate_sweep`, `test_a_registry_dependency_bump_still_forces_the_full_sweep` and `tests/hooks/test_pr_test_scope.py::test_a_member_manifest_change_beyond_versions_maps_to_its_crate`. |
| T-PIPE-RELEASE-R007.8 | PIPE-RELEASE-R007.8 | Run `test_change_scope_classifies_each_fixture_diff` and `tests/hooks/test_change_scope.py::test_change_scope_writes_step_outputs_and_the_spec_skip_list`. Each fixture diff maps to its classes and scope. |
| T-PIPE-RELEASE-R007.9 | PIPE-RELEASE-R007.9 | Run `tests/test_gates_pipeline_contract.py::test_gates_workflow_routes_each_change_scope_to_its_gates` and `tests/hooks/test_change_scope.py::test_change_scope_keeps_every_hook_for_code_and_full_runs`. |
| T-PIPE-RELEASE-R007.10 | PIPE-RELEASE-R007.10 | Run `tests/hooks/test_change_scope.py::test_change_scope_refuses_and_falls_back_conservatively`. Each refusal exits 2. |
| T-PIPE-RELEASE-R007.11 | PIPE-RELEASE-R007.11 | Run `tests/test_gates_pipeline_contract.py::test_docs_only_paths_is_removed_for_the_default_scope`. |
| T-PIPE-RELEASE-R007.12 | PIPE-RELEASE-R007.12 | Run `tests/test_gates_pipeline_contract.py::test_gates_workflow_names_each_not_applicable_gate`. |
| T-PIPE-RELEASE-R008 | PIPE-RELEASE-R008 | Run `tests/test_python_sdist_output.py`; observe the sdist built, proven and uploaded with the wheel, the maturin sdist job covering its package, and the documented readiness rule. |

## Release records published to the engine

| Row | Proving test |
|---|---|
| T-PIPE-RELEASE-R010 | PIPE-RELEASE-R010 | Run the `test_source_build_allowance_*` and `test_published_package_cannot_be_its_own_source_build` tests in `tests/test_wheel_readiness.py`; observe the empty default, the named list, the refusals and the recorded receipt list. |
| T-PIPE-RELEASE-R011 | PIPE-RELEASE-R011 | Run `tests/test_connector_release_pipeline.py::test_connector_pr_workflow_is_fast_commit_stage_and_never_publishes`. Assert the commit-stage-only, 10-minute, no-publish contract. |
| T-PIPE-RELEASE-R011.1 | PIPE-RELEASE-R011.1 | Run `tests/test_connector_release_pipeline.py::test_default_branch_warms_the_scanner_cache_the_pr_gate_restores`. The connector pipeline warms the scanner cache on a default-branch push under the gate's key and path. |
| T-PIPE-RELEASE-R012 | PIPE-RELEASE-R012 | Run `tests/test_connector_release_pipeline.py::test_verification_fails_naming_the_missing_artifact`. Assert the step fails naming the missing tag or version. |
| T-PIPE-RELEASE-R013 | PIPE-RELEASE-R013 | Run `tests/hooks/test_release_standard.py`. Assert warn, strict generated-render and custom-path acceptance, disabled-job and exempt behavior. |
| T-PIPE-RELEASE-R014 | PIPE-RELEASE-R014 | Run the two bound tests in `tests/test_wheel_readiness.py`. Assert profiles overlap in time, the evidence keeps declared order, and the install command carries `--no-compile` beside `--no-cache-dir`. |
| T-PIPE-RELEASE-R015 | PIPE-RELEASE-R015 | Run `test_release_builds_use_one_persistent_builder`. Assert no per-job builder create or remove, every build attempt names the builder, and the cache arguments are unchanged. |
| T-PIPE-RELEASE-R016 | PIPE-RELEASE-R016 | Run `test_publish_action_persists_uv_cache_in_tool_cache`. Assert the step precedes every uv use and writes both variables under the tool cache. |

| T-PIPE-RELEASE-R012.1 | PIPE-RELEASE-R012.1 | Run `tests/test_public_wheel_guard.py` and `tests/test_container_pipeline_contract.py`; require exact committed and deterministic release-generated package inventory, bytes and public digest, stale pin refusal before network, nonconnector/custom-path refusal, and a main-release preflight before the builder/login/build while preserving the default release guard. Also require the explicit boolean repair input and original source SHA/epoch inputs to default false/empty, refuse non-dispatch/non-main/non-current-HEAD, missing or non-ancestor source, epoch mismatch, nonconnector or unpublished-wheel cases, build from the immutable source checkout, and keep PyPI verification read-only while the guarded repair may publish the container. |
| T-PIPE-RELEASE-R012.2 | PIPE-RELEASE-R012.2 | Run `tests/test_connector_release_pipeline.py::test_a_green_publish_that_published_nothing_fails`. A missing push digest, a missing version or a registry digest that differs from the pushed one fails the verification. |
| T-PIPE-RELEASE-R012.3 | PIPE-RELEASE-R012.3 | Run `tests/test_wait_for_pypi_version.py`. | Both indexes must list the exact version; a lagging simple index is waited out; at the deadline the failure names the lagging index. |

## Entries added for rows without a prior entry

| Test ID | Requirement | Expected observation |
|---|---|---|
| T-PIPE-RELEASE-R003 | PIPE-RELEASE-R003 | Verified by a build run whose steps complete via the real product build path rather than aborting early from an environment-sourcing error, and whose reproducibility check confirms byte-identical wheels across independent builds. |
| T-PIPE-RELEASE-R022 | PIPE-RELEASE-R022 | Test: `tests/test_delivered.py::test_each_failing_condition_blocks_delivered`. |
| T-PIPE-RELEASE-R023 | PIPE-RELEASE-R023 | Test: `tests/test_release_scope.py::test_p5_names_the_cross_source_scenario`. |
| T-PIPE-RELEASE-R024 | PIPE-RELEASE-R024 | Test: `tests/test_release_consumer_import.py::test_removed_symbol_fails_and_is_named` and `::test_missing_ceiling_is_reported`. |

## Entries added for rows without a prior entry

| Test ID | Requirement | Expected observation |
|---|---|---|
| T-PIPE-RELEASE-R019 | PIPE-RELEASE-R019 | Test: `tests/test_python_pipeline_contract.py::test_connector_release_pins_digests_before_publication_and_holds_no_key` asserts the step order, the job summary, and that no signing input, record step, record input or record script remains. |
| T-PIPE-RELEASE-R019.1 | PIPE-RELEASE-R019.1 | Run `tests/test_connector_source_stamp.py`: the happy stamp, the idempotent second run, the release's own stamps, and each refusal (dirty tree, unknown or unexpected commit, credentialed, non-public or missing remote, wrong tag). A wheel built from a stamped tree names the commit, the source and the tag in a form the consumer's `Project-URL` reader accepts. |
| T-PIPE-RELEASE-R019.2 | PIPE-RELEASE-R019.2 | Run `tests/test_connector_source_stamp.py::test_readiness_refuses_a_wheel_without_one_valid_commit` and its siblings. A wheel with no, a bare-digest, a foreign-repository, a malformed, an uppercase, a short or a duplicate `Commit` entry, or any Project-URL the index would refuse, is refused when the switch is set, and passes when it is not. |
| T-PIPE-RELEASE-R019.3 | PIPE-RELEASE-R019.3 | Run `tests/test_connector_source_stamp.py::test_one_script_writes_the_stamp_and_the_hosted_release_calls_it_once`. Exactly one file writes the entries and the workflow calls it once. |
| T-PIPE-RELEASE-R019.4 | PIPE-RELEASE-R019.4 | Run `tests/test_connector_source_stamp.py::test_a_wheel_that_installs_tests_and_scripts_is_refused` and its siblings. A wheel built by discovery without an include list, a stray single module, a missing declared package and a missing entry point are refused; a wheel with only its package passes. |
| T-PIPE-RELEASE-R020 | PIPE-RELEASE-R020 | Test: `tests/test_release_bundle_gate.py::test_bundle_with_open_rows_or_failed_scenario_stops`. |
| T-PIPE-RELEASE-R025.1 | PIPE-RELEASE-R025.1 | Test: `tests/test_release_scope.py::test_closure_follows_depends_on_and_contract_edges`. |
| T-PIPE-RELEASE-R025.2 | PIPE-RELEASE-R025.2 | Test: `tests/test_release_scope.py::test_train_order_is_topological_and_not_hard_coded`. |
| T-PIPE-RELEASE-R025.3 | PIPE-RELEASE-R025.3 | Test: `tests/test_release_scope.py::test_cycle_across_bundles_refuses_with_bundle_cycle`. |
| T-PIPE-RELEASE-R025.4 | PIPE-RELEASE-R025.4 | Test: `tests/test_release_plan.py::test_plan_is_deterministic_and_lists_rows_order_scenario_and_open_tasks`. |
| T-PIPE-RELEASE-R025.5 | PIPE-RELEASE-R025.5 | Test: `tests/test_release_plan.py::test_publish_posts_bundle_facts_and_plan_and_skips_without_endpoint`. |
| T-PIPE-RELEASE-R025.6 | PIPE-RELEASE-R025.6 | Test: `tests/test_release_bundle_gate.py::test_release_job_stops_on_bundle_cycle`. |
| T-PIPE-RELEASE-R025.7 | PIPE-RELEASE-R025.7 | Planned test (the file does not exist yet): Test: `tests/test_release_plan_served.py::test_published_plan_answers_rows_per_repository_through_ask` (L3, served). |
| T-PIPE-RELEASE-R026.1 | PIPE-RELEASE-R026.1 | Test: `tests/test_release_exit_gates.py::test_gate_table_with_a_missing_row_or_phase_fails`. |
| T-PIPE-RELEASE-R026.2 | PIPE-RELEASE-R026.2 | Test: `tests/test_release_exit_gates.py::test_final_gate_lists_open_connector_rows_and_unready_services`. |
| T-PIPE-RELEASE-R026.3 | PIPE-RELEASE-R026.3 | Test: `tests/test_release_exit_gates.py::test_final_gate_needs_a_passing_run_for_each_channel`. |
| T-PIPE-RELEASE-R026.4 | PIPE-RELEASE-R026.4 | Test: `tests/test_release_exit_gates.py::test_program_exit_gates_table_resolves_against_the_workspace` (L3, served). |
| T-PIPE-RELEASE-R027 | PIPE-RELEASE-R027 | Test: `tests/test_release_drift.py::test_an_unpublished_old_version_is_reported_with_a_normalized_name` and the five further tests of that file. |

## Entries added for rows without an entry

| Test ID | Requirement | Expected observation |
|---|---|---|
| T-PIPE-RELEASE-R002 | PIPE-RELEASE-R002 | Run `tests/test_release_version_guard.py::test_stale_version_under_new_tag_is_refused` and `tests/test_release_source.py::test_existing_tag_is_compared_to_frozen_source`. A stale version under a new tag, or a tag that points elsewhere than the frozen source, is refused before the build. |
| T-PIPE-RELEASE-R004 | PIPE-RELEASE-R004 | Rollup. The proof is its children `PIPE-RELEASE-R004.1` to `PIPE-RELEASE-R004.6`. |
| T-PIPE-RELEASE-R004.1 | PIPE-RELEASE-R004.1 | Run `tests/test_wheel_kernel_completeness.py::test_kernel_matrix_model_is_closed`. One cell per target and tag. |
| T-PIPE-RELEASE-R004.2 | PIPE-RELEASE-R004.2 | Run `tests/test_wheel_kernel_completeness.py::test_wheel_without_binary_is_missing`. The pure-Python wheel counts as missing. |
| T-PIPE-RELEASE-R004.3 | PIPE-RELEASE-R004.3 | Run `tests/test_wheel_kernel_completeness.py::test_aggregate_calls_kernel_gate`. `aggregate` raises on a missing cell. |
| T-PIPE-RELEASE-R004.4 | PIPE-RELEASE-R004.4 | Run `tests/test_wheel_kernel_completeness.py::test_missing_cell_refusal_lists_all_pairs`. Every absent pair is named. |
| T-PIPE-RELEASE-R004.5 | PIPE-RELEASE-R004.5 | Run `tests/test_wheel_kernel_completeness.py::test_receipt_records_kernel_cells`. `kernel_cells` equals the required set. |
| T-PIPE-RELEASE-R004.6 | PIPE-RELEASE-R004.6 | Run `tests/test_wheel_kernel_completeness.py::test_release_bundle_blocks_missing_kernel_wheel`. Exit 1 and no receipt file. |
| T-PIPE-RELEASE-R005.1 | PIPE-RELEASE-R005.1 | Run `tests/hooks/test_dependency_cycles.py::test_group_graph_model`. One node per group. |
| T-PIPE-RELEASE-R005.2 | PIPE-RELEASE-R005.2 | Run `tests/hooks/test_dependency_cycles.py::test_include_group_cycle_found`. A two-group loop is reported. |
| T-PIPE-RELEASE-R005.3 | PIPE-RELEASE-R005.3 | Run `tests/hooks/test_dependency_cycles.py::test_dependency_findings_include_loops`. A loop finding appears. |
| T-PIPE-RELEASE-R005.4 | PIPE-RELEASE-R005.4 | Run `tests/hooks/test_dependency_cycles.py::test_unparseable_manifest_is_not_a_pass`. A parse finding, not an empty pass. |
| T-PIPE-RELEASE-R005.5 | PIPE-RELEASE-R005.5 | Run `tests/hooks/test_dependency_cycles.py::test_loop_finding_lists_sorted_members`. Members are sorted. The loop count in the gate summary has no test yet (planned with the summary). |
| T-PIPE-RELEASE-R005.6 | PIPE-RELEASE-R005.6 | Run `tests/hooks/test_dependency_cycles.py::test_supply_chain_hook_blocks_dependency_loop`. Exit 1 and the rule name `SC-DEP-LOOP`. |
| T-PIPE-RELEASE-R001.13 | PIPE-RELEASE-R001.13 | Run `tests/hooks/test_connector_central.py::test_render_is_deterministic_and_driven_by_the_table` and the further render tests named in the row. Equal inputs give equal bytes and invalid tables refuse. |
| T-PIPE-RELEASE-R001.14 | PIPE-RELEASE-R001.14 | Run `tests/hooks/test_connector_central.py::test_container_workflow_renders_and_tags_by_sdk_version`. The SDK version reaches the build argument and the tag. |
| T-PIPE-RELEASE-R017 | PIPE-RELEASE-R017 | Run `tests/test_connector_release_pipeline.py::test_connector_pr_builds_the_image_only_when_a_container_input_changes`. The image check runs only for a container input change. |
| T-PIPE-RELEASE-R018 | PIPE-RELEASE-R018 | Run `tests/test_connector_pipeline.py::test_a_main_push_publishes_only_through_the_auto_tag_and_a_v_tag_publishes`. A main push publishes only the green new version auto-tag creates, and a `v*` tag publishes. |
| T-PIPE-RELEASE-R018.1 | PIPE-RELEASE-R018.1 | Run `tests/test_public_wheel_guard.py::test_public_wheel_verifies_the_tag_version_the_build_stamps`. The guard checks the version the tag stamps. |
| T-PIPE-RELEASE-R018.2 | PIPE-RELEASE-R018.2 | Run `tests/test_connector_pipeline.py::test_every_publish_needs_the_full_gate_on_the_tagged_commit`. Every publish job has `release-gate` among its needs and the gate runs the full main suite on the tag. |
| T-PIPE-RELEASE-R018.3 | PIPE-RELEASE-R018.3 | Run `tests/test_release_autotag.py` and `tests/test_connector_pipeline.py::test_a_green_version_bump_tags_and_publishes_in_the_same_run`. A new green version is tagged on the pushed commit and published in the same run; an existing tag, a published version, a lagging main and a concurrent tag are no-ops. |
| T-PIPE-RELEASE-R018.4 | PIPE-RELEASE-R018.4 | Run `tests/test_connector_pipeline.py::test_auto_tag_runs_only_after_every_check_of_the_commit_succeeded` , `tests/test_connector_pipeline.py::test_no_job_asks_for_a_permission_the_caller_does_not_grant` and `tests/test_release_autotag.py`. Job `auto-tag` needs `org-site` and `main` with success conditions; a commit with a failed, cancelled or timed-out check is never tagged. |
| T-PIPE-RELEASE-R021 | PIPE-RELEASE-R021 | Run `tests/test_release_scope.py::test_scope_closure_and_single_release_per_row`. Each row is in one release and the closure holds its dependencies. |
| T-PIPE-RELEASE-R028 | PIPE-RELEASE-R028 | Every child row. |
| T-PIPE-RELEASE-R028.1 | PIPE-RELEASE-R028.1 | Test: `tests/test_harness_bundle_proof.py::test_each_declared_profile_is_built_validated_and_deleted`. |
| T-PIPE-RELEASE-R028.2 | PIPE-RELEASE-R028.2 | Test: `tests/test_harness_bundles_gate.py::test_tracked_bundle_fails_and_a_declared_catalog_passes`. |
| T-PIPE-RELEASE-R028.3 | PIPE-RELEASE-R028.3 | Test: `tests/test_harness_bundle_proof.py::test_catalog_entries_must_be_command_or_pinned_package_sources`. |
| T-PIPE-RELEASE-R028.4 | PIPE-RELEASE-R028.4 | Test: `tests/test_harness_bundle_proof.py::test_release_job_runs_the_proof_before_publish` (L3). |
| T-PIPE-RELEASE-R007.15 | PIPE-RELEASE-R007.15 | Run `tests/test_gates_pipeline_contract.py::test_self_hosted_runner_keeps_hook_and_uv_caches_on_the_host`. A self-hosted runner with `CI_CACHE_ROOT` uses the host caches and skips the cache actions. |
| T-PIPE-RELEASE-R007.19 | PIPE-RELEASE-R007.19 | Run `tests/test_prune_ci_cache.py` and `tests/test_gates_pipeline_contract.py::test_persistent_runner_prunes_its_cache_root_and_keeps_scanners_under_it`. A root over its bound loses its oldest entries only, and the gates job prunes last. |
| T-PIPE-RELEASE-R007.17 | PIPE-RELEASE-R007.17 | Run `tests/hooks/test_pr_test_scope.py::test_shards_partition_the_full_test_file_set_exactly` and `tests/test_gates_pipeline_contract.py::test_full_suite_shards_run_every_shard_under_the_caller_grants`. The shards partition the test files exactly and job `tests` stays within the caller grants. |
| T-PIPE-RELEASE-R029 | PIPE-RELEASE-R029 | Every child row. |
| T-PIPE-RELEASE-R029.1 | PIPE-RELEASE-R029.1 | Run `tests/test_local_gate_standard.py::test_ci_standard_states_the_attested_local_gate`. The CI standard states the checks, the merge ref, the noise rule, the evidence and the privacy rule. |
| T-PIPE-RELEASE-R029.2 | PIPE-RELEASE-R029.2 | Run `tests/test_local_gate_standard.py::test_release_readiness_states_the_local_release_order`. The release reference states the precondition, the order and the hosted-only platforms. |
| T-PIPE-RELEASE-R029.3 | PIPE-RELEASE-R029.3 | Run `tests/test_release_version_guard.py::test_a_tag_published_after_its_commit_is_a_local_release` and its three sibling tests. A local release passes with `published=true`; a stale tag still fails; the hosted upload skips. |
| T-PIPE-RELEASE-R030 | PIPE-RELEASE-R030 | Run `tests/hooks/test_upgrade_test.py::test_a_failed_read_after_upgrade_blocks_the_release`. A failed read after upgrade exits 1 and a clean upgrade passes. |
| T-PIPE-RELEASE-R031 | PIPE-RELEASE-R031 | Run `tests/hooks/test_consumer_gate.py::test_a_failing_consumer_blocks_the_tag`. A failing consumer exits 1; all green passes. |
| T-PIPE-RELEASE-R032 | PIPE-RELEASE-R032 | Run `tests/hooks/test_candidate_sandbox.py::test_a_failed_smoke_step_blocks_publish`. A failed step exits 1; a digest mismatch exits 1. |
| T-PIPE-RELEASE-R033 | PIPE-RELEASE-R033 | Run `tests/hooks/test_npm_tag_version.py::test_tag_and_package_version_must_match_and_existing_versions_refuse` and `tests/workflows/test_npm_pipeline.py::test_the_lane_declares_its_inputs_and_publishes_only_on_a_tag`. A mismatched tag exits 1; an existing version exits 1; a branch run never publishes. |
| T-PIPE-RELEASE-R033.8 | PIPE-RELEASE-R033.8 | Run `tests/workflows/test_npm_pipeline.py::test_the_lane_runs_in_a_generated_package_directory_after_prepare`. Both jobs run `prepare` at the root before the install and default every run step to `working-directory`; the defaults are `.` and empty. |
| T-PIPE-RELEASE-R033.9 | PIPE-RELEASE-R033.9 | Run `tests/hooks/test_npm_tag_version.py::test_a_prefixed_package_releases_only_on_its_own_tag`: with prefix `jolt-wasm`, `jolt-wasm-v1.2.3` passes and `v1.2.3`, `other-v1.2.3` and `jolt-wasm-v1.2.4` refuse `TAG_VERSION_MISMATCH`; without a prefix `v1.2.3` still passes. | L1 |
| T-PIPE-RELEASE-R001.15 | PIPE-RELEASE-R001.15 | Run `tests/hooks/test_connector_image_targets.py::test_a_declared_target_renders_a_dockerfile_and_an_entrypoint`, `::test_target_render_is_deterministic_and_commits_nothing`, `::test_a_bad_target_table_refuses_before_any_file_is_written` and `::test_check_fails_a_committed_target_rendering`. A declared target renders its two files; every bad table refuses. |
| T-PIPE-RELEASE-R001.16 | PIPE-RELEASE-R001.16 | Run `tests/hooks/test_connector_image_targets.py::test_the_connector_pipeline_publishes_each_declared_target_after_the_primary_image` and `::test_the_container_pipeline_suffixes_every_tag_and_verifies_the_suffixed_tag`. The workflow wiring holds. |
| T-PIPE-RELEASE-R001.17 | PIPE-RELEASE-R001.17 | Run `tests/hooks/test_connector_image_targets.py::test_the_gui_runtime_dockerfile_verifies_the_archive_and_runs_non_root`, `::test_the_entrypoint_starts_the_display_directly_with_a_mode_switch`, `::test_the_entrypoint_falls_back_to_software_and_refuses_an_unknown_mode` and `::test_the_viewer_mode_is_rendered_only_when_declared` and `::test_every_file_the_runtime_user_reads_has_an_explicit_readable_mode`. The rendered image and entrypoint hold the stated contract. |
| T-PIPE-RELEASE-R007.18 | PIPE-RELEASE-R007.18 | Run `tests/hooks/test_fast_tests.py::test_fast_tests_deselects_browser_tests_and_runs_the_rest`, `::test_fast_tests_passes_when_only_browser_tests_are_affected`, `::test_the_marker_is_not_browser_alone_without_a_declared_expression`, `::test_fast_tests_honors_a_marker_declared_in_pytest_ini`, `::test_fast_tests_honors_a_marker_declared_in_pyproject`, `::test_fast_tests_parenthesizes_a_declared_or_expression` and `::test_the_declared_marker_follows_pytest_file_precedence`. A browser-marked test never runs in the hook; a diff affecting only browser tests exits 0 and says so; a repository that declares an addopts `-m` expression keeps it in the hook selection, composed as `(<declared>) and not browser`, and an expression holding `or` stays parenthesized. |

## Row test entries

- `PIPE-RELEASE-R033.6`: `tests/hooks/test_npm_tag_version.py::test_tag_and_package_version_must_match_and_existing_versions_refuse` observes that a tag that differs from the package version, or a published version, is refused.
- `PIPE-RELEASE-R002`: `tests/test_release_version_guard.py::test_matching_tag_passes` observes that a tag that differs from the package version, or a published version, is refused.
- `PIPE-RELEASE-R034.1`: Run `tests/test_release_train_version.py::test_the_dev_version_is_the_next_stable_base_plus_dev_n` and `::test_the_overlay_stamps_pep440_dev_versions_and_never_commits`. The dev version is the next stable base plus `.devN`, with the patch base when nothing bumps; the overlay keeps the repo's file sections and never commits or tags.
- `PIPE-RELEASE-R034.2`: Run `tests/workflows/test_release_train.py::test_plan_computes_the_kind_the_version_and_the_notes`. The plan job reads the kind from the conventional commits, computes the next version, writes the notes artifact and skips a version the index already serves.
- `PIPE-RELEASE-R034.3`: Run `tests/workflows/test_release_train.py::test_select_refuses_a_red_tip_and_a_batch_older_than_one_week`. Select refuses a red or unconcluded tip and an unreleased window older than the batch limit; the refusal names the one-week invariant.
- `PIPE-RELEASE-R034.4`: Run `tests/workflows/test_release_train.py::test_the_lane_declares_its_inputs_and_runs_only_when_called` and `::test_manage_version_false_hands_the_whole_record_to_the_caller`. The lane is workflow_call-only with typed inputs and fail-closed permissions; manage-version false leaves the bump, the tag and the push to the caller's publish command.
- `PIPE-RELEASE-R034.5`: Run `tests/workflows/test_release_train.py::test_the_cut_tags_only_after_the_bump_commit_is_green`. The cut's publish step carries `GH_TOKEN: github.token` and no secret, and the tag is pushed only after the bump commit's CI concluded green.
- `PIPE-RELEASE-R034.6`: `tests/hooks/test_version_agreement.py::test_the_connector_stamp_changes_every_place_through_autoversioner` observes that the project table, the lock file and the image pin carry the new version together, or none changes.
- `PIPE-RELEASE-R034.7`: `tests/hooks/test_version_agreement.py::test_version_agreement_names_the_place_that_drifted` observes that the gate exits 0 when the repository agrees and holds no retired bump file, and exits 1 with the named place or file otherwise.


## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-RELEASE-R034.1` |PIPE-RELEASE-R034.2: the version parser refuses a current version that is not MAJOR.MINOR.PATCH | n/a: the computation reads the repo's own bump config; nothing upstream | n/a: a pure function of the range; two runs of one range compute one version | n/a: one output string; no partial state exists | PIPE-RELEASE-R034.1: the same range always yields the same version; a re-upload of it is skipped by the publisher | n/a: no I/O, no clock | n/a: the computation holds no credential | n/a: a dev version never replaces a stable one; resolvers prefer the stable release |
| `PIPE-RELEASE-R034.2` |PIPE-RELEASE-R034.2: a kind of none or an index-served version skips the cut instead of failing a release | PIPE-RELEASE-R034.3: the green CI run of the SHA is the dependency; select refuses without it | PIPE-RELEASE-R034.3: two cuts of one sha meet the index check and the unique tag | PIPE-RELEASE-R034.5: a failed publish leaves no tag; the record path publishes before it tags | PIPE-RELEASE-R034.2: a re-dispatch of the same sha recomputes the same version and skips what the index serves | n/a: the computation waits on nothing | n/a: the workflow reads public run state with the run's own token | n/a: a published version is immutable; a rollback ships as a new version |
| `PIPE-RELEASE-R034.3` |n/a: the batch limit is a typed input; a window past it refuses with the invariant named | PIPE-RELEASE-R034.3: a red or unconcluded tip is the missing dependency and refuses the cut | n/a: the weekly schedule is serial; a manual re-run re-selects the current tip | PIPE-RELEASE-R034.4: a refused cut pushes nothing; the bump, tag and publish order leaves no partial release | PIPE-RELEASE-R034.3: the next weekly run re-selects; the index check skips a released version | PIPE-RELEASE-R034.4: the cut job timeout ceilings the CI wait; the wait loop's own deadline refuses the tag | n/a: reads are public; the write path is R034.4's | n/a: the lane holds no state to migrate; a missed week refuses rather than batches |
| `PIPE-RELEASE-R034.4` |n/a: workflow_call validates the input types; a bad ref fails the checkout loudly | PIPE-RELEASE-R034.4: the caller's permissions must cover the cut's writes; a refused push reports and never bypasses | PIPE-RELEASE-R034.4: the tip check refuses a cut whose branch moved after selection | PIPE-RELEASE-R034.4: the tag is pushed only after the bump commit's green verdict; a failed wait pushes no tag | PIPE-RELEASE-R034.2: a re-run re-selects and the plan skips an index-served version | PIPE-RELEASE-R034.4: the job timeout is a fixed ceiling above the default CI wait | PIPE-RELEASE-R034.5: the jobs' permissions are the ceiling the caller grants; the lane holds no stored credential | n/a: consumers reference the workflow by ref and move at their own pace |
| `PIPE-RELEASE-R034.5` |n/a: the publisher action validates the upload set; a non-distribution file fails the upload | PIPE-RELEASE-R034.1: the publisher needs the green run's artifacts; a run that built none publishes none | PIPE-RELEASE-R034.5: skip-existing makes a duplicate upload of one version a no-op | PIPE-RELEASE-R034.5: a failed upload publishes nothing; the next run retries the whole set | PIPE-RELEASE-R034.5: skip-existing plus the index's immutable versions make a retry safe | n/a: the publisher's own step timeout bounds the upload | PIPE-RELEASE-R034.5: the index trusts the workflow file's OIDC identity; no long-lived token exists to leak | n/a: the trust configuration lives index-side; a rollback ships as a new version |
| `PIPE-RELEASE-R019.1` |PIPE-RELEASE-R019.1: an inline `urls` key, a wrong tag or a malformed remote refuses before any write | PIPE-RELEASE-R019.1: no remote, no `HEAD` or an unreachable repository page refuses; nothing is assumed | n/a: the stamp reads one working tree that one build owns | PIPE-RELEASE-R019.1: every check precedes the single file write, so a refusal leaves `pyproject.toml` unchanged | PIPE-RELEASE-R019.1: a second run rewrites the same three entries and changes nothing | PIPE-RELEASE-R019.1: the public probe has a fixed timeout and a missing answer refuses | PIPE-RELEASE-R019.1: a credentialed or non-public remote is refused, so no credential or private address reaches a public wheel | n/a: a published version is immutable; a missing stamp ships as the next patch release |
| `PIPE-RELEASE-R019.2` |PIPE-RELEASE-R019.2: a missing, malformed, uppercase, short or duplicate `Commit` entry fails the check | n/a: the check reads only the wheel's own metadata | n/a: the check reads one wheel and the wheel is hashed before and after | PIPE-RELEASE-R019.2: a failed check stops the release before any upload | PIPE-RELEASE-R019.2: the check is a pure function of the wheel; a re-run gives the same verdict | n/a: a metadata read with no waiting | n/a: no credential takes part | n/a: the switch is off by default, so non-connector packages are unchanged |
| `PIPE-RELEASE-R019.3` |n/a: the shared command validates its own input | PIPE-RELEASE-R019.1: a release path without the command cannot build a stamped wheel and fails readiness | n/a: each release path builds its own tree | PIPE-RELEASE-R019.2: a path that skips the stamp fails the readiness check before upload | PIPE-RELEASE-R019.1: both paths are idempotent | n/a: no waiting | n/a: no credential takes part | n/a: one command serves both paths, so a change lands once |
| `PIPE-RELEASE-R019.4` |PIPE-RELEASE-R019.4: an unreadable `entry_points.txt` or a wheel without the connector entry point refuses | n/a: the check reads only the wheel | n/a: one wheel is read once | PIPE-RELEASE-R019.4: a refusal stops the release before any upload | PIPE-RELEASE-R019.4: the check is a pure function of the wheel's file list and entry points | n/a: a read of one archive | n/a: no credential takes part | PIPE-RELEASE-R019.4: a connector with a broad discovery setting ships its next patch release with an include list |
| `PIPE-RELEASE-R034.6` | PIPE-RELEASE-R034.7 (a malformed manifest is refused with a code) | n/a: autoversioner is a declared dependency | n/a: a gate reads the index once | PIPE-RELEASE-R034.6 (every file changes or none does) | PIPE-RELEASE-R034.6 (a repeated set changes nothing) | n/a: local files only | n/a: no principal is served | n/a: no stored state |
| `PIPE-RELEASE-R034.7` | PIPE-RELEASE-R034.7 (a malformed manifest is refused with a code) | n/a: autoversioner is a declared dependency | n/a: a gate reads the index once | PIPE-RELEASE-R034.6 (every file changes or none does) | PIPE-RELEASE-R034.6 (a repeated set changes nothing) | n/a: local files only | n/a: no principal is served | n/a: no stored state |
| `PIPE-RELEASE-R002` | n/a: the guard reads one package manifest | n/a: only the standard library is used | n/a: the guard reads files once | n/a: the guard writes nothing | n/a: the guard repeats with the same result | n/a: one registry lookup with a timeout | n/a: no principal is served | n/a: no stored state |
| `PIPE-RELEASE-R033.6` | n/a: the guard reads one package manifest | n/a: only the standard library is used | n/a: the guard reads files once | n/a: the guard writes nothing | n/a: the guard repeats with the same result | n/a: one registry lookup with a timeout | n/a: no principal is served | n/a: no stored state |
| `PIPE-RELEASE-R033.9` | n/a: the guard reads one package manifest | n/a: only the standard library is used | n/a: the guard reads files once | n/a: the guard writes nothing | n/a: the guard repeats with the same result | n/a: one registry lookup with a timeout | n/a: no principal is served | n/a: no stored state |
