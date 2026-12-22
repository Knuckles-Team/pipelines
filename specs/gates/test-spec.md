# Test contract — PIPE-GATES

The tests live under `tests/hooks/` and run the published gate entry points, never a reimplementation.

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-001 | PIPE-GATES-R001 | Contract | The published gate configuration declaring all eight blocking gates. | The fast set is exactly `format`, `hygiene`, `secrets`, `types`, `tests-fast`. The full set is exactly the remaining three. The sets are disjoint and their union is the eight blocking gates. |
| T-002 | PIPE-GATES-R002 | Unit | A recorded product failure, no fix-forward task, and a re-run that passes or fails. | The decision is auto-revert. The record carries the gate ID, the changeset ID, the verdict, the failure class, the threshold, and the evidence digest. |
| T-003 | PIPE-GATES-R002 | Unit | A product failure with a fix-forward task inside 300 s, and an infrastructure failure whose re-run passes. | The decision is fix-forward in the first case and `infrastructure-rerun` in the second. Both records are complete and replayable. |
| T-004 | PIPE-GATES-R003 | Integration | One blocking gate on an engine-tree fixture and on an identical materialized checkout. | Both runs produce the same verdict and the same evidence digest. The tree run creates no checkout. |

## Negative and boundary cases

T-001 also fails a configuration missing one blocking gate or declaring a ninth. T-002 covers a task opened after the 300 s window, which auto-reverts, and an unavailable re-run, which auto-reverts and records the unavailability. T-003 covers a task opened at the window boundary, which auto-reverts, and an infrastructure failure whose re-run fails, which auto-reverts. An unknown failure class is refused. T-004 covers an empty prefix and a tree revision with no checkout available at all.

## Quality and release proof

Run `uv run --frozen python -m pytest -q` and the pre-commit and pre-push hook stages on the implementation. Record the revision, each command, and the pass or fail. A test in this repository is not served acceptance for the engine-side tree reads.

## Gate verdicts published to the engine

| Row | Proving test |
|---|---|
| `PIPE-GATES-R004` | See each child. |
| `PIPE-GATES-R004.1` | `tests/test_verdict_publish.py::test_gate_run_posts_one_verdict` |
| `PIPE-GATES-R004.2` | `tests/test_verdict_publish.py::test_fast_set_publishes_and_survives_endpoint_error` |
## Migration waves and the product-name check (R005, R006)

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-R006.1 | PIPE-GATES-R006.1 | Unit | A fixture migration ledger | `tests/hooks/test_migration_waves.py::test_wave_1_entry_and_exit` evaluates a fixture ledger and asserts each criterion. |
| T-R006.2 | PIPE-GATES-R006.2 | Unit | A fixture migration ledger | `test_wave_2_entry_and_exit` asserts the size bound and the per-repository exit. |
| T-R006.3 | PIPE-GATES-R006.3 | Unit | A fixture migration ledger | `test_wave_3_entry_and_exit` asserts the criteria. |
| T-R006.4 | PIPE-GATES-R006.4 | Unit | A fixture migration ledger | `test_wave_4_entry_and_exit` asserts the criteria. |
| T-R006.5 | PIPE-GATES-R006.5 | Unit | A fixture migration ledger | `test_wave_5_entry_and_exit` asserts the criteria. |
| T-R006.6 | PIPE-GATES-R006.6 | Unit | A fixture migration ledger | `test_wave_6_entry_and_exit` asserts the criteria. |
| T-R006.7 | PIPE-GATES-R006.7 | Unit | A fixture migration ledger | `test_wave_7_entry_and_exit` asserts the criteria and the two restores. |
| T-R005 | PIPE-GATES-R005 | Contract | Fixture spec trees with named products, identifiers and allowances | `tests/test_spec_third_party_names.py` asserts a finding for each named product, a pass for identifiers, code, links and standards, and the per-repository allowance. |

## Legacy concept migration (PIPE-GATES-R007)

`tests/hooks/test_no_legacy_concepts.py` runs the registered CLI and a subprocess entry point. Positive and adversarial fixtures assert the original regex across Python/Rust/Markdown, exact historical exclusions, tracked versus ignored/untracked input, and relative line diagnostics. Foreign worktrees with polluted repository and index selectors must still inspect the requested tree. Deleted files are absent source; unreadable files and unavailable repositories fail closed. `tests/hooks/test_catalogue.py` binds the same CLI to the published hook and manual self-run configuration. This optional migration invariant does not change the eight-gate landing partition.

## Metadata and static import checks (PIPE-GATES-R008, PIPE-GATES-R009)

`tests/hooks/test_lockfile_version_mirrors.py` exercises the registered CLI on
optional artifacts, literal and editable self entries, dynamic version fallback,
and accepted or drifting direct pins and ranges. It rejects a package-directory
root instead of silently inspecting its parent.

`tests/hooks/test_coupling.py` exercises consumer-declared module prefixes through
the registered CLI. Client imports pass; runtime and sibling UI imports fail with
path and line diagnostics, including in former adapter files. Malformed source,
missing policy and untracked-only packages refuse. Ambient Git selectors cannot
replace the target's index; untracked generated files are outside the scan.
These checks prove static AST behavior, not dynamic runtime isolation.

## Connector fleet name (PIPE-GATES-R010)

`tests/hooks/test_connector_name.py` builds a fixture connector in a temporary directory. It checks agreement, a disagreeing literal in `connector_sources.py` and in a call, a leftover manifest that is ignored, the undeclared warning, `--strict` and a non-connector repository.

## Connector GraphQL declaration (PIPE-GATES-R012)

`tests/hooks/test_connector_graphql.py` builds fixture repositories in a temporary directory. It checks the declared extra, the default warning and `--strict` failure, direct declarations, function-level imports, skipped tests and exempt repositories.
## Scion SDK capability conformance (PIPE-GATES-R013)

`tests/hooks/test_sdk_conformance.py` builds fixture repositories in a temporary directory. It checks each pattern and the row it cites, clean Scion SDK use, one finding per pinned package, the skipped paths, non-connector and Scion SDK repositories, the default warning and `--strict` failure.

## Connector surface audit (PIPE-GATES-R014)

`tests/hooks/test_connector_surface.py` builds fixture connectors, a fixture core ontology and a two-repository fleet in a temporary directory.

| Row | Test |
|---|---|
| `PIPE-GATES-R014.1` | `tests/hooks/test_connector_surface.py::test_complete_connector_has_no_gaps` |
| `PIPE-GATES-R014.2` | `tests/hooks/test_connector_surface.py::test_action_routed_tools_and_action_dispatch_are_gaps`, `tests/hooks/test_connector_surface.py::test_no_tools_and_no_resources_are_gaps` |
| `PIPE-GATES-R014.3` | `tests/hooks/test_connector_surface.py::test_prompts_must_be_complete_agent_definitions`, `tests/hooks/test_connector_surface.py::test_a_connector_needs_an_operator_prompt`, `tests/hooks/test_connector_surface.py::test_every_business_role_needs_a_business_role_prompt` |
| `PIPE-GATES-R014.4` | `tests/hooks/test_connector_surface.py::test_orphans_and_imports_of_core_are_ontology_gaps`, `tests/hooks/test_connector_surface.py::test_without_parent_files_the_core_namespace_is_the_parent` |
| `PIPE-GATES-R014.5` | `tests/hooks/test_connector_surface.py::test_missing_contract_parts_are_gaps`, `tests/hooks/test_connector_surface.py::test_no_declarations_lists_every_missing_part_and_tool` |
| `PIPE-GATES-R014.6` | `tests/hooks/test_connector_surface.py::test_unlinked_prompt_skill_and_tool_are_link_gaps`, `tests/hooks/test_connector_surface.py::test_a_contributor_skill_needs_no_link`, `tests/hooks/test_connector_surface.py::test_contracts_declared_as_turtle_count` |
| `PIPE-GATES-R014.7` | `tests/hooks/test_connector_surface.py::test_incomplete_data_location_is_a_gap` |
| `PIPE-GATES-R014.8` | `tests/hooks/test_connector_surface.py::test_connector_standard_runs_the_surface_member` |
| `PIPE-GATES-R014.9` | `tests/hooks/test_connector_surface.py::test_fleet_census_reads_refs_without_touching_worktrees` |
| `PIPE-GATES-R014.10` | `tests/hooks/test_connector_surface.py::test_the_published_standard_names_every_checked_part` |
| `PIPE-GATES-R014.11` | `tests/hooks/test_connector_surface.py::test_the_surface_member_checks_the_served_tool_list`, `tests/hooks/test_connector_surface.py::test_a_server_that_does_not_build_is_unavailable_not_empty` |
| `PIPE-GATES-R014.12` | `tests/hooks/test_connector_surface.py::test_declared_upstream_tools_count_as_registered_tools`, `tests/hooks/test_connector_surface.py::test_declared_upstream_tools_are_validated_like_registered_ones`, `tests/hooks/test_connector_surface.py::test_an_undeclared_proxy_connector_still_has_no_tool` |
| `PIPE-GATES-R014.13` | `tests/hooks/test_connector_surface.py::test_undeclared_destructive_tool_and_own_guard_knob_are_gaps` |
| `PIPE-GATES-R014.14` | `tests/hooks/test_connector_surface.py::test_a_content_only_connector_needs_skills_ontology_and_shapes_but_no_tool_surface`, `tests/hooks/test_connector_surface.py::test_a_content_only_connector_that_serves_a_tool_is_a_gap`, `tests/hooks/test_connector_surface.py::test_a_refused_connector_declaration_is_a_gap_and_the_full_profile_applies` |
| `PIPE-GATES-R014.15` | `tests/hooks/test_connector_surface.py::test_vendored_paths_and_skill_folder_files_are_not_stray_skills`, `tests/hooks/test_connector_surface.py::test_a_vendored_path_must_exist_stay_inside_and_leave_the_package_checked`, `tests/hooks/test_connector_skills.py::test_vendored_paths_leave_the_path_check_and_codespell` |
| `PIPE-GATES-R014.16` | `tests/hooks/test_connector_surface.py::test_geospatial_hints_resolve_against_the_geospatial_ontology`, `tests/hooks/test_connector_surface.py::test_an_unresolved_or_missing_geospatial_hint_is_a_gap` |

## Hook cache and symlink snapshots (PIPE-GATES-R011)

`tests/hooks/test_jscpd_snapshot.py` commits a package manifest and a root symlink to it. The snapshot keeps the target and skips the link.

## Connector ontology orphan mapping (PIPE-GATES-R015)

`tests/hooks/test_ontology_orphan_map.py` builds a fixture parent ontology and connector ontologies in a temporary directory. It checks the exact, head-noun and synonym signals, the generic-class rule, a synonym entry that names a parent class the ontology lacks, the new-parent candidate, the override check, the `apply` output and its idempotence, and deterministic output.

## Ontology graph check (PIPE-GATES-R016)

`tests/hooks/test_ontology_graph_check.py` builds small fixture ontologies, a `connector_sources.py` declaration. It checks that every finding code fires, the parse error file, the orphan chain length, the dangling file and line, the island pack, the mapping and ingest checks, the conflicts, the competency question hops, the owner grouping of the fix plan, determinism, the exit codes with `--warn`, and the command against a temporary git repository.

The module-graph tests (PIPE-GATES-R016.1 to R016.3) cover an import-only module, an individuals-only module and the fixture-directory path rule.

The ontology codemod (`connector-ontology-map fix`, PIPE-GATES-R016.6 to R016.9) is tested on fixture packs in `tests/hooks/test_ontology_codemod.py`: one test per rule family, idempotence, input-order independence, the projected finding counts, the dry-run command, Medulla `skos:altLabel` matching with a shared alias sent to review, the override table, prefix-preserving rewrites with a `schema.org` fixture, and the refusal to write a file that does not re-parse. The manifest-cut codemod (`connector-ontology-map migrate`, PIPE-GATES-R016.10 to R016.16) is tested on a fixture connector in `tests/hooks/test_connector_migrate.py`: one test per transform, idempotence and determinism, and the review contract. R016.4 and R016.5 are in `tests/hooks/test_ontology_graph_check.py`.

## Planning mechanisms

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-028 | PIPE-GATES-R028 | Unit | A touched spec whose `plan.md` lacks template sections, and an untouched one. | Fails for the touched spec, advisory for the untouched one. |
| T-029 | PIPE-GATES-R029 | Unit | A spec with a row lacking a task or a test, an orphan label and an open marker in `plan.md`. | Each is a finding; failing only when the change adds the row or touches the file. |
| T-030 | PIPE-GATES-R030 | Unit | A checklist with an unchecked item, and one fully checked. | The first is a finding; the second is clean. |
| T-031 | PIPE-GATES-R031 | Unit | The constitution, and a copy with a missing plan check or a cited path that does not exist. | The constitution is clean; each defect is a finding. |
| T-032 | PIPE-GATES-R032 | Unit | A constitution whose limits table or hook list differs from the configs, and a hook ID the catalogue lacks. | `--check` exits 1 and writes nothing; the render fails on the unknown ID. |
| T-033 | PIPE-GATES-R033 | Unit | The repository template and the organization constitution version. | The template names the same version and links the organization file. |

## Graph automation mechanisms

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-034 | PIPE-GATES-R004.3 | Unit | Fixture inputs named by the row. | `tests/hooks/test_states_publish.py::test_row_and_task_states_publish_with_the_verdict` passes and shows the observation the row states. |
| T-035 | PIPE-GATES-R004.4 | Unit | Fixture inputs named by the row. | `tests/hooks/test_states_publish.py::test_status_main_publishes_and_skips_without_endpoint` passes and shows the observation the row states. |
| T-036 | PIPE-GATES-R004.5 | Unit | Fixture inputs named by the row. | `tests/hooks/test_states_agree.py::test_mismatch_names_each_row_and_side` passes and shows the observation the row states. |
| T-037 | PIPE-GATES-R004.6 | Served L3 | Fixture inputs named by the row. | `tests/hooks/test_states_publish_served.py::test_spec_hook_publishes_states_through_arbora_to_the_engine` passes and shows the observation the row states. |
| T-038 | PIPE-GATES-R034.1 | Unit | Fixture inputs named by the row. | `tests/hooks/test_contract_coverage.py::test_contract_without_a_required_line_or_section_is_a_finding` passes and shows the observation the row states. |
| T-039 | PIPE-GATES-R034.2 | Unit | Fixture inputs named by the row. | `tests/hooks/test_contract_coverage.py::test_uncovered_citation_fails_for_touched_spec_and_warns_for_untouched` passes and shows the observation the row states. |
| T-040 | PIPE-GATES-R034.3 | Unit | Fixture inputs named by the row. | `tests/hooks/test_contract_coverage.py::test_spec_group_runs_contract_coverage` passes and shows the observation the row states. |
| T-041 | PIPE-GATES-R034.4 | Unit | Fixture inputs named by the row. | `tests/hooks/test_contract_coverage.py::test_dangling_and_duplicate_contracts_are_findings` passes and shows the observation the row states. |
| T-042 | PIPE-GATES-R034.5 | Served L3 | Fixture inputs named by the row. | `tests/hooks/test_contract_coverage_served.py::test_hook_refuses_uncovered_seam_and_engine_reads_the_covered_one` passes and shows the observation the row states (planned until the served engine ingest exists). |
| T-043 | PIPE-GATES-R035 | Unit | The repository tree, and a tree with `specs/_template/`. | The seven templates exist; the directory is a finding. |
| T-044 | PIPE-GATES-R036 | Unit | An empty repository, then the sync script, then a drifted copy. | Check fails, write succeeds, check passes, drift fails without writing. |
| T-045 | PIPE-GATES-R037 | Unit | A copy with a missing, a changed and an unknown template. | Each is an advisory finding (exit 0); the check is a published hook and the wheel declares the package. |
| T-046 | PIPE-GATES-R038 | Unit | Upper-case, underscore and allowlisted names under `specs/`. | Only the non-allowlisted names are findings; untouched ones are advisory. |
| T-047 | PIPE-GATES-R039 | Unit | A numeric-prefixed directory and a misplaced plan, template and constitution. | Each is a finding. |
| T-048 | PIPE-GATES-R040 | Unit | The constitution. | Article XXII is traced and the version is at least 1.1.0. |
| T-049 | PIPE-GATES-R041 | Unit | A plan with a seam, with and without a contract document. | The missing or incomplete document is a finding. |
| T-050 | PIPE-GATES-R042 | Unit | A row naming new classes and tables, with and without `data-model.md`. | The missing file is a finding. |
| T-051 | PIPE-GATES-R043 | Unit | A `served` row, with and without `quickstart.md`. | The missing file is a finding; a quoted word is not. |
| T-052 | PIPE-GATES-R044 | Unit | A plan with and without unknowns, and a spec without a checklist. | Each mismatch is a finding that fails per touch. |
| T-053 | PIPE-GATES-R045 | Unit | Rows with and without a caller chain, a Shape sentence, a test and with TBD. | Each gap is a finding that fails only for an added row. |
| T-054 | PIPE-GATES-R046 | Unit | A conforming plan and one plan per failure type: heading, order, empty section, placeholder, unknown ID, broken link. | Each failure prints path:line: message and exits 1; the conforming plan exits 0. |
| T-054.1 | PIPE-GATES-R046.1 | Unit | A foreign ID in any section with a fixture index; an unknown foreign ID; no index with a foreign ID; no foreign ID and no index. | Resolvable passes; unknown prints `unknown ID <ID> (owner <repo>)`, exit 1; missing index exits 2 CANNOT RUN; no foreign ID runs clean. |
| T-055 | PIPE-GATES-R016.116.1 | Unit | Every workflow and template, and `reference/ci-standard.md`. | No file calls a merge or an auto-merge request. The CI standard states owner-only merge for platform pull requests. | |
| T-056 | PIPE-GATES-R016.116.2 | Unit | Every workflow and template, and `scripts/apply_repo_ci_settings.sh`. | No gate job has an actor or author condition. The ruleset holds no bypass actor. | |
| T-057 | PIPE-GATES-R047 | Unit | The job script run with each marker, a clean title and body, and the caller aggregate. | A marker in the title or body exits 1; clean text exits 0; the caller `CI required` needs `gates`. | |
| T-058 | PIPE-GATES-R048 | Unit | Fake API responses for good, old-check, extra-check and archived repositories. | The audit lists each drift, skips archived and excluded repositories, exits 1 and only reads. | `tests/test_ruleset_audit.py` |

## Reusable workflow gates and coverage refusal (PIPE-GATES-R017 to R021, R049)

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-059 | PIPE-GATES-R017 | Integration | A manifest with one entry that selects no test and one entry whose test fails. | Both entries exit non-zero; the empty entry reports `ZERO_SELECTED_TESTS`; every selected name reaches the job summary. |
| T-060 | PIPE-GATES-R018 | Unit | One spec text that repeats a worker policy value outside a citing row and one that cites the owning rows. | The first text fails and names the value; the second passes. |
| T-061 | PIPE-GATES-R019 | Integration | A fixture graph-loaded workflow, then the same output with one changed byte. | The matching readback passes; the tampered output fails on the digest. |
| T-062 | PIPE-GATES-R020 | Integration | A manifest with a failing entry and an entry with an unreviewed difference, then a clean manifest. | The first two exit non-zero; the clean manifest passes. |
| T-063 | PIPE-GATES-R021 | Integration | A fixture crate with a compile error, one with a clippy warning and a clean crate. | The first two fail; the clean crate passes. |
| T-064 | PIPE-GATES-R049.1 | Unit | An evidence file with percent, revision and tool, and one without a tool. | The first parses; the second is refused. |
| T-065 | PIPE-GATES-R049.2 | Unit | Baseline 80.00 with candidates 79.99, 80.00 and 80.01. | 79.99 exits 1 and names both values; the other two exit 0. |
| T-066 | PIPE-GATES-R049.3 | Unit | The `GATES` table and `.pre-commit-hooks.yaml`. | `coverage-decrease` is a published hook that resolves to its module. |
| T-067 | PIPE-GATES-R049.4 | Unit | No baseline, no candidate, and a baseline revision that is not an ancestor. | The first two exit 2 with `CANNOT RUN`; the third exits 1. |
| T-068 | PIPE-GATES-R049.5 | Unit | The same proposal twice. | Both runs print the same bytes with both revisions and both percentages. |
| T-069 | PIPE-GATES-R049.6 | Integration | A fixture repository whose candidate revision lowers coverage, run through `pipelines_hooks.cli.main`. | Exit 1 and the output names both percentages. |
| T-070 | PIPE-GATES-R060 | Unit | Workflow files with masked and honest test and cleanup steps. | A masked test or check step exits 1 and names the step. Honest steps and masked cleanup exit 0. |
| T-072 | PIPE-GATES-R062 | Unit | Fake API responses for held and unheld pull requests, armed and unarmed. | An armed held pull request is listed. The audit exits 1 and writes nothing. |
| T-073 | PIPE-GATES-R063 | Unit | The job script run with a head ref that has a merged pull request and with a new one. | The reused branch exits 1 and names the earlier pull request. A new branch exits 0. |
| T-074 | PIPE-GATES-R064 | Unit | A fixture workspace manifest and the workflow definition. | Each unit has one job with `--all-features` and `-p`. One failing unit fails the aggregate. |
| T-075 | PIPE-GATES-R065 | Unit | A fixture repository whose test command collects nothing, and one that collects a test. | Zero suites exits 1 and names the command. One suite exits 0. |
| T-076 | PIPE-GATES-R066 | Contract | The hook catalogue and the tests directory. | Every hook has a planted-violation test, or the missing hook ids are listed and the test fails. |
| T-077 | PIPE-GATES-R067 | Unit | A diff that renames a serialized variant, with and without a golden file change. | A stale golden file exits 1 and names the rename. A recomputed file exits 0. |
| T-078 | PIPE-GATES-R068 | Unit | The constitution file and the template. | The link, the article, the version and the template version all hold. |
| T-079 | PIPE-GATES-R070 | Unit | A fixture repository with a toolchain file, a slot definition whose cache sits inside the checkout, and one on a network mount. | The matching definition exits 0. The in-checkout cache and the network mount each exit 1 and name the path. A toolchain mismatch names the pin. |
| T-080 | PIPE-GATES-R071 | Unit | One configuration fixture rendered for each runtime. | Each runtime output names the same image, slot count, cache root and budget. The Kubernetes output has minimum runners 0 and a local volume per node. A missing field exits 1 and names it. |
| T-081 | PIPE-GATES-R072 | Unit | A fake runtime adapter with two slots, one held. | Status lists both slots with the held lock, sizes, free disk and toolchains. Up primes both at the head commit and fails naming a slot with too little disk. |
| T-082 | PIPE-GATES-R073 | Unit | A fake runtime adapter with one held slot and a second host that fails an install. | Down without force exits 1 naming the slot. Forced down marks all disabled and empties the caches. Upgrade installs on each host and names the failing host. |
| T-083 | PIPE-GATES-R074 | Unit | Workflow fixtures with fork routing and a release secret on a warm-slot job, and a target directory over its budget. | The violating workflows exit 1 naming the job. A compliant workflow exits 0. The over-budget target shrinks below the budget. |
| T-084 | PIPE-GATES-R075 | Unit | Recorded timing fixtures just under and just over each limit. | Under-limit timings exit 0. Each over-limit timing exits 1 and names the measurement. |

## Gates moved from the repository governance spec (PIPE-GATES-R076 to R084)

Each row names its served test in `requirements.md`. The rows marked planned add the test beside the existing hook tests.

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-085 | PIPE-GATES-R076 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-086 | PIPE-GATES-R077 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-087 | PIPE-GATES-R078 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-088 | PIPE-GATES-R079 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-089 | PIPE-GATES-R080 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-090 | PIPE-GATES-R081 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-091 | PIPE-GATES-R082 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-092 | PIPE-GATES-R083 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |
| T-093 | PIPE-GATES-R084 | Integration | The fixture named in the row's test. | The gate verdict and exit code match the row. |

## Explicit state machines (PIPE-GATES-R085 to R086)

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-094 | PIPE-GATES-R085 | Unit | The organization constitution and the vended template. | Article XXXI states each rule, carries one plan check, and both files name version 1.8.0 or later. |
| T-095 | PIPE-GATES-R086 | Integration | The fixture corpora, Rust and Python: two assigners, a string compare, lifecycle flags, a machine without refusal tests, and a compliant machine. | Each violating fixture exits 1 naming file, line, type, code and rule; the compliant fixture exits 0. |
| T-096 | PIPE-GATES-R086.1 | Unit | Hand-built `Machine` records, one per rule and one compliant. | Each rule yields its code; the compliant record yields none. |
| T-097 | PIPE-GATES-R086.2 | Unit | Python source snippets for each declared form and each assignment form. | The reader builds the expected `Machine` fields. |
| T-098 | PIPE-GATES-R086.3 | Unit | Rust source snippets for each declared form and each assignment form. | The reader builds the expected `Machine` fields; a parse error exits 2. |
| T-099 | PIPE-GATES-R086.4 | Unit | A declared machine and test files with and without a test for each edge. | A missing edge or refusal test yields a finding that names it. |
| T-100 | PIPE-GATES-R086.5 | Integration | A git index with staged and unstaged fixture files, and the hook file. | Staged mode reports only touched types; census reports the whole tree; exit codes are 0, 1 and 2. |
| T-101 | PIPE-GATES-R086.6 | Unit | A pack with a state class that extends the core class, and one that does not. | The unrolled class is reported with `SM-ONTOLOGY-NOT-CORE-ROLLED`; the rolled class passes. |
| T-103 | PIPE-GATES-R087 | Unit | The organization constitution. | Articles XI and XXV carry each principle phrase. |
| T-102 | PIPE-GATES-R088 | Integration | A git repository fixture with a layers policy and imports that go downward, upward, into a private module, from an unlayered unit and around a cycle. | The downward import passes; each other case exits 1 naming file, line and rule. |
| T-104 | PIPE-GATES-R089 | Integration | A fixture environment repository with a thin wrapper, a behaviour-encoding script and a data file. | Only the behaviour-encoding script exits 1, naming the file. |
| T-105 | PIPE-GATES-R090 | Unit | The spec standard file. | The section names all seven design answers and the analysis finding. |
| T-116 | PIPE-GATES-R091 | Integration | A git fixture with a registry-only tree, a git dependency, an escaping path dependency and a git+ lock source. | The registry-only tree passes; each other case exits 1. |
| T-117 | PIPE-GATES-R092 | Integration | A git fixture with a non-Rust change, escaping and absolute paths and a floating toolchain channel. | The non-Rust change exits 0; the paths and the floating channel exit 2. |
| T-118 | PIPE-GATES-R093 | Unit | A deny configuration and ledger with a matched, an unledgered and a stale entry, plus expired, unjustified and far-horizon lines. | Each mismatch is a finding; the unreadable lines are rejected; a missing version pin exits 2. |
| T-119 | PIPE-GATES-R097 | Unit | Response models with marked and unmarked secret fields, an input model, schemas with marks, a recorded output with a fake token, a fake connector interpreter for the probe. | Each unmarked field or credential value is one finding naming file, line and field, never the value; staged exits 0, blocking 1, a non-connector 0. |
| T-120 | PIPE-GATES-R098 | Unit | The constitution and the vended template. | Article XX holds the five rules and names `secret-fields`; the version is at least 1.9.0 and the template inherits it. |
| T-115 | PIPE-GATES-R096 | Unit | A git fixture: a branch pushed, main moved and merged into it; and a branch with no main merge. | The merged branch resolves to the origin/main fork point; the other keeps the pushed-over revision. |
| T-106 | PIPE-GATES-R088.1 | Unit | Policy fixtures: valid array, bare string list, duplicate name, unit in two entries. | Valid passes; each fault exits 2 naming the entry. |
| T-107 | PIPE-GATES-R088.2 | Unit | A Cargo workspace fixture with an upward, a renamed, a target-only, a build and a dev dependency. | Only the non-dev upward edges are reported; a dev edge passes. |
| T-108 | PIPE-GATES-R088.3 | Unit | A consumer fixture with the SDK-shaped policy. | The hook exits 0. |
| T-109 | PIPE-GATES-R086.7 | Unit | Policy tables: missing, staged, blocking, with exclude globs. | Missing exits 2; staged exits 0 with findings; blocking exits 1. |
| T-110 | PIPE-GATES-R086.8 | Integration | Fixture corpora of R086.5 with a consumer policy. | Census output matches the fixture finding list. |
| T-111 | PIPE-GATES-R086.9 | Unit | Hand-built `Machine` records with a table: one unreachable state, one dead end, one absorbing violation, one double target, one untested refusal cell, one without `INITIAL`, and one function machine. | Each record yields its code; the function machine yields none. |
| T-112 | PIPE-GATES-R086.10 | Integration | The twelve algebra fixture directories. | The census output lists each violating directory with its code and passes the compliant tree. |
| T-274 | PIPE-GATES-R086.11 | Integration | A module with two types that share a field name, one assigned through a typed parameter; a constructor, a copy and a return type; an unknown receiver; a Rust file with typed and unknown parameters. | Only the type the receiver resolves to is found; an unknown receiver is one `<unresolved>` finding with code `SM-UNRESOLVED-RECEIVER` and rule 7; staged mode reports it only for a changed file. |
| T-275 | PIPE-GATES-R086.12 | Integration | A Rust static of a struct literal with `initial` and `edges` over an enum in another file; a Python mapping named `FLOW` over an aliased enum, read by a function that raises `Blocked`; a mapping over other things; a Rust tuple array under any name. | Each holder of the enum is declared, with the table, the edges and the refusal; the unrelated mapping declares nothing. |
| T-276 | PIPE-GATES-R086.13 | Integration | A frozen dataclass with a status that is read and compared; the same type moved by `model_copy(update=...)`; a Rust struct nobody assigns; a Rust function that passes `&mut x.status`. | The frozen type reports nothing, or `SM-STRING-VALUE` when its status is a string; the replaced type is a lifecycle; the mutable borrow counts as an assignment. |
| T-277 | PIPE-GATES-R086.14 | Integration | A dataclass named `SessionState` held as a `state` field; a Rust struct named `ApprovalState`; a `Literal` alias; an enum named `JobState`. | The dataclass and the struct are not state types; the alias and the enum are. |
| T-278 | PIPE-GATES-R086.15 | Integration | A file with `# @generated` in its header; the same text in a string; the same text on line twenty. | Only the file with the marker in a header comment is skipped. |
| T-279 | PIPE-GATES-R086.16 | Integration | A Rust machine whose test file has a helper that loops states by events over the table and a test named `every_illegal_pair_is_refused` that calls it and names the reason type. | No `SM-UNTESTED-REFUSAL` and no `SM-NO-REFUSAL-TEST` for the machine. |
| T-280 | PIPE-GATES-R086.17 | Integration | A declared machine with a module-level transition function written to by two functions through it, then a third function that assigns a state directly. | The two commits give no `SM-MULTI-ASSIGN`; the direct assignment gives one that names its function. |
| T-281 | PIPE-GATES-R086.18 | Integration | A Rust machine whose test lists each edge as a literal triple; one whose test loops over the table; one whose test names neither. Rust edges written as `edge(id, From, Event, To)` calls. | Edges listed or looped are tested; the third reports `SM-UNTESTED-EDGE`; call-form edges are read, so no `SM-UNREACHABLE` or `SM-DEAD-END` is reported for a well-formed machine. |
| T-282 | PIPE-GATES-R086.19 | Integration | A refusal test whose name names no state and whose body calls the transition with one missing cell; a second missing cell no test names. | The named cell has no `SM-UNTESTED-REFUSAL`; the other one does. |
| T-283 | PIPE-GATES-R086.20 | Integration | A function that tests a status through the variable of a generator, of a list comprehension with a nested clause, and of a comprehension over an iterable with no known element type. | The first two are counted against the element type; the third is one `<unresolved>` finding. |
| T-284 | PIPE-GATES-R086.21 | Integration | A class and its field type in two files, an importing file using `h.inner.status`, a relative import through a re-exporting module, and a chain of re-exports longer than the bound. | Each chain that stays within the bound resolves to the type; the longer one does not; two builds of the index list modules in the same order. |
| T-285 | PIPE-GATES-R086.22 | Integration | A function of another file with a `-> Job` annotation, a method returning `tuple[Job, int]` unpacked as `job, _ = await store.load()`, `asyncio.run(self.tick())`, and an unpacking of an unannotated call. | The first three resolve to `Job`; the last is one `<unresolved>` finding. |
| T-286 | PIPE-GATES-R086.23 | Integration | `x: Job \| Err` where `Err` has no status field, and `x: A \| B` where neither is a lifecycle type. | The first reports the compare against `Job` only; the second reports nothing. |
| T-287 | PIPE-GATES-R086.24 | Integration | A loop and a generator over `(pair.left, pair.right)` of one type, and over a display of two types. | The first is counted against the shared type at both sites; the second is one `<unresolved>` finding. |
| T-288 | PIPE-GATES-R086.25 | Integration | A method returning `dict[str, Job]` whose result is bound to a local and read with `.items()`. | The compare through the value variable is counted against `Job`. |
| T-289 | PIPE-GATES-R086.26 | Integration | `records = [make(), make()]` with `make() -> Job`, then a generator over `records`. | The compare is counted against `Job`. |
| T-290 | PIPE-GATES-R086.27 | Integration | A class with `is_dm` and `is_group` never assigned; one assigned only in `__init__`; one assigned in a method; one assigned from another file through a typed receiver or `model_copy`; one assigned through an unresolved receiver. | Only the first two report no `SM-LIFECYCLE-FLAGS`. |
| T-291 | PIPE-GATES-R086.28 | Integration | An enum-status type written only by `model_copy(update=..)` with a recomputed local; the same with a constant, with a guard on the current status, and with one in-place assignment. | The first reports no `SM-NO-DECLARATION`; the other three report it. |
| T-353 | PIPE-GATES-R086.29 | Integration | One Rust file read by all five readers; a function without a status word beside one with it; a repository with one touched and one untouched declared machine. | One parse; only the second function is walked; only the touched machine is bound. |
| T-113 | PIPE-GATES-R094 | Unit | Spec fixtures: an existing path, a missing path, a missing path in a planned row, a continuation line, a changed row and an untouched row. | Existing and planned pass; a missing path yields a finding naming file, line, row and path; it fails when the row is added and is advisory otherwise. |
| T-114 | PIPE-GATES-R095 | Unit | Plan fixtures with all answers, a missing item, one call site, two call sites and a `none` reason. | Complete and two-site and `none` plans pass; a missing item and a one-site abstraction each yield a finding naming it. |
| T-121 | PIPE-GATES-R099 | Unit | Texts with a host, a path, a tool name, jargon, a handoff name and a bare row ID; clean texts; a workflow file. | Each fault yields a finding; clean text passes; staged exits 0 and strict exits 1; the workflow job defaults to staged; the comment workflow runs on issue and review comment events, passes the text by environment variable and defaults to staged. |
| T-122 | PIPE-GATES-R100 | Unit | Glossary fixtures: an entry without a class, an unknown class, a duplicate term, a synonym in a new row, a mapped glossary. | Each fault yields a finding naming file, line and term; the mapped glossary passes. |
| T-123 | PIPE-GATES-R101 | Unit | Namespaces under the base; an http namespace; an https namespace outside the base; product, package and repository-name segments; versioned segments with and without owl:versionIRI; standard vocabularies; example hosts in test and source paths; namespace constants and retired hosts in code; workspace manifest names. | Each violation is reported with its file, line and kind and exits 1; the clean cases and the allowlist pass; the article carries each rule. |
| T-124 | PIPE-GATES-R102 | Unit | Resolving IDs; an unknown ID; a cycle; a missing clause before and after the cutover | Unknown ID and cycle fail; missing clause warns then fails |
| T-127 | PIPE-GATES-R102.1 | Unit | A clause with an `or` alternative beside a row ID; a backticked token holding `-R` that is no ID; a clean conjunctive clause with `or` outside the clause; the same body through the spec reader and the explorer. | The alternative and the malformed token fail with the explorer's messages; the clean row passes; both readers raise the same text. |
| T-128 | PIPE-GATES-R008.2 | Unit | A bumpversion file naming only pyproject.toml; one that also names a SKILL.md; an empty one. | The pyproject-only and empty files are findings; the release configuration is not. |
| T-125 | PIPE-GATES-R103 | Unit | Fake API: a red, a still-red, a green and a cancelled scheduled run; an archived repository; a repository with issues disabled. | Red opens or updates one labelled issue with run, jobs and errors; green closes it; other conclusions and skipped repositories are not written (`tests/test_nightly_health.py`). |
| T-126 | PIPE-GATES-R104 | Unit | A tracked binary file with a trusted extension (a `.glb` model) and one with an untrusted extension. | The trusted file yields no findings and the gate exits 0; the untrusted binary fails with "could not be inspected" and the gate exits 1. |
| T-270 | PIPE-GATES-R016.120 | Unit | A skill folder that breaks the rule and a folder that follows it. | The broken folder fails and the finding names the code; the clean folder passes. Test: `tests/hooks/test_connector_skills.py::test_a_skill_without_a_verified_step_fails_and_is_named` (planned). |
| T-271 | PIPE-GATES-R016.121 | Unit | A skill folder that breaks the rule and a folder that follows it; a spec whose `evals` entry compiles into a graded prompt row, and one whose eval entry lacks `id`, `prompt` or `grader`. | The broken folder fails and the finding names the code; the clean folder passes; the eval row compiles into `prompts.jsonl` with its grader unchanged and the bad entry refuses with `SPEC_STEP_INCOMPLETE`. Test: `tests/hooks/test_connector_skills.py::test_a_stale_compiled_skill_fails_and_is_named` and `::test_an_eval_row_compiles_into_the_prompts_and_a_bad_entry_refuses` (planned). |
| T-272 | PIPE-GATES-R105 | Unit | A workflow whose job needs an undefined job, and one whose nested job requests a permission its callers withhold. | Each is named by file, job and scope; every shared workflow passes. |
| T-273 | PIPE-GATES-R106 | Unit | The published hook catalogue, and a repository whose `[tool.complexity]` holds a `max_cyclomatic` key, a non-boolean `census`, or `census = true`. | One hook id `complexity` is published, the retired ids are absent from the catalogue and the gate table, a bad table exits 2, and `census = true` adds the census verdict. |
| T-292 | PIPE-GATES-R107.1 | Unit | A report and configuration for the case the row states. | The result the row states holds; each refusal is named. |
| T-293 | PIPE-GATES-R107.2 | Unit | A report and configuration for the case the row states. | The result the row states holds; each refusal is named. |
| T-294 | PIPE-GATES-R107.3 | Unit | A report and configuration for the case the row states. | The result the row states holds; each refusal is named. |
| T-295 | PIPE-GATES-R107.4 | Unit | A report and configuration for the case the row states. | The result the row states holds; each refusal is named. |
| T-296 | PIPE-GATES-R107.5 | Unit | A report and configuration for the case the row states. | The result the row states holds; each refusal is named. |
| T-343 | PIPE-GATES-R107.6 | Unit | The release workflow file and a release list of two pages. | The first-try job installs the product and carries the token, the publish job downloads the report, and a report on page two is found. |
| T-297 | PIPE-GATES-R108 | Unit | `tests/test_constitution.py::test_the_system_design_article_is_traced` reads Article XXXIV. | Every default is stated; the version is at least 1.14.0 and the template inherits 1.14.0. |
| T-298 | PIPE-GATES-R109 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-299 | PIPE-GATES-R109.1 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-300 | PIPE-GATES-R109.2 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-301 | PIPE-GATES-R109.3 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-302 | PIPE-GATES-R109.4 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-303 | PIPE-GATES-R109.5 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-304 | PIPE-GATES-R109.6 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-305 | PIPE-GATES-R109.7 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-306 | PIPE-GATES-R109.8 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-307 | PIPE-GATES-R109.9 | Unit | A repository or lock set for the case the row states. | The result the row states holds; each refusal is named. |
| T-308 | PIPE-GATES-R110 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-309 | PIPE-GATES-R110.1 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-310 | PIPE-GATES-R110.2 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-311 | PIPE-GATES-R110.3 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-312 | PIPE-GATES-R110.4 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-313 | PIPE-GATES-R110.5 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-314 | PIPE-GATES-R110.6 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |
| T-315 | PIPE-GATES-R110.7 | Unit | A fixture repository, store and declaration for the case the row states. | The result the row states holds; each refusal is named. |

## Advisory security scans (PIPE-GATES-R111)

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-316 | PIPE-GATES-R111.1 | Contract | `.github/workflows/codeql.yml` as committed. | The file parses; the triggers are `pull_request`, `push` on main and a weekly `schedule`; the job holds `contents: read` and `security-events: write`; every `uses:` entry is a 40-hex commit SHA with a version comment. Test: `tests/test_additive_security_workflows.py::test_the_codeql_workflow_is_pinned_least_privilege_and_scheduled` (planned). |
| T-317 | PIPE-GATES-R111.2 | Contract | `.github/workflows/dependency-review.yml` as committed. | The file parses; the only trigger is `pull_request`; the workflow holds `contents: read` and `pull-requests: write`; every `uses:` entry is a 40-hex commit SHA with a version comment; the action runs `warn-only`. Test: `tests/test_additive_security_workflows.py::test_the_dependency_review_workflow_is_pinned_least_privilege_and_pr_only` (planned). |
| T-318 | PIPE-GATES-R111 | Contract | The release lane workflows, `pipelines_hooks/gate_sets.toml` and the two new workflows. | No release lane file references `codeql.yml` or `dependency-review.yml`; no gate set names them; the published partition keeps the eight blocking gates. Test: `tests/test_additive_security_workflows.py::test_no_release_lane_or_gate_set_references_the_advisory_workflows` (planned). |
| T-319 | PIPE-GATES-R111.3 | Contract | The two new workflows and `.github/workflows/ci.yml`. | Neither workflow declares a `workflow_call` interface; the required-check aggregation of ci.yml does not reference them. Test: `tests/test_additive_security_workflows.py::test_the_security_workflows_are_not_reusable_and_not_required` (planned). |

## Crypto agility (PIPE-GATES-R112)

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-320 | PIPE-GATES-R112.1 | Contract | `reference/crypto-agility.md` as committed. | The document names TLS 1.3 as preferred, the hybrid key exchange with the RFC 10024 groups, ML-KEM, ML-DSA and SLH-DSA per FIPS 203, FIPS 204 and FIPS 205, and the phase-out list with the approved stopgap sizes. Test: `tests/test_crypto_agility_doc.py::test_the_standard_names_the_posture_the_inventory_and_the_cadence` (planned). |
| T-321 | PIPE-GATES-R112.2 | Contract | The same document. | The document holds the CBOM-style inventory with the four categories, centralized swappable selection and the quarterly re-inventory, and states the check is advisory and enters no gate set. Test: `tests/test_crypto_agility_doc.py::test_the_inventory_covers_four_categories_and_stays_advisory` (planned). |
| T-322 | PIPE-GATES-R112.3 | Contract | The document, `README.md` and `pipelines_hooks/gate_sets.toml`. | The README links the document; the published gate partition keeps the eight blocking gates and names no inventory gate. Test: `tests/test_crypto_agility_doc.py::test_the_readme_links_the_standard` (planned). |
| T-323 | PIPE-GATES-R113 | Unit | A fixture repository without the connector entry point holding a Python, an os and a Rust spawn of the toolchain; the same repository declaring the entry point; and a clean tree. | The gate refuses each spawn with `LEAN_SPAWN_OUTSIDE_CONNECTOR <path>:<line>` and exit 1, exempts the connector repository and passes the clean tree with exit 0; the gate is clean on its own repository. Test: `tests/hooks/test_lean_boundary.py::test_a_python_spawn_of_the_toolchain_is_refused_with_a_located_finding`, `::test_a_connector_repository_is_exempt` and `::test_a_spawn_of_another_tool_is_not_a_finding`. |

## Query-security gates (PIPE-GATES-R114)

| Test ID | Requirement | Level | Setup and input | Expected observation |
|---|---|---|---|---|
| T-324 | PIPE-GATES-R114.1 | Unit | A fixture repository whose module builds an f-string SQL query at a `cursor.execute` sink. | The gate refuses with `SQL_INTERPOLATION <path>:<line>` and exit 1. Test: `tests/hooks/test_sql_interpolation.py::test_an_interpolated_query_at_a_sink_is_refused_with_a_located_finding`. |
| T-325 | PIPE-GATES-R114.1 | Unit | The same sink with a percent-format, a concatenation and a `format` call. | Each form is one located finding; all three exit 1. Test: `tests/hooks/test_sql_interpolation.py::test_percent_concat_and_format_forms_are_refused`. |
| T-326 | PIPE-GATES-R114.1 | Unit | An identifier-slot interpolation, unguarded, guarded by the validation family, by an ALL-CAPS constant and by a one-hop local helper. | The unguarded site is one finding; each guarded site is clean. Test: `tests/hooks/test_sql_interpolation.py::test_an_identifier_slot_is_refused_unless_guarded`. |
| T-327 | PIPE-GATES-R114.1 | Unit | A value-slot interpolation carrying a guard call. | The site is still one finding: a guard validates identifiers, not values. Test: `tests/hooks/test_sql_interpolation.py::test_a_value_slot_is_refused_even_when_guarded`. |
| T-328 | PIPE-GATES-R114.1 | Unit | Prose f-strings containing query words and a parameterized `execute` call. | Both are clean: the prose is not SQL-shaped and the parameterized query binds values. Test: `tests/hooks/test_sql_interpolation.py::test_prose_and_parameterized_queries_are_clean`. |
| T-329 | PIPE-GATES-R114.1 | Unit | A repository with no Python source, and one with an unparsable module. | Both refuse with exit 2 CANNOT RUN: the gate never reports a clean pass it cannot produce. Test: `tests/hooks/test_sql_interpolation.py::test_an_empty_universe_and_a_syntax_error_refuse`. |
| T-330 | PIPE-GATES-R114.1 | Unit | The policy table `exclude` naming the one violating module. | The excluded file leaves the universe; the run is clean and the denominator counts the rest. Test: `tests/hooks/test_sql_interpolation.py::test_the_exclude_policy_drops_a_named_file`. |
| T-331 | PIPE-GATES-R114.1 | Contract | The pipelines tree as committed. | The gate is clean on its own repository and states `0 violations in N files`. Test: `tests/hooks/test_sql_interpolation.py::test_the_gate_is_clean_on_its_own_repository`. |
| T-332 | PIPE-GATES-R114.2 | Unit | `.sql` fixtures with `SELECT *`, `SELECT t.*`, a multi-line projection and `SELECT DISTINCT *`. | Each site is one `SELECT_STAR <path>:<line>` finding; exit 1. Test: `tests/hooks/test_select_star.py::test_a_star_projection_in_sql_is_refused`. |
| T-333 | PIPE-GATES-R114.2 | Unit | Python modules whose string literals and docstrings carry the projection. | The literal is one finding; the docstring is not. Test: `tests/hooks/test_select_star.py::test_a_star_projection_in_a_python_literal_is_refused`. |
| T-334 | PIPE-GATES-R114.2 | Unit | TypeScript modules with a template literal, a quoted string and an interpolated projection. | Each literal site is one finding. Test: `tests/hooks/test_select_star.py::test_a_star_projection_in_a_typescript_literal_is_refused`. |
| T-335 | PIPE-GATES-R114.2 | Unit | A commented `.sql` projection, `COUNT(*)` and fixtures under test paths. | None is a finding: comments, aggregate stars and test paths stay clean. Test: `tests/hooks/test_select_star.py::test_comments_counts_and_test_paths_are_clean`. |
| T-336 | PIPE-GATES-R114.2 | Unit | A repository with no scannable source. | The gate refuses with exit 2 CANNOT RUN. Test: `tests/hooks/test_select_star.py::test_an_empty_universe_refuses`. |
| T-337 | PIPE-GATES-R114.2 | Unit | The policy table `exclude` naming the one violating file. | The excluded file leaves the universe; the run is clean. Test: `tests/hooks/test_select_star.py::test_the_exclude_policy_drops_a_named_file`. |
| T-338 | PIPE-GATES-R114.2 | Contract | The pipelines tree as committed. | The gate is clean on its own repository and states `0 violations in N files`. Test: `tests/hooks/test_select_star.py::test_the_gate_is_clean_on_its_own_repository`. |
| T-339 | PIPE-GATES-R114.3 | Contract | The CLI registry, the published catalogue and the self-run config. | Both ids resolve and publish with `pipelines-hook <id>` entries at stages pre-push and manual; this repository self-runs both. Test: `tests/hooks/test_query_security_wiring.py::test_both_gates_are_registered_published_and_self_run`. |
| T-340 | PIPE-GATES-R114.3 | Contract | `README.md` as committed. | The README example documents both gates. Test: `tests/hooks/test_query_security_wiring.py::test_the_readme_documents_both_gates`. |
| T-341 | PIPE-GATES-R115 | Contract | `.github/workflows/advisory_pipeline.yml` and `reference/gate-standard.md` as committed. | The default `gates` input names both query-security ids, both resolve through the CLI registry, and the gate standard lists both. Test: `tests/hooks/test_advisory_query_security.py::test_the_advisory_default_gates_name_both_query_security_gates`. |
| T-342 | PIPE-GATES-R115 | Unit | A fixture repository with the known-bad f-string query of `PIPE-GATES-R114.1` and a clean parameterized, explicitly-columned query. | `sql-interpolation` reports the planted site and exits 1; `select-star` reports the star projection in the same planted file and the clean file stays out of the findings. Test: `tests/hooks/test_advisory_query_security.py::test_a_known_bad_query_is_reported_and_a_clean_query_is_not`. |
| T-345 | PIPE-GATES-R116 | Unit | A fake API whose runner group lists some connector repositories, and one whose group read raises HTTP 403. | A connector outside the group is one finding naming the group; a 403 is one finding. Test: `tests/test_ruleset_audit.py::test_a_connector_outside_the_runner_group_is_a_finding` and `::test_an_unreadable_runner_group_is_one_finding`. |
| T-346 | PIPE-GATES-R116 | Contract | `scripts/apply_repo_ci_settings.sh` as committed. | The runner-group `PUT` precedes the green-run refusal. Test: `tests/test_ruleset_audit.py::test_the_apply_script_admits_the_repository_before_the_green_run_gate`. |
| T-347 | PIPE-GATES-R117 | Contract | `.github/workflows/connector_pipeline.yml` and `reference/ci-standard.md` as committed. | The `pages-content-source` default is `docs` and the standard names `docs/` with no override. Test: `tests/test_connector_pages_default.py::test_the_connector_workflow_publishes_docs_by_default`. |
| T-348 | PIPE-GATES-R118 | Unit | A fake API and file reader for two repositories, one spec without a `Part:` line. | One finding names the repository, the spec and `PART_MISSING`; only `repos/` paths are read. Test: `tests/test_part_audit.py::test_a_spec_without_a_part_line_is_reported_with_its_repository` and `::test_the_audit_only_reads_and_fails_the_run_on_a_finding`. |
| T-349 | PIPE-GATES-R119 | Unit | A fake API and file reader for one repository whose workflow runs `ste-staged` and `mypy-env` while its config selects only `mypy-env`. | One finding names the repository and `ste-staged`. Test: `tests/test_hook_ref_audit.py::test_a_workflow_running_an_unselected_hook_id_is_reported` and `::test_the_hook_ref_audit_fails_the_run_on_a_finding`. |

## Row test entries

- `PIPE-GATES-R036`: `tests/test_spec_templates.py::test_the_sync_script_writes_and_check_passes` observes the copy after a write and a passing check.
- `PIPE-GATES-R046.1.1`: `tests/hooks/test_plan_conformance.py::test_a_transient_index_read_is_retried_with_bounded_backoff` observes a fake HTTP layer answering 503 then a rate-limit 403, the exponential delays the retry records and the index the run still writes.
- `PIPE-GATES-R046.1.2`: `tests/hooks/test_plan_conformance.py::test_a_rerun_skips_the_repositories_the_checkpoint_holds` observes a first run that dies on one repository, a checkpoint holding the finished ones, a rerun that reads only the missing repository and a corrupt checkpoint that aborts the run.
- `PIPE-GATES-R014.17`: `tests/hooks/test_connector_surface.py::test_a_single_file_and_an_aggregator_report_the_same_findings` builds one connector with the declarations inline and one over three sibling modules (a bare re-export, star unpacking and `+` of tuples) and asserts the two records carry the same findings and name the declaration modules in `declarations.sources`; `::test_a_declaration_in_an_unreachable_module_is_not_read` asserts a sibling module no import reaches is not read; `::test_a_star_import_cannot_run`, `::test_an_import_cycle_cannot_run`, `::test_an_unresolvable_name_cannot_run` and `::test_a_dynamically_constructed_tuple_cannot_run` assert the exit status 2 (CANNOT RUN) at the exact module and line, the last through the CLI's gate invocation.
- `PIPE-GATES-R120`: `tests/hooks/test_name_resolution.py::test_a_named_entity_that_resolves_to_nothing_is_refused` (planned) builds a published surface that names a crate the workspace manifest does not list, observes one `NAME_UNRESOLVED` finding carrying the surface path, the line and the name, and a non-zero exit; `::test_a_planned_name_with_its_proposed_row_passes` (planned) observes a name marked planned with its proposed row passes clean; `::test_the_gate_is_clean_on_its_own_repository` (planned) observes the gate returning zero on this repository's own published surfaces.
- `PIPE-GATES-R121`: `tests/hooks/test_name_drift.py::test_a_retired_name_outside_the_map_is_refused` (planned) builds a tracked workflow that still maps a repository to a retired checkout path, observes one `RETIRED_NAME_IN_USE` finding mapping the retired name to its current name and a non-zero exit; `::test_the_map_and_changelog_entries_are_not_findings` (planned) observes the rename map and the changelog entries passing clean; `::test_the_gate_is_clean_on_its_own_repository` (planned) observes the gate returning zero on this repository's own tracked files.
- `PIPE-GATES-R001.1`: `tests/test_supply_chain_audit_step.py::test_an_empty_export_is_not_audited_and_a_dependency_is` runs the step's script with stand-in `uv` and `uvx` programs and observes that an empty export never reaches the audit and a dependency does.
- `PIPE-GATES-R130`: `tests/hooks/test_gate_results.py::test_a_weekly_aggregate_reports_pass_rate_and_seconds_per_check` (planned) observes that gate results are recorded per repository and published as a weekly aggregate.
- `PIPE-GATES-R131`: `tests/hooks/test_landing_policy.py::test_a_rerun_that_changes_outcome_is_recorded_as_a_flake_event` (planned) observes that a test that changes outcome on rerun is recorded as a flake event.
- `PIPE-GATES-R132`: `tests/hooks/test_spec_landing_attribution.py::test_the_landing_log_never_asks_git_for_rename_detection` observes that the landing log asks for no rename detection.
- `PIPE-GATES-R136`: `tests/test_dependency_setup.py::test_a_missing_node_fails_naming_the_setup_step` and the proof tests beside it observe that each dependency fixture fails naming its setup command when its probe reports the dependency missing; the converted dependency tests of the tree run for real on a provisioned host.
- `PIPE-GATES-R133.1`: `tests/hooks/test_connector_effects.py::test_a_write_without_the_explicit_declaration_is_a_violation` plants a served write with no explicit declaration on a tiny served-server fixture and observes `WRITE_UNDECLARED` and `WRITE_NOT_SERVED_DESTRUCTIVE` plus exit 1; `::test_a_read_served_without_read_only_is_a_violation`, `::test_a_tool_without_annotations_is_a_violation`, `::test_both_effect_hints_true_is_a_violation` observe the read, annotation and contradiction rules; `::test_a_clean_server_passes` observes exit 0 on a fully declared surface.
- `PIPE-GATES-R133.2`: `tests/hooks/test_connector_effects.py::test_a_credential_worded_read_with_an_open_schema_is_a_violation` plants a credential-worded read whose output schema is open and observes `OPEN_OUTPUT_SCHEMA`; `::test_a_secrets_connector_read_with_an_open_schema_is_a_violation` observes the same on a secrets connector; `::test_a_closed_model_read_passes` observes a closed named model passing.
- `PIPE-GATES-R133.3`: `tests/hooks/test_connector_effects.py::test_a_hollow_read_model_is_a_violation` plants a read whose model holds only id and name fields and observes `HOLLOW_READ_MODEL`; `::test_a_model_with_real_fields_passes` observes a model with real fixed fields passing; `::test_a_destructive_tool_with_real_content_passes` observes a destructive tool with real content passing.
- `PIPE-GATES-R133.4`: `tests/hooks/test_connector_effects.py::test_a_post_read_without_an_explicit_declaration_is_a_violation` plants a POST served as a read and observes `POST_READ_UNDECLARED`; `::test_a_declared_read_with_a_write_word_passes`, `::test_an_explicit_get_without_a_declaration_still_fails`, `::test_a_declared_read_that_writes_fails` and `::test_a_declared_read_without_a_known_method_is_listed` run the real probe against an SDK without a table reader and observe the declaration deciding, the missing declaration failing, `DECLARED_READ_WRITES` and the "not verified" line; `::test_a_declared_read_is_still_served_read_only`, `::test_an_unknown_effect_value_is_refused`, `::test_an_invalid_effects_table_is_a_violation` and `::test_a_declared_destructive_get_is_served_destructive` observe the hint, value, table and destructive rules.
- `PIPE-GATES-R133.5`: `tests/hooks/test_connector_effects.py::test_the_gate_is_registered_published_and_a_connector_standard_member` observes the CLI registry, the published catalogue and the `MEMBERS` entry; `::test_connector_standard_runs_the_effects_member` runs the member through `connector-standard` on a violating fixture and observes exit 1; `::test_a_server_that_does_not_build_refuses_with_a_code` observes the `SERVER_UNBUILDABLE` refusal; `::test_a_non_connector_root_passes_with_one_line` and `::test_the_json_report_carries_the_violations` observe the non-connector pass and the `--json` report.
- `PIPE-GATES-R133.6`: `tests/hooks/test_connector_effects.py::test_the_write_token_table_fires_and_a_read_hint_token_does_not`, `::test_the_value_word_table_fires_on_value_contexts_only`, `::test_the_credential_and_secrets_tables_fire_on_their_words` and `::test_the_hollow_field_table_fires_on_identifier_fields_only` observe the positive and negative fixtures of every classifier class.
- `PIPE-GATES-R133.7`: `tests/hooks/test_connector_effects.py::test_a_misleading_suffix_no_longer_matches`, `::test_a_suffix_never_lends_its_declaration`, `::test_a_suffix_keeps_an_unresolved_tool_a_write`, `::test_a_renamed_operation_takes_the_effect_of_its_method` and `::test_an_undeclared_write_verb_still_fails` run the real probe script on a small connector and observe the verdict of each tool.
- `PIPE-GATES-R133.8`: `tests/hooks/test_connector_effects.py::test_a_declared_graph_write_passes_without_confirmation` observes the declared tool passing and listed; `::test_an_ingest_name_is_not_a_declaration`, `::test_the_graph_write_declaration_never_covers_an_external_write`, `::test_a_graph_write_served_otherwise_is_a_violation` and `::test_a_graph_write_does_not_escape_the_closed_schema_rule` observe each refusal.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-GATES-R046.1.1` | n/a: every URL is fixed by the builder; a non-retryable status raises on the first attempt | n/a: the build reads the API directly and needs no other row | n/a: one process reads the API in sequence | n/a: a final failure aborts the run with CannotRun, as before | PIPE-GATES-R046.1.1 | n/a: the attempt bound and the delays are the limit; no wait outgrows them | n/a: the build reads public content with an optional token | n/a: no stored data; rollback reverts the module |
| `PIPE-GATES-R046.1.2` | n/a: a checkpoint JSON cannot read aborts the run as a read error | n/a: the checkpoint belongs to this build alone | n/a: one run owns one checkpoint path | PIPE-GATES-R046.1.2 | n/a: a rerun re-reads only the repositories the checkpoint lacks | n/a: the checkpoint grows by one entry per repository | n/a: the checkpoint holds row IDs, no credential | n/a: the checkpoint is build-local and removed once the index is written |
| `PIPE-GATES-R014.17` | `PIPE-GATES-R014.17` (a cycle, a star import, an unresolvable name, a missing module, a module that does not parse and a dynamic tuple are refused at their module and line by its bound tests) | n/a: a static AST read imports no package | n/a: one process reads one checkout | n/a: the read is all-or-nothing — any unreadable module is refused, never partially counted | n/a: reading writes nothing and is repeatable | n/a: no timed path; each reachable module is parsed once | n/a: no served surface | n/a: no state is stored; single-file declarations read exactly as before |
| `PIPE-GATES-R120` | n/a: an unreadable surface file is a read error and the run refuses, as every gate refuses a read error | n/a: the gate reads the workspace manifest and the referent stores directly; no other row is required | n/a: one run reads one checkout in sequence | n/a: the scan is all-or-nothing — every published surface is scanned or the run refuses | n/a: the gate is a pure read; a rerun reports the same findings | n/a: the surface scan is bounded by the tracked-file listing; no wait outgrows a budget | n/a: the gate reads tracked files only; it serves no operation | n/a: the gate holds no state; a consumer adopts the hook by config and drops it by removing the config |
| `PIPE-GATES-R121` | n/a: a malformed rename map fails its TOML read as a read error and the run refuses | n/a: the gate reads the one map file it publishes; no other row is required | n/a: one run reads one checkout in sequence | n/a: the scan is all-or-nothing over the tracked files | n/a: the gate is a pure read; a rerun reports the same findings | n/a: the scan is bounded by the tracked-file listing; no wait outgrows a budget | n/a: the gate reads tracked files only; it serves no operation | n/a: the map ships with the package; a consumer picks a new map up on the next refresh and holds no state |
| `PIPE-GATES-R001.1` | n/a: the export is produced by the lock | n/a: the stand-in tools replace the real ones | n/a: one job runs one script | n/a: a failed audit fails the job | n/a: the script reads and repeats identically | n/a: the audit tool owns its own timeout | n/a: the public index needs no principal | n/a: the lock format is read by uv |
| `PIPE-GATES-R130` | n/a: a build that cannot read its inputs reports a named finding and publishes nothing | n/a: the build reads public data only | n/a: one build per run | n/a: a failed build leaves the last published page | n/a: a rebuild from the same inputs gives the same bytes | n/a: bounded by the build step | n/a: public data only | n/a: the next build rewrites the output |
| `PIPE-GATES-R131` | n/a: a build that cannot read its inputs reports a named finding and publishes nothing | n/a: the build reads public data only | n/a: one build per run | n/a: a failed build leaves the last published page | n/a: a rebuild from the same inputs gives the same bytes | n/a: bounded by the build step | n/a: public data only | n/a: the next build rewrites the output |
| `PIPE-GATES-R132` | n/a: the log reads a revision the caller names | n/a: the scan needs only the clone | n/a: one read per run | n/a: a failed log fails the scan whole | n/a: the log is read-only and repeatable | n/a: bounded because no file content is fetched | n/a: public history only | n/a: the next scan rereads the history |
| `PIPE-GATES-R036` | n/a: the script reads a fixed template directory | n/a: no prerequisite rows | n/a: one run per repository | n/a: a failed write leaves the check failing | n/a: a second write changes nothing | n/a: one directory copy | n/a: the script writes inside the given repository | n/a: unknown files are removed on the next write |
| `PIPE-GATES-R136` | n/a: the probes read the installed environment, never a document | `PIPE-GATES-R136`: a missing dependency fails the test naming its setup command, never skips | n/a: each fixture reads read-only and is set up per test | n/a: one fixture guards one dependency and the run fails whole | n/a: a probe is a read and repeats identically | n/a: a probe is a path lookup, bounded by the filesystem | n/a: no principal, no network and no secret | n/a: the setup commands are the repository's own install steps |
| `PIPE-GATES-R133.1` | n/a: the probe payload is the served surface's own shape; a malformed payload is a build failure and refuses as PIPE-GATES-R133.5 does | n/a: the gate imports no ecosystem package; the probe runs in the connector's own interpreter | n/a: one child process builds one server in sequence | n/a: the check is all-or-nothing — every served tool is judged or the run refuses | n/a: the gate is a pure read; a rerun reports the same findings | PIPE-GATES-R133.1 (the probe carries the served-tools timeout bound) | n/a: the gate builds the server offline with no credential and serves no operation | n/a: the gate holds no state; a connector adopts it through the member it already runs |
| `PIPE-GATES-R133.2` | n/a: an unreadable output schema reads as open and is the finding itself | n/a: the rule reads the served tool's schema only | n/a: one pass over the served list in sequence | n/a: every read is judged; one open schema fails the run | n/a: a pure read; a rerun reports the same findings | n/a: bounded by the served-tool list; no wait outgrows a budget | n/a: the gate reads schemas, never values; it prints no credential | n/a: the rule ships with the package; no connector state exists |
| `PIPE-GATES-R133.3` | n/a: a schema with no properties is not hollow; the open-schema rule owns it | n/a: the rule reads the served schema only | n/a: one pass over the served list in sequence | n/a: every read is judged; one hollow model fails the run | n/a: a pure read; a rerun reports the same findings | n/a: bounded by the served-tool list; no wait outgrows a budget | n/a: the gate reads field names, never values | n/a: the field list ships with the package; a fix is a connector change, not a gate state |
| `PIPE-GATES-R133.4` | n/a: a description without a verb line reads through the Api method; an unknown verb is no verb | n/a: the gate reads the connector's own EFFECTS table itself, on every SDK version | n/a: one pass over the served list in sequence | n/a: every served tool is classified; a write verb served as a read fails the run | n/a: a pure read; a rerun reports the same findings and the same listed declared reads | n/a: bounded by the served-tool list; no wait outgrows a budget | n/a: the declaration is typed metadata; the gate reads it, never a name pattern | n/a: the verb and effect sets ship with the package; no connector state exists |
| `PIPE-GATES-R133.5` | n/a: a root with no connector entry point is not a connector and passes with one line | n/a: the member runs inside connector-standard, which every connector already runs | n/a: one child process per run; require_serial keeps the stage serial | PIPE-GATES-R133.5 (a server that does not build refuses SERVER_UNBUILDABLE and never passes) | n/a: a rerun re-probes the server and reports the same findings | PIPE-GATES-R133.5 (the probe carries the served-tools timeout bound) | n/a: the server builds offline with --auth-type none; no credential is read | n/a: the gate holds no state; the fleet adopts it by consuming pipelines at main, with no exemption list |
| `PIPE-GATES-R133.6` | n/a: the fixtures are literals the test holds; a bad table is the finding itself | n/a: the tables are module data; no other row is required | n/a: one test process reads the tables | n/a: every class carries a positive and a negative fixture | n/a: the fixtures are deterministic | n/a: no timed path | n/a: the tables hold word lists, no credential | n/a: the tables ship with the package; a rule change edits the one place |
| `PIPE-GATES-R133.7` | n/a: a tool without an own method is judged by its hints, its name and the methods its name ends with | n/a: the probe reads public functions of the connector's own SDK | n/a: one child process registers the tools in sequence | n/a: every served tool is resolved or judged as unresolved | n/a: a pure read; a rerun resolves the same methods | n/a: the probe keeps the bound of PIPE-GATES-R133.1 | PIPE-GATES-R133.7 (a declaration of another method never declares the tool) | n/a: the rule ships with the package; no connector state exists |
| `PIPE-GATES-R133.8` | n/a: a value outside the SDK's three is refused as EFFECT_DECLARATION_INVALID | n/a: the gate reads the table itself, on every SDK version | n/a: one pass over the served list in sequence | n/a: every declared tool is judged on its own | n/a: a pure read; a rerun lists the same graph writes | n/a: bounded by the served-tool list; no wait outgrows a budget | PIPE-GATES-R133.8 (an external write or a secret value is never covered) | n/a: the rule ships with the package; no connector state exists |
