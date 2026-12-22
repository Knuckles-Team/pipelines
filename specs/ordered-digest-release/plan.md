# PIPE-RELEASE — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan serves the rows of `PIPE-RELEASE` in requirements.md. It keeps the earlier design record under Phase 1. The north star and the delivery phase of the spec close the plan.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: Named per row in requirements.md.
- **Storage**: N/A. The hooks read files and git history.
- **Testing**: pytest. Each row names the test and the proof level that it needs.
- **Target Platform**: Linux CI runners and developer machines
- **Project Type**: Library, command-line hooks and reusable CI workflows
- **Performance Goals**: N/A. A row states its own budget when it has one.
- **Constraints**: Public files stay neutral and portable. A row states any further limit.
- **Scale/Scope**: The rows of requirements.md.

## Constitution Check

- **I. One owner per concept**: No departure is recorded in this plan; the rows carry the proof.
- **II. Extend before you create**: No departure is recorded in this plan; the rows carry the proof.
- **III. Specs describe the current state only**: No departure is recorded in this plan; the rows carry the proof.
- **IV. Requirements are neutral and controlled**: No departure is recorded in this plan; the rows carry the proof.
- **V. Hard cutover, no legacy path**: No departure is recorded in this plan; the rows carry the proof.
- **VI. Names carry no version suffix**: No departure is recorded in this plan; the rows carry the proof.
- **VII. One engine, no second database, no sync**: No departure is recorded in this plan; the rows carry the proof.
- **VIII. Ask the graph, not a bespoke operation**: No departure is recorded in this plan; the rows carry the proof.
- **IX. Connectors depend on the SDK and are called through arbora**: No departure is recorded in this plan; the rows carry the proof.
- **X. Every ontology class rolls up to the core**: No departure is recorded in this plan; the rows carry the proof.
- **XI. Code stays small, simple and unduplicated**: No departure is recorded in this plan; the rows carry the proof.
- **XII. No ratchets and no suppressions**: No departure is recorded in this plan; the rows carry the proof.
- **XIII. Zero flakes**: No departure is recorded in this plan; the rows carry the proof.
- **XIV. Compile first, then review**: No departure is recorded in this plan; the rows carry the proof.
- **XV. Python 3.14 standard, 3.12 floor**: No departure is recorded in this plan; the rows carry the proof.
- **XVI. Install and deploy only from published releases**: No departure is recorded in this plan; the rows carry the proof.
- **XVII. Publish the gate's tool before the gate**: No departure is recorded in this plan; the rows carry the proof.
- **XVIII. Landed means reachable**: No departure is recorded in this plan; the rows carry the proof.
- **XIX. A tag push publishes, with no manual approval**: No departure is recorded in this plan; the rows carry the proof.
- **XX. Secrets are never traced or logged**: No departure is recorded in this plan; the rows carry the proof.
- **XXI. Public files stay portable and neutral**: No departure is recorded in this plan; the rows carry the proof.

## Project Structure

```text
specs/ordered-digest-release/        existing: spec.md, plan.md, requirements.md, tasks.md, test-spec.md
```

Code paths are named per row in requirements.md. This plan adds no path of its own.

## Phase 0: Research

No unknowns; no research.md.

## Phase 1: Design

### Existing components and flow

`.github/workflows/container_pipeline.yml` builds caller images. `.github/actions/verify-source-commit/` binds a build to the checkout. Python, maturin, services, and Pages workflows provide existing job contracts. Workflow contract tests classify hosted gates. Extend these seams with a small release coordinator and schema; do not build another image builder or fork each workflow.

Flow: candidate declaration → schema/graph validation → exact source/build/CI receipts → deterministic dependency order → stage publication → CI observation → digest mapping → consumer manifest verification → deployment-owner handoff. Inputs and outputs are versioned public artifacts with sha256 digests, source commits, and run URLs. `latest` is never release authority.

### Candidate model

Each candidate has stable repository identity, full source commit, artifact/image digest, predecessor component IDs, profile digest, API/schema compatibility range, required public CI check receipts, and consumer manifest references. Validate graph before any write. Reject unknown IDs, duplicates, self edges, cycles, malformed digests, wrong source provenance, and floating references. Keep credentials out of manifest.

### Qualification and ordering

Use one deterministic topological sort and dependency closure. Query hosted checks for exact revisions; absent, skipped, timed-out, or failing mandatory checks block. Derive an idempotency key from candidate-set digest, commit, artifact digest, and stage. Persist progress as a public receipt so retries resume only the same immutable candidate; changed input starts a new release. Wait for predecessor CI before downstream pushes. Cancellation records partial state, never success.

### Digest boundary

Reuse source verification in build workflows. Record the registry-returned immutable digest, not a generated tag. Handoff verifies declared consumer manifest references and names each mismatch. Arbora validates the trusted candidate and owns runtime topological rollout. Deployment owners apply reviewed digest-pinned manifests and publish runtime probes. No cluster login, secret lookup, or manifest mutation belongs in generic order tests.

### Portable execution

Provide read-only dry run over fixture artifacts. Contract tests replace hosted CI and registry responses with deterministic fixtures. Production workflow obtains scoped credentials per stage and redacts logs. Build may need self-hosted capability; parsing, ordering, source binding, and consumer-reference tests run on hosted runners. Release failure does not block unrelated source PRs.

### Security, compatibility, and quality

Use least-privilege GitHub permissions, immutable action refs, no persisted checkout credential, and explicit publication authorization. Existing floating-tag consumers migrate before readiness. Apply configured CCCC (`complexity-staged`/`complexity-census`, 10/15), `jscpd-differential` and advisory census, `dupehound-changed`, KISS staged/census, YAML validation, and workflow contract tests. Reuse existing helpers and avoid duplicate checks across workflows.

### Kernel wheel completeness (PIPE-RELEASE-R004)

Data flow: release bundle step → `main` (`.github/actions/wheel-readiness/readiness.py:443`) → `aggregate` (`bundle.py:114`) → `missing_cells` (`kernels.py:142`) → receipt with `kernel_cells`, or `KernelCellMissing`.

Types: `KernelCell(target, python_tag, wheel)` and `KernelMatrix(required, found)`. A wheel counts when its archive lists a compiled extension that matches its platform tag. The gate fails closed on a missing cell.

Reused: `TARGETS` (`targets.py:7`) and `aggregate` (`bundle.py:114`). Added in `kernels.py`: the Python version axis and the binary check. Existing code: `targets.py:7`, `bundle.py:114`, `bundle.py:132`, `kernels.py:455`, `readiness.py:443`, `readiness.py:461`. Reachable today: yes, `aggregate` calls the matrix check and `verify_snapshot` re-checks the receipt (`bundle.py:99-106`).

Decision: check the archive contents rather than the filename tag, because a pure-Python wheel can carry a platform tag. Rejected: trusting the platform tag alone. Search terms used: kernel, manylinux, abi3, wheel, `.so`.

Cross-repository: the Medulla kernel wheels consume this gate, owner prefix `EG`; contract name `kernel_cells`.

### Dependency loop gate (PIPE-RELEASE-R005)

Data flow: `pipelines-hook supply-chain` → `main` (`cli.py:151`) → `run_gate` (`cli.py:101`) → gate (`gate.py:118`) → `dependency_findings` (`dependencies.py:98`) → `loop_findings` (`dependency_cycles.py:232`) → `SC-DEP-LOOP` findings.

Types: `DependencyEdge(source_group, target_group, via)` and `DependencyLoop(members)`. Groups cover root, optional extras and development groups. A loop is a strongly connected component above one member, or a self-loop.

Reused: `declared_dependencies` (`dependencies.py:45`) for group tables; the component search shape from `pipelines_hooks/code/import_cycles.py:41`. Existing code: `dependencies.py:45`, `dependencies.py:98`, `gate.py:87`, `cli.py:30`, `dependency_cycles.py:210`. Reachable today: yes, `dependency_findings` calls `loop_findings` (`dependencies.py:109`).

Decision: build the graph per manifest at gate time. Rejected: detecting loops only at lock time, because the lock step already fails late and without member names. Search terms used: circular, cycle, include-group, strongly connected, optional-dependencies, dependency-groups.


### Project version consistency (PIPE-RELEASE-R006)

Data flow: project-version-sync CLI/shared hook -> one selected Git snapshot -> canonical bump configuration -> complete typed location inventory -> extraction and template checks -> located verdict.
Existing code: the fixture configuration in `tests/hooks/test_project_version_sync.py` declares the current version and the metadata, source and documentation replacements; this repository is installed from git, carries no release version and has no bump configuration of its own. `pipelines_hooks/core/versions_gate.py:10` verifies pinned scanner executables and provides no project synchronization. `pipelines_hooks/core/comparison.py:64` selects index versus committed input; `pipelines_hooks/core/gitenv.py:77` reads Git blobs. `pipelines_hooks/cli.py:101` supplies dispatch and typed failure handling.
Reachable today: yes, for the three-role check (`project_version.main`, `pipelines_hooks/release/project_version.py:772`, registered at `cli.py:31`); the discovery of undeclared locations (`discover_version_locations`, `project_version.py:390`) is not yet called from `evaluate`. Reuse Git snapshot/error helpers and the existing bump tool's format; keep scanner-versions and release R001–R005 unchanged.
Attach point: `pipelines_hooks/release/project_version.py:main` is registered at `pipelines_hooks/cli.py:31`. The hook `project-version-sync` is published at `.pre-commit-hooks.yaml:74`, with `pass_filenames: false` and `always_run: true`. This repository does not self-run the hook, because it has no release version to keep in sync (`tests/hooks/test_catalogue.py::test_the_tool_repository_publishes_the_version_hook_but_carries_no_release_version`). This is an offline code gate, with no registry, release upload or live network prerequisite.
Configuration: use `.config/bumpversion.cfg` by default, with an explicit CLI locator for a reviewed alternative. The canonical bump file owns all version values and file replacement entries. A versioned adapter derives the typed inventory from that file; role/selector annotations must remain compatible with the chosen bump tool. No separate independently maintained version list is permitted. Missing role declarations or incompatible format features fail closed. Multiple effective authorities are ambiguous even if their versions happen to agree; sample documents are not effective configuration authorities.
Extraction: metadata selectors address a declared string key, source selectors address a declared literal assignment, and documentation selectors address an explicit version marker. An adapter may support further formats only through a named schema version. Every selector has an exact positive match count, and every match must equal current_version. Extract the observed token independently of current_version so drift yields version-mismatch, not a misleading missing-selector error. Prefixes, suffixes and quoting are part of the declared templates; round-trip checks render templates against the observed token and a synthetic next token to ensure replacement changes only that token. Do not import source modules, evaluate expressions or silently normalize distinct spellings. Preserve historical changelog versions, external dependency pins and unrelated version examples.
Snapshot boundary: the pre-commit invocation reads the index, including staged configuration, and records its tree identity. CI/range invocation uses the selected committed tree and reads its configuration from that same tree. Changed paths choose the input mode, never reduce the declared inventory. Reject missing Git objects and non-regular Git entries. Worktree dirt and untracked files cannot rescue missing or stale tracked evidence. The gate performs no bump, commit or tag operation, even if the canonical config enables those operations for the separate bump command.
Decision: enforce complete agreement with one config and emit deterministic observations. A repository with metadata-only bump entries does not satisfy source/docs coverage. Adapt existing extraction/replacement declarations instead of creating a second version authority. Reject substring grep, import-based discovery and relabeling scanner verification as project consistency.
Cross-repository rows: none added. Each consumer supplies its own compatible canonical bump configuration and adopts the shared hook. Version selection and release authorization remain with the repository owner; this gate only checks consistency.
Source credit: audit candidate PIPE:5 from the source document “Verify” supplies the one-configuration requirement. No research citation was supplied. Exact source lineage and record digest remain in the audit ledger.
Acceptance: implement `tests/hooks/test_project_version_sync.py`, then run `uv run --frozen python -m pytest tests/hooks/test_project_version_sync.py -q`. The fixture initializes Git and installs the published local hook entry. It checks equal versions, independent drift in all roles, canonical-version drift, missing/malformed/duplicate configuration, extraction counts that differ from the declared count and unsupported dynamic source expressions. A location declaring two matches passes only when both tokens agree with current_version; one or three matches fail. Assert index/commit isolation in both directions, no writes by the gate, and location/digest evidence. In a separate disposable fixture, invoke the real configured bump command, verify all three replacements and run the gate again. Parser-only tests do not close the CLI/hook acceptance row.


### Shared gates workflow and tag-only publish (PIPE-RELEASE-R007)

Data flow: caller `gates` job -> `gates_pipeline.yml@main` -> pre-commit stages over the diff range -> `pr-test-scope` subset -> verdict; release caller -> `python_pipeline.yml` `require-tag` guard -> publish.
Existing code: `.github/workflows/gates_pipeline.yml:43` declares the shared inputs; `.github/workflows/python_pipeline.yml:33` declares `require-tag`; `pipelines_hooks/ci_replica/test_scope.py:277` maps a diff to tests; `pipelines_hooks/ci_replica/fast_tests.py:43` runs the affected subset. Reachable today: yes, the callers `templates/workflows/ci.yml:32` and `.github/workflows/ci.yml:27` use the shared workflow.
Attach point: new `.github/workflows/gates_pipeline.yml`; `python_pipeline.yml` input `require-tag`; `templates/workflows/gates-skip.yml`; `pipelines_hooks/ci_replica/fast_tests.py` registered at `pipelines_hooks/cli.py` and `.pre-commit-hooks.yaml`; reference `reference/ci-standard.md`.
Decision: additive only, every input defaulted, because every caller references pipelines at `@main`. Concurrency stays with the caller (a reusable workflow cannot set it). Rejected: removing tagging from `python_pipeline` now, since that would break today's push callers; callers opt in with `require-tag` when they move to tag-triggered releases.
Acceptance: `uv run --frozen python -m pytest tests/test_gates_pipeline_contract.py tests/hooks/test_fast_tests.py -q`.


### Release drift (PIPE-RELEASE-R027)

Data flow: schedule -> `.github/workflows/release_drift.yml` step `Compare main with the package index` -> `scripts/release_drift.py:main` (`release_drift.py:134`) -> `audit` (`release_drift.py:111`) -> `main_state` (`release_drift.py:71`), `published` (`release_drift.py:87`) and, for a project absent from the index, `has_publish_workflow` (`release_drift.py:93`) -> a list of publishing repositories whose `main` version is unpublished.
Decision: a release is a `v*` tag on a green `main` commit and every merged version is published (constitution article XXVIII rule 4). The audit is read-only and cuts no tag; the connector pipeline tags a green new version on `main` (R018.3), and the owner tags the rest. Scope is detected, never listed: a repository is audited only when the index has its project or one of its own workflows publishes. A tool repository that consumers install from git (this repository's `pipelines-hook`) publishes nothing and is out of scope by that rule, with no exclude list.
Acceptance: `uv run --frozen python -m pytest tests/test_release_drift.py -q`.

### Amendments

#### 2026-12-12 — PIPE-RELEASE-R034: the release train keeps every release inside one week of main

Data flow: consumer schedule -> `release_train.yml` job `select` (tip, last tag, unreleased count, the batch-limit refusal) -> job `plan` (`scripts/release_train_version.py` kind and next, `scripts/release_train_notes.py`, the index-served-version skip) -> job `publish` (the selected sha's green verdict and the moved-tip refusal before its first write; bump2version bump, push, CI wait, the tag only after green, `publish-command`); the consumer's CI builds every distribution with the deterministic dev version `X.Y.Z.devN` (`release_train_version.py` dev and overlay) and the consumer's pre-release workflow publishes exactly the artifacts that green run built through trusted publishing; the consumer's stable workflow promotes a validated SHA — a distribution whose version is baked into compiled bits says so and rebuilds from the same SHA with a byte-equivalence check of everything else.
Decision: a release never batches more than one week of main. The weekly cadence keeps each cut inside one week, and `select` refuses an unreleased window older than `max-unreleased-days` (default 8) instead of silently batching; a recorded decision can widen the limit explicitly.
Decision: the dev version's base is the version the next stable cut would compute from the same conventional-commit kinds, so a dev stream and the stable cut that follows it never disagree, and N counts the commits since the last tag.
Decision: promotion re-stamps only wheel metadata where the version is provably absent from compiled bits, verified by hashing the compiled extension or binary before and after; where that is impossible, the distribution is rebuilt from the same SHA and byte-equivalence is proven of everything else.
Rejected: publishing a dev release by rebuilding it in the publisher. The green run's own artifacts are the release; a second build is a second verdict.
Rejected: a long-lived index token in the train. Trusted publishing verifies the workflow's OIDC identity, and the lane carries only the run's own token.

- **Owner.** This repository: `scripts/release_train_version.py`, `scripts/release_train_notes.py` and `.github/workflows/release_train.yml`. Consumers add their own schedule, CI dist jobs and publish workflows; arbora, scion-sdk and meristem adopt the lane by reference and list it in their own specs.
- **Cohesion.** The version script holds only the kind, version, dev-version and overlay computations; the notes script only grouping; the workflow only selection, planning and the cut ordering.
- **Dependency direction.** Consumers call the workflow at `@main` and check out the contract for the scripts; the scripts import only the standard library.
- **Interface depth.** Four script subcommands (`kind`, `next`, `dev`, `overlay`) and one workflow with four typed inputs plus `manage-version`, `build-command`, `publish` and `publish-command`.

#### 2026-11-16 — PIPE-RELEASE-R018.3 and R001.14: the green head tags itself; the rebuild builds what was published

Data flow: main push -> `connector_pipeline.yml` job `main` (full suite on the pushed commit) -> job `release-plan` -> `scripts/release_autotag.py:main` -> `decide`, then job `publish-pypi` -> step `Tag the checked commit` -> `create_tag` (annotated tag through the API) -> output `tag` -> `publish-pypi` (`release-tag`) -> `publish-docker` (`release_tag`), and `publish-pages`.
Decision: the run that proved the commit green publishes it. A tag created with the run's own token starts no new workflow run, so the same run publishes through inputs that take the place of the tag ref; no push or merge token enters the pipeline. A version that is not newer than every released version is never tagged, because tagging it would move `latest` back to an older release.
Decision: the scheduled SDK rebuild builds the newest tag whose version the package index serves and stamps that tag's version, because a release tag carries its version while the tagged `pyproject.toml` may lag it.
Rejected: a push token in every connector caller. It would put a write credential back into the fleet callers that R018 removed.

- **Owner.** This repository: `scripts/release_autotag.py` and the connector, Python, container and SDK rebuild workflows. Connector callers change nothing.
- **Cohesion.** `release_autotag.py` holds only the tag decision and the two API writes; publishing stays in the existing publish workflows.
- **Dependency direction.** The workflows call the script from a checkout of this repository at the workflow commit; the script imports only the standard library.
- **Interface depth.** One command, `release_autotag.py --root --repository --sha`, with one output, `tag`. The workflows add one optional tag input each.
- **Special cases.** None per repository. An empty tag input keeps every existing tag-push and SDK rebuild path unchanged.
- **State.** None held. The tag on the remote is the only state, and an existing tag ends the decision.
- **Environment.** No new secret or setting: the run's own token, with the `contents: write` the caller already grants.


#### 2026-10-12 — PIPE-RELEASE-R003 wheel output boundary

The Python publisher must build a wheel-only output directory. Use the build
tool option that prevents an auxiliary `.gitignore` file. Keep `wheel_set`
strict: hidden files, source archives, other files and symlinked wheels still
block publication. `tests/test_python_wheel_output.py` executes the publication
step's actual build command against a small pure-Python package with network
access disabled and the existing build environment. It checks the valid wheel
and injects unwanted output to prove refusal. No index proof or upload runs in
this regression.

### Role closure, phased release and version inventory

These child contracts preserve the existing publication, dependency-cycle and version-consistency obligations.
The public dispatcher remains `pipelines_hooks/cli.py:79` through `run_gate` at line 59.
New CLI registrations and modules below are proposed attachment points, not existing delivery receipts.
Repository-manager retains release admission and fleet ordering; Scion SDK retains package compatibility semantics.
Existing release source-binding and artifact qualification rules remain independent prerequisites.

#### Role extra closure

`PIPE-RELEASE-R005.7` through `PIPE-RELEASE-R005.12` extend `PIPE-RELEASE-R005`.
Register role-closure at pipelines_hooks/cli.py:13 through run_gate at line 59. Proposed role_closure.main must consume the package producer artifact before release readiness aggregation at .github/actions/wheel-readiness/bundle.py:98. Reuse dependency groups from R005 and static boundaries from PIPE-PAGES-R021.7. Static import analysis alone cannot prove installed closure.

#### Release phase progress

`PIPE-RELEASE-R001.1` through `PIPE-RELEASE-R001.6` extend `PIPE-RELEASE-R001`.
Create release-phases at pipelines_hooks/cli.py:13 through run_gate at line 59. Proposed phases.main must consume repository-manager readiness and ordered candidate exports before invoking release producers. Repository-manager retains fleet-order authority. The CLI emits JSON lines to its consuming UI. Overflow disconnects that subscriber with an explicit sequence-gap record; resumption requires a fresh authoritative progress snapshot.

#### Version inventory completeness

`PIPE-RELEASE-R006.7` through `PIPE-RELEASE-R006.12` extend `PIPE-RELEASE-R006`.
Extend proposed project_version.main through pipelines_hooks/cli.py:13 and run_gate at line 59. Reuse R006 snapshot selection. Add a code-enhancer consumer binding: owner repository, revision, real entry-point path and function, invocation argv and inventory digest. That entry must invoke project-version-sync before admitting a version proposal. Its concrete owner call site remains unresolved; a generic CLI pass cannot prove consumer integration.

#### Major upgrade pre pin

`PIPE-RELEASE-R001.7` through `PIPE-RELEASE-R001.12` extend `PIPE-RELEASE-R001`.
Extend the proposed release-phases entry at pipelines_hooks/cli.py:13 through run_gate at line 59. Place the Scion SDK compatibility adapter before version-bump argv execution and pin writes. Repository-manager retains fleet rollout admission; Scion SDK retains compatibility semantics. Pipelines must consume those producer receipts without duplicating certification rules.

The package owner must publish the authoritative supported-role export before role completeness can be evaluated.
The concrete code-enhancer owner and production call site remain unresolved prerequisites for consumer integration.
A generic CLI fixture cannot close that consumer obligation. Six child rows do not themselves establish completeness.
Delay measurement starts after predecessor qualification. Restarted runs must revalidate and wait a fresh full interval.
Preflight refusal writes no pins. Post-admission failures retain explicit partial effects; no cross-repository atomicity is claimed.

#### 2026-10-12 — PIPE-RELEASE-R002 publication source binding

Reuse the source verifier's frozen workflow commit and wheel readiness proof.

#### 2026-10-26 — PIPE-RELEASE-R004 canonical interpreter and payload proof

The current normative publication axis is the one already enforced by
`.github/actions/wheel-readiness/targets.py` and
`.github/actions/maturin-build-wheels/action.yml`: CPython 3.14 (`cp314`).
Earlier R004 prose that described a line-30 3.13 pin was an observational
description of an older tree, not a second authority. The kernel default must
follow the current target validator and publisher; callers may supply a
different axis only when their own reviewed matrix declares it.

R004 archive evidence reads bounded bytes and validates the target format's
loadable executable structure: ELF `ET_DYN` executable `PT_LOAD`, Mach-O
`MH_DYLIB`/`MH_BUNDLE` executable segment or instruction section, or PE DLL
code section. It checks table counts and offsets before reads and never
executes or disassembles untrusted bytes; this proves static artifact shape,
not compiler provenance or ABI compatibility.
Before Python or native-wheel upload, compare the frozen source with checkout
HEAD, release metadata and the workflow SHA. Read the repository and exact tag
through GitHub's API; peel annotated tags with a bounded traversal. A conflicting
tag, unavailable metadata or unsupported target blocks publication. Repeat the
check before creating the release and pass the verified full commit explicitly
as its target. A moving default branch cannot select the release source.

The guard never creates or changes a tag. Existing releases and package versions
remain untouched. Tests in `tests/test_release_source.py` exercise a branch
advance after source freeze, lightweight and annotated tag conflicts, metadata
failures and the real shared action wiring using disposable Git repositories.
No package build, index upload or live release is required by these tests.


#### Amendment — language-specific PR selection (2026-10-18)

PIPE-RELEASE-R007.2 keeps the shared scope collector neutral to language.
Python selection filters helper modules before adding test paths; Rust selection
retains Cargo package names without applying pytest filename rules. Regression
coverage includes mixed Python/Rust changes, duplicate crate hits, empty and
unrelated changes, and conservative Rust fallback. This repairs omitted Rust
checks without changing the full-suite or unavailable-diff contracts.

### Amendment: caller-selected uv cache path (PIPE-RELEASE-R007.1)

The gates workflow accepts an optional `uv-cache-local-path` string. Its empty
default preserves the setup action's existing cache location. A caller may set
it to an isolated path on the same filesystem as its project environment so
uv can use filesystem links when the runner supports them. The workflow passes
the value to `setup-uv` and keeps dependency-keyed cache restore enabled. This
option does not change the tests, hooks, or runner trust policy.

### Amendment: change-scoped pull request gates (PIPE-RELEASE-R007.8 to R007.12)

Data flow: pull request diff -> `pipelines-hook change-scope` -> step outputs -> gate steps and caller jobs.
Attach point: `pipelines_hooks/ci_replica/change_scope.py`, the `Classify the change` step of `gates_pipeline.yml`, and `.github/workflows/change_scope.yml`.
Decision: one classifier replaces the opt-in `docs-only-paths` skip. A spec-only change still runs its spec gates. `ci` and `deps` paths force the full set, because they change what every gate runs against.
Rejected: keeping `docs-only-paths`. It skipped the spec gates on spec changes, and the hard-cutover policy removes it in one release.
Acceptance: `uv run --frozen python -m pytest tests/hooks/test_change_scope.py tests/test_gates_pipeline_contract.py -q`.

### North star

Deployment comes only from published package releases. Releases ship delivered cross-repository spec bundles. Delivery runs in phases P1 to P5. Concept-proof scenarios define each phase (`ARBORA-ACCEPTANCE-R006`).

### Delivery phase

Rows `PIPE-RELEASE-R023` and `R024` serve P5. P5 names its scenario, and every engine release proves that the released SDK still imports.

### Release planning

The release plan is computed from the dependency graph. It is not a list that a person maintains.

- **Closure**: a bundle is the dependency closure of its scoped rows. The closure follows `Depends on:` rows and the provider and consumer rows of contracts, within a project and across projects (`PIPE-RELEASE-R025.1`).
- **Train order**: the order is the topological order of the repositories in the closure. Today the engine, SDK, harness, door, connectors and user interfaces appear in that order. Their rows depend on each other in that order (`PIPE-RELEASE-R025.2`).
- **Cycles**: a cycle across bundles refuses with `BUNDLE_CYCLE` (`PIPE-RELEASE-R025.3`).
- **Plan document**: `scripts/release_plan.py` renders one plan per `releases/<release-id>.yml`. It lists rows per repository, the closure, the train order, the scenario and the open tasks. The rendering is deterministic and writes no committed file (`PIPE-RELEASE-R025.4`).
- **Graph**: the facts ReleaseBundle, inBundle and dependsOn, and the plan document, are ingested with the ontology (`MEDULLA-SDLC-R018`, `MEDULLA-SDLC-R014.7`). The spec-delivery page and the competency questions read the same data (`PIPE-RELEASE-R025.5`).

### Program exit gates

The program ends when every gate below holds. Each gate names its owning rows and its phase. `PIPE-RELEASE-R026.1` checks that every row exists.

| Gate | Owning rows | Phase | Plan section |
|---|---|---|---|
| All specs land | `PIPE-RELEASE-R020`, `PIPE-RELEASE-R021`, `PIPE-RELEASE-R022` | P1 to P5 | This plan, "Delivery phase" |
| Light audits pass | `PIPE-RELEASE-R022`, `PIPE-GATES-R029` | P5 | This plan, "Production caller chain" |
| Connectors reach zero open rows with healthy services | `PIPE-RELEASE-R026.2`, `ARBORA-ACCEPTANCE-R006.6` | P5 | This plan, "Program exit gates" |
| Deployed from main from published releases | `PIPE-RELEASE-R018`, `PIPE-RELEASE-R020`, `PIPE-RELEASE-R024`, `ARBORA-RELEASE-R001` | P5 | This plan, "North star" |
| Vision questions answered through two channels | `PIPE-RELEASE-R026.3`, `ARBORA-ACCEPTANCE-R006.7` | P5 | This plan, "Program exit gates" |
| Competency: how to execute task X | `MEDULLA-CQ-ORCH-R001`, `MEDULLA-CQ-ORCH-R008`, `MEDULLA-CQ-ORCH-R012` | P5 | Orchestration competency plan, "North star" |
| Competency: cross-source reports from connector virtual graphs | `MEDULLA-CQ-XSRC-R006`, `MEDULLA-CQ-XSRC-R012`, `MEDULLA-CQ-CONN-R090` | P5 | Cross-source competency plan, "North star" |
| Phase P1: minimal closed loop | `ARBORA-ACCEPTANCE-R006.1` | P1 | Acceptance plan, "Delivery phase" |
| Phase P2: reliable and inspectable loop | `ARBORA-ACCEPTANCE-R006.2` | P2 | Acceptance plan, "Delivery phase" |
| Phase P3: boundaries hold with several agents | `ARBORA-ACCEPTANCE-R006.3` | P3 | Acceptance plan, "Delivery phase" |
| Phase P4: cross-modal bet and memory maintenance | `ARBORA-ACCEPTANCE-R006.4` | P4 | Acceptance plan, "Delivery phase" |
| Phase P5: answers across connectors and virtual graphs | `ARBORA-ACCEPTANCE-R006.7`, `PIPE-RELEASE-R023` | P5 | Acceptance plan, "Delivery phase" |

## Phase 2: Task approach

tasks.md carries one numbered task line for each active row. Tasks run producer first. A task marked `[P]` may run in parallel with its neighbours.

## Complexity Tracking

none

## Build contract

Each row names its test as `path::name`; a test that is not written yet is marked planned in the row and in `test-spec.md`. The repository pre-commit and pre-push hooks and the pull request gates apply: `complexity-staged` and `complexity-census` hold no new function over cyclomatic 10 or cognitive 15, `jscpd-differential` and `dupehound-changed` hold no new clone, KISS staged and census hold, YAML validation passes, and the workflow contract tests pass. No row may use a suppression or a ratchet. A release is a `v*` tag on a green `main` commit and every merged version is published (constitution article XXVIII rule 4); the scheduled release-drift audit (`PIPE-RELEASE-R027`) enforces it, so no row here adds a publish path that runs outside a `v*` tag push.

## Production caller chain

Each row names its entry point and caller chain in its own `Caller chain:` sentence, with file and line read from the code, or names where the planned code will attach. This plan adds no separate chain.

### Scoped releases for each repository (PIPE-RELEASE-R036)

Data flow: open rows in the specs -> engine questions -> reviewed scope file -> build, smoke and sign-off records -> readiness gate -> publish -> notes. The engine computes every answer. This repository holds the reviewed scope files and the scripts that print, gate and render. A scope file is a decision and not a generated result, so it is committed after review. The phase manifests `P1.yml` to `P5.yml` keep the program view; a scope file is the per-repository view of the same rows.

## Cross-repo seams

- Connector release digests: `PIPE-RELEASE-R019`, provider `SCION-CONNECTOR-CONTROL-R650.1.2`; see [contracts/release-digest.md](contracts/release-digest.md).
- npm package lane: `PIPE-RELEASE-R033`, consumer `CITY-PACKAGE-R001.6` in arbora-city; see [contracts/npm-lane.md](contracts/npm-lane.md).
- Release-candidate check: `PIPE-RELEASE-R029.7`, consumer `MEDULLA-CONTRACT-R070.5` in the engine repository; see [contracts/release-candidate-check.md](contracts/release-candidate-check.md).
- Release scope, order, readiness and notes: `MEDULLA-SDLC-R018.10` to `R018.14` and `ARBORA-OPS-R853.8` provide, `PIPE-RELEASE-R036.1` to `R036.4` consume; see [contracts/release-scope-and-order.md](contracts/release-scope-and-order.md).
- Rebuilt connector image: `PIPE-RELEASE-R001.18`, consumer `SCION-CONNECTOR-CONTROL-R960.5`; see [contracts/sdk-rebuild.md](contracts/sdk-rebuild.md).
- Server build inside the connector image: `PIPE-RELEASE-R001.19`, provider `SCION-CONNECTOR-CONTROL-R960.7`; see [contracts/server-build.md](contracts/server-build.md).
