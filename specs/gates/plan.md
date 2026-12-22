# PIPE-GATES — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan serves the rows of `PIPE-GATES`. A landing decision costs seconds. The spec-standard gates publish verdicts and computed states to the engine. A new gate refuses a cross-repository citation that no contract covers. The earlier design record sits under Phase 1.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: The `pipelines_hooks` package; plain HTTP to the arbora `source.*` operations.
- **Storage**: N/A. Gates read files and git history; the engine stores the records.
- **Testing**: pytest under `tests/hooks/`. Each row names its test and proof level.
- **Target Platform**: Linux CI runners and developer machines
- **Project Type**: Library and command-line hooks
- **Performance Goals**: The fast set decides a landing in seconds. A row states any further budget.
- **Constraints**: Public files stay neutral and portable. A publish failure never changes a verdict.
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
specs/gates/                              existing: spec.md, plan.md, requirements.md, tasks.md, test-spec.md
pipelines_hooks/states_publish.py         new: publish row and task states (PIPE-GATES-R004.3)
pipelines_hooks/specs/contracts.py        new: contract-coverage gate (PIPE-GATES-R034)
pipelines_hooks/code/coverage_decrease.py new: coverage-decrease gate (PIPE-GATES-R049)
pipelines_hooks/specs/status.py           existing: calls publish_states
pipelines_hooks/cli.py                    existing: gate table and spec group
tests/hooks/test_states_publish.py        new
tests/hooks/test_contract_coverage.py     new
```

## Phase 0: Research

One unknown: where the build cache must live to meet the timing budgets. Its resolution is in [research.md](research.md).

## Phase 1: Design

### Existing wiring and graph automation

The spec-driven artifacts feed the engine graph (`MEDULLA-SDLC-R014`). The gates publish verdicts and computed states, so the graph and the spec-delivery page read one source (`MEDULLA-SDLC-R005.7`). A contract is the boundary registry. It names the provider row and the consumer row of a seam. The engine seam graph then routes a new requirement to both owners (`MEDULLA-SDLC-R014.4`). The gate `contract-coverage` enforces coverage on touched specs.

### Existing wiring

`reference/gate-standard.md` fixes the eight blocking checks and where each runs today: `format`, `hygiene`, and `secrets` at pre-commit; `types`, `tests-fast`, and `spec` at pre-push or pull request CI; `tests` on the affected subset at pull request and on the full suite at main and tags; `supply-chain` at main and tags. `pipelines_hooks/` publishes the shared gate modules through `pipelines-hook`, and `.pre-commit-hooks.yaml` exports the group hooks `secrets`, `spec`, and `tests-fast` to every consumer. The `tests-fast` gate already proves a gate can run over a diff scope rather than a full working copy. Nothing today states the two landing sides as one machine-checkable policy, and no gate runs against an engine tree with no checkout.

### Gate partition

PIPE-GATES-R001 publishes the split. The pre-land fast set is `format`, `hygiene`, `secrets`, `types`, and `tests-fast`. It runs server-side against the changeset's tree in seconds and alone decides whether the changeset lands. The post-land full set is the complement within the eight blocking gates: `spec`, `tests`, and `supply-chain`. It runs after landing. The partition lives in one machine-readable declaration beside the gate standard; the workflow contracts and the partition test read that declaration. A gate moves between sets only by changing the declaration under review. The full set reuses the existing `tests` and `supply-chain` behavior; it does not invent a second full suite.

### Failure policy

PIPE-GATES-R002 fixes the post-land decision. Auto-revert is the default: the failed changeset reverts without operator action. The gate runner classifies each failure as `product` or `infrastructure`; an unclassified failure is `product`. Fix-forward applies only when the owner opens a fix-forward task within 300 s of the failed verdict. A passing re-run never changes a product failure's decision, under the zero-flake policy. An infrastructure failure, such as a lost runner, may re-run once. A passing re-run records `infrastructure-rerun`. The decision record carries the gate ID, the changeset ID, the verdict, the failure class, the threshold that fired, and the evidence digest, and it is replayable. Pipelines publishes the policy; the engine stores the record beside the changeset. The 300 s window is a starting default; a measured latency on this platform replaces it.

### Tree-based execution

PIPE-GATES-R003 binds every blocking gate to the Medulla tree. A gate reads file content by path and blob digest. It needs no working copy. The contract is equality: the verdict and evidence digest on the tree agree with the same gate on a materialized checkout of the same revision. The engine supplies the tree reads; the served landing operations run the gates. No gate in either set may demand a checkout. A gate that still reads a local path is a defect against this row.

### Quality and release gates

The implementation runs this repository's own gates: format, hygiene, secrets, types, tests-fast, spec, and the affected tests, then the full suite on main. The partition and policy tests are ordinary tests under `tests/`, not new hooks.

### Amendments

- 2026-10-20: The engine tree reads arrive with the Medulla
  changeset tree (MEDULLA-SCM-R004). Until then the source provider interface
  and the disk provider serve the tree. The verdict-equality contract
  test runs on the disk provider. The `PIPE-GATES-R003` engine-tree fixture needs the
  engine reads. The consumer-side gates (format, hygiene, types, tests)
  run in the consumer environment. The runner fails closed on a gate the
  environment has not bound. The task window is half-open: a task opened
  exactly at the window edge does not open it.

### Engine records (PIPE-GATES-R004, PIPE-CONNSPEC-R009)

Two pipelines steps write lifecycle records to the engine. Each step uses plain HTTP to the
arbora operations and imports no ecosystem package. Gate runs publish verdicts (MEDULLA-SCM-R008).
The status generator compares its output with the engine-derived state (MEDULLA-SDLC-R005). The
release workflow posts no release record: arbora records each connector release from the package
index (ARBORA-HOST-R037). A failed post never changes a verdict or a status file.
### Migration waves (R006)

Repositories move to engine changesets one wave at a time. The order runs from the lowest risk to the highest: webarchiver, small connectors, the other connectors, skills with pipelines and the user interfaces, the Scion SDK with the harness, arbora, and Medulla last. RM-SCM-R001 and RM-SCM-R002 import history and keep the GitHub mirror in sync. A wave exits only when the mirror matches every landed changeset for 7 days. Wave 7 also needs two restores of the engine source from the mirror.

### Product names in spec text (R005)

The `spec-standard` check scans authored `specs/**/*.md` text against `pipelines_hooks/specs/third_party_names.toml`. A connector may name its own target system through the `[allow]` table. The check masks inline code, fenced code, URLs, link targets and spec IDs. A lowercase identifier, such as a connector ID, is not a product name.

- 2026-10-22: PIPE-GATES-R007 migrates the removed Meristem legacy-marker checker to the shared owner. Reuse tracked discovery and sanitized Git execution, explicitly selecting the target repository index rather than an ambient hook index. Keep the original pattern and historical exclusions, without a consumer-owned copy or a ninth blocking gate.

- 2026-10-22: PIPE-GATES-R008 and R009 rehome the removed lock-mirror and
  static import-boundary checks in the shared package. The metadata check
  preserves optional artifacts and the editable self-version omission.
  The import check reads consumer-owned package and module-prefix policy,
  uses sanitized tracked discovery, and has no obsolete adapter exemptions.
  Neither gate claims dynamic runtime coverage or changes the gate partition.

- 2026-10-26: PIPE-GATES-R016.92 extends the canonical
  `[tool.pipelines.container]` metadata with `state_volumes`, an exact list of
  `{name, target}` named-volume entries. The renderer emits each as a
  writable Compose `type: volume` mount and a matching top-level declaration;
  `config_mounts` remains the separate read-only bind contract under `/etc`.
  State entries reject host paths, path escapes, duplicate names or targets,
  read-only modes and unknown fields. Central migration accepts the existing
  short named-volume form and the canonical long form only when the
  top-level declaration matches the service mount.

### Design answers (publish, engine tree, warm slots)

- **Owner:** this repository: `pipelines_hooks/verdict_publish.py`, `states_publish.py`, `source_provider.py` and the `pipelines_hooks/ci/warm_slots/` package. The engine and arbora own the operations these call.
- **Cohesion:** one HTTP helper (`post_operation` in `pipelines_hooks/verdict_publish.py`) serves verdicts, states, the `states-agree` read and the engine tree reads; each warm-slot module has one job (definition, config, render, lifecycle, routing, budgets).
- **Dependency direction:** the gates call arbora over plain HTTP; nothing imports an ecosystem package. `config.py` imports `definition.py` and `budgets.py`; `definition.py` reaches `config.py` only under type checking.
- **Interface depth:** none beyond the existing `FileProvider` contract: `EngineTreeProvider` is a second implementation of it, and `SlotRuntime` is the one injection point of the lifecycle, with `SshHostRuntime` and the test double as callers in `pipelines_hooks/ci/warm_slots/cli.py` and `tests/hooks/test_warm_slot_lifecycle.py`.
- **Special cases:** a gate that could not run is recorded as a failed verdict; an absent endpoint skips the publish with a log line; an unserved operation is an advisory finding in `states-agree` and a cannot-run in the engine tree read.
- **State:** the engine holds every record; the timings file of a slot pool is the only local state and is appended through `record_timing`.
- **Environment:** `PIPELINES_ARBORA_ENDPOINT` and `PIPELINES_ARBORA_TOKEN` (declared in `pipelines_hooks/core/settings.py`) and the CI repository and revision variables; the warm-slot knobs live in the one `.config/warm-slots.toml` file.

### Warm build slots (PIPE-GATES-R070 to R075)

One image per repository pin set and one configuration file render to four runtimes through one function per runtime. The cache sits on local solid-state storage outside the checkout. Lifecycle commands share the runtime adapters. Routing and credential isolation are workflow checks, so a fork pull request cannot reach a slot.

### Gates moved from repository governance (PIPE-GATES-R076 to R084)

Each row extends the live hook it names; the planned rows add a test or a small module beside the same call path. The clone rows share `enforce` in `pipelines_hooks/clones/jscpd_gate.py`: `R078` fixes the merge-base measurement, `R079` makes an unevaluable change fail closed and `R080` keeps a move from counting. The distinct-pair register stays in `pipelines_hooks/clones/ledger.py`. Digest verification of a tree extends the `FileProvider` contract of `PIPE-GATES-R003` and never calls Git.

### Explicit state machines (PIPE-GATES-R085 to R086)

Article XXXI states the rule; `R085` keeps it whole with a constitution test. `R086` adds one staged hook and one census hook that share one rule set, so the two languages never drift.

Design. `.pre-commit-hooks.yaml` gains `state-machine-shape` (stages pre-commit and pre-push) and `state-machine-census` (stage manual) after the `no-stub` entry. Both run `pipelines-hook`, which `pipelines_hooks/cli.py:48` maps to `pipelines_hooks/code/state_machine.py::main`. `main` lists the files, calls `read_python` (`state_machine_py.py`, the `ast` module) or `read_rust` (`state_machine_rs.py`, a tree-sitter syntax tree), calls `bind_tests` (`state_machine_tests.py`) for each declared machine, and calls `findings` (`state_machine_rules.py`) for each `Machine`. The `Machine` and `Finding` records live in `state_machine_model.py`. The split keeps each file within the ten-function limit.

Detection. A type is a Python class or a Rust `struct` or `enum`. A status field is named `status`, `state`, `phase`, `stage` or `lifecycle`. An implicit machine is a type with a status field, lifecycle flags or lifecycle timestamps and no declared table or function. A declared machine has a constant named `LEGAL`, `TRANSITIONS` or `EDGES`, or a function named `transition`, `apply` or `step` that returns or raises a type ending in `Refused`. Test code is skipped. Receiver resolution is by `self`, then by field name within the package or crate.

Finding codes. Rule 1 `SM-MULTI-ASSIGN`. Rule 2 `SM-STRING-STATUS`. Rule 3 `SM-LIFECYCLE-FLAGS`. Rule 4 `SM-UNTESTED-EDGE` and `SM-NO-REFUSAL-TEST`. Rule 5 `SM-NO-DECLARATION`. Rule 6 `SM-UNREACHABLE`, `SM-DEAD-END`, `SM-TERMINAL-NOT-ABSORBING`, `SM-NONDETERMINISTIC`, `SM-UNTESTED-REFUSAL` and `SM-NO-INITIAL` (R086.9). Rule 2 also has the softer `SM-STRING-VALUE` (R086.13): a string status on a value, a type whose status is set only at construction. Rule 7 `SM-UNRESOLVED-RECEIVER` (R086.11) is a use of a status field whose receiver type does not resolve; its type column reads `<unresolved>`. The ontology rule `SM-ONTOLOGY-NOT-CORE-ROLLED` comes from `connector-ontology-map graph-check` (R086.6). Output is `<file>:<line> <type> <code> rule <n>`. Exit 0 is clean, 1 is findings, 2 is a gate that could not run.

Fixtures. `tests/hooks/fixtures/state_machine/py/` and `.../rs/` each hold five directories: `two_assigners`, `string_compare`, `lifecycle_flags`, `no_refusal_tests` and `compliant`. The compliant directory holds a full table, one test per edge and a refusal test.

Algebraic checks (PIPE-GATES-R086.9, R086.10). A declared table is a sparse matrix of states by events, and a missing cell is a refusal. `algebra_findings` runs five checks over `Machine.edges`: reachability from `INITIAL`, no non-terminal dead end, absorbing terminal states, at most one target per cell, and a refusal test for every missing cell. Research notes are in `specs/gates/research.md`.

Pre-untangled design for these rows, one line per answer.

- Owner. This repository, unit `pipelines_hooks/code/state_machine_algebra.py`. Consumers declare only `INITIAL` and `TERMINAL` beside their table.
- Cohesion. The five checks read one `Machine` and share one edge index, so they sit in one module. The readers only record fields; they hold no graph logic.
- Dependency direction. `state_machine_algebra.py` imports `state_machine_model.py` only. `state_machine_rules.py` imports it. No import points upward.
- Interface depth. One public function, `algebra_findings`. The edge index and the five checks stay private.
- Special cases. None per language. The Python and Rust readers fill the same `Machine` fields, so no branch tests the language.
- State. A hook run has no lifecycle. The machine under test is data, and the checks hold no state.
- Environment. No new setting. The checks apply to every declared table.

Two call sites. `algebra_findings` is reached from `main` through `findings` in the staged mode and in the census mode, for both readers. Each path has a fixture in R086.10.

Order and sizing. R086.1 first, then R086.2 to R086.4 in parallel, then R086.5 and R086.6. The rollup is delivered last. Its census is red until the consumer machine rows are verified, so those rows land first. Each child scores 6 or less: one to three modules, one repository, and no more than two roots. R086.5 and R086.6 own the registration and the ontology wiring.

Census precision (PIPE-GATES-R086.20 to R086.28). The census over arbora left 29 receivers `<unresolved>` and two false findings, and each had a cause in the resolver, not in the code it read. One `PackageIndex` (`state_machine_types.py`) is built once per run from every Python source and keyed by module path; the resolver reads classes, return annotations and imports through it, so chains, call results and tuple unpackings cross files (`.21`, `.22`). The scope binds comprehension clauses at their target (`.20`), displays and container returns give element types (`.24` to `.26`), and a union is split into arms (`.23`). Two rules remove findings that were never lifecycles: a flag nothing assigns after construction (`.27`) and a status that is only recomputed and copied (`.28`). No rule adds a baseline, allowance or suppression: every change makes the reader resolve more, or defines precisely what a lifecycle is.

### Layers policy and census adoption (PIPE-GATES-R086.7, R086.8, R088.1 to R088.3)

Pre-untangled design for these rows, one line per answer.

- Owner. This repository, units `pipelines_hooks/code/coupling.py`, `coupling_cargo.py` and `state_machine.py`. Consumers own only their policy tables.
- Cohesion. The policy reader sits beside the scan that uses it. The Cargo reader is a separate module, because it changes with Cargo and not with Python imports.
- Dependency direction. `coupling_cargo.py` imports `coupling.py` for `Layer` and the printer; `coupling.py` imports nothing from it. No import points upward.
- Interface depth. Two public entry points, `coupling` and `state-machine-census`. Readers, loaders and rule sets stay private to the package.
- Special cases. None. A Python unit and a Cargo package use the same entry shape and the same findings, so no branch handles one repository by name.
- State. A hook run has no lifecycle. The `mode` key is configuration with two values, `staged` and `blocking`, and the change between them is a reviewed edit.
- Environment. A consumer varies only its `pyproject.toml` table. No script lives in a consumer for this purpose.

Sequence. `.1` first (the shape that scion-sdk and arbora already use), then `.2` (medulla), then `.3` per consumer after the tagged release. `R086.7` then `R086.8` follow the readers. Each row scores 6 or less: one module, one repository.

### Connector surface standard (PIPE-GATES-R014)

`reference/connector-surface.md` is the standard. `connector-surface-audit` reads one checkout and assembles one record in `audit_connector`. Three modules keep each check small. `connector_surface_tools` reads tools and resources with an AST walk. `connector_surface_contracts` reads the SDK builder calls of `connector_contracts.py`, or Turtle typed with the SDK contract vocabulary. `connector_surface_prompts` checks each prompt as an agent definition. The static tool list derives `<prefix>_<method>` from the declared client class; the SDK self-check (`SCION-CONNECTOR-CONTROL-R916.4`) proves the live list. The `surface` member of `connector-standard` runs the audit in every connector repository. The fleet census reads each repository through `git archive`, so shared checkouts keep their worktrees. Earlier text required an `owl:imports` of the core ontology and the provider entry-point groups; both are now gaps, because packs extend core classes and the SDK finds content by convention.

## Phase 2: Task approach

tasks.md carries one numbered task line for each new row. Tasks run producer first. A task marked `[P]` may run in parallel with its neighbours.

## Complexity Tracking

none

## Build contract

Each row names its test. The repository pre-commit and pre-push hooks and the pull request gates apply. No row may use a suppression or a ratchet. The new gate module must stay under the complexity and duplication limits of this repository.

## Production caller chain

- Verdicts: `run_gate_on` at `pipelines_hooks/gate_runner.py:64` calls `publish_verdict` (`PIPE-GATES-R004.1`).
- States: `main` at `pipelines_hooks/specs/status.py:110` calls `publish_states` (`PIPE-GATES-R004.4`).
- Connector surface: hook `connector-standard` runs `standard.main`, whose `surface` member (`pipelines_hooks/connector/standard.py:15`) calls `audit_connector` at `pipelines_hooks/hygiene/connector_surface.py:346` (`PIPE-GATES-R014.8`).
- Contracts: hook `spec` at `.pre-commit-hooks.yaml:45` reaches the group at `pipelines_hooks/cli.py:80`, which runs `contract-coverage` (`PIPE-GATES-R034.3`).

## Cross-repo seams

- `MEDULLA-SDLC-R005.7` consumes the published states.
- `MEDULLA-SDLC-R014.4` ingests the contracts as a seam graph.
- `ARBORA-OPS-R853` serves the `spec.status` read.
- `SCION-CONNECTOR-CONTROL-R916.2` provides the declaration builders the surface gate reads (`PIPE-GATES-R014.5`); contract `contracts/connector-surface-declarations.md`.
- `SCION-CONNECTOR-CONTROL-R916.8` provides the prompt agent-definition fields (`PIPE-GATES-R014.3`).
- `MEDULLA-SRC-AUTH-R001` resolves routing from the data locations (`PIPE-GATES-R014.7`).
- `SCION-CONNECTOR-CONTROL-R961.5` provides the agent coverage table (`PIPE-GATES-R134.1`); contract `contracts/agent-coverage.md`.
- `SCION-CONNECTOR-CONTROL-R960.1` provides the verb-derived effects (`PIPE-GATES-R135`); contract `contracts/connector-effect-declarations.md`.
- Connector declaration: `SCION-CONNECTOR-CONTROL-R963.1` and `SCION-CONNECTOR-CONTROL-R963.18`, consumer `PIPE-GATES-R014.19`; see [contracts/connector-declaration.md](contracts/connector-declaration.md).

### First-try release gate (`PIPE-GATES-R107`)

Delivered last, after the usability rows `ARBORA-FLEET-R092.1` to `.5`, the suite `ARBORA-FLEET-R093` and the harness `ARBORA-FLEET-R094`. One hook `mcp-first-try` in `pipelines_hooks/mcp_first_try/` holds a pure `verdict` over the report, the declared configuration and the previous release report, plus a transition table for the run states. The seam is the contract `contracts/mcp-first-try-report.md`. The release workflow runs the hook and attaches the report. The 0.90 threshold is recorded in `research.md`.

### Dependency policy (`PIPE-GATES-R109`)

One rule, two surfaces. The rule `DEP_NOT_CENTRALIZED` lives in `pipelines_hooks/supply_chain/centralized.py` and reads one `pyproject.toml` against the table `pipelines_hooks/core/sdk_extras.py` (the packages `scion-sdk` carries, by extra). The commit-time hook `sdk-conformance` (`PIPE-GATES-R013`, rule R040) and the blocking `supply-chain` gate read the same table; the table derives from an installed `scion-sdk` when present. Enforcement is staged by a date constant (`CENTRALIZED_BLOCKING_FROM`), warning before it and failing from it, the form `PIPE-READINESS-R002` uses.

The scheduled audit is `scripts/dependency_audit.py` run by `.github/workflows/dependency_audit.yml`: GraphQL batches for repository metadata, one contents request per lock, a request ceiling, package-index lookups outside the GitHub budget, and one tracking issue. It checks the table against the `scion-sdk` `pyproject.toml` (`DEP_EXTRAS_STALE`), so the table and the SDK cannot drift silently. The SDK side is `SCION-CENTRALIZED-CAPABILITIES-R059`; the rollout plan and the open questions are in `research.md`.

### Advisory security scans (`PIPE-GATES-R111`)

Two advisory workflows carry the security scans: `.github/workflows/codeql.yml` runs the code-scanning analysis on pull requests, pushes to main and a weekly schedule; `.github/workflows/dependency-review.yml` reviews the dependency changes of every pull request and posts the summary as a pull-request comment with `warn-only`, so it always completes. Both pin every action to a full commit SHA with a version comment, hold only the scopes their steps need (`security-events: write` for the analysis upload, `pull-requests: write` for the comment) and declare no `workflow_call` interface, so no caller can pull them into a release lane. They enter neither gate set (`pipelines_hooks/gate_sets.toml` lists hook gates only) and are not required checks; the ruleset audit keeps main on the single required check `CI required` (`PIPE-GATES-R048`). The contract test `tests/test_additive_security_workflows.py` proves the invariants. The weekly advisory report (`advisory.yml`) and the scheduled dependency audit (`PIPE-GATES-R109`) stay unchanged.

### Crypto agility (`PIPE-GATES-R112`)

The reference document `reference/crypto-agility.md` is the one statement of the cryptographic posture: TLS 1.3 preferred, the RFC 10024 hybrid key exchange where peers support it, the migration path to ML-KEM, ML-DSA and SLH-DSA per FIPS 203, FIPS 204 and FIPS 205, the phase-out list with the approved stopgap sizes, the CBOM-style crypto inventory in four categories, centralized swappable selection and the quarterly re-inventory. The inventory expectation is advisory: it enters no gate set and blocks no push, pull request or release (`pipelines_hooks/gate_sets.toml` lists the blocking gates only). The contract test `tests/test_crypto_agility_doc.py` proves the document content and the README link. A blocking inventory gate would need its own row and a gate-set change under review.

### Lean toolchain boundary (`PIPE-GATES-R113`)

The boundary "the engine never spawns lean or lake outside a connector" is enforced by the grep-style gate `lean-boundary` (`pipelines_hooks/hygiene/lean_boundary.py`, hook stages pre-push and manual): the tracked Python and Rust sources of a repository are scanned for a `subprocess`, `os` spawn or a `Command::new` call whose first argument names `lean` or `lake`, and a repository that declares the `scion_sdk.connector` entry point is exempt because its connector package owns the toolchain call. Each violation prints `LEAN_SPAWN_OUTSIDE_CONNECTOR <path>:<line>` and exits 1. The engine reaches machine-checked proofs through the connector's served tools and records the returned receipts through its claim surface; it never wraps a statement into a generated workspace project and never runs the checker itself. The hook enters no gate set (`pipelines_hooks/gate_sets.toml` lists the blocking gates only); consumer repositories wire it at pre-push as a follow-up, once the hook id exists on pipelines `main`.

### Agent coverage of served tools (`PIPE-GATES-R134`)

One new member of `connector-standard`, `pipelines_hooks/connector/agent_coverage.py`, runs the SDK's own check in the connector's interpreter and prints its findings. It adds two checks: no derived file is tracked, and the packed table, prompts and drafts of a wheel belong to its live surface. The release build derives them with `PIPE-GATES-R134.7`. The rules, the table and the acting-agent choice stay in the SDK, so the gate and the builder cannot disagree. The probe follows `pipelines_hooks/connector/effects.py` and shares `pipelines_hooks/connector/served_tools.py`. The member runs after `effects`, because coverage is computed from effects. The gate lands last: the SDK release, the fleet propagation, then this commit. `PIPE-GATES-R135` removes the name tables from the effects gate in the same way: the SDK's verb derivation is the one classifier.

### Query-security gates (`PIPE-GATES-R114`)

Two published gates close the query-security pair. `sql-interpolation` (`pipelines_hooks/code/sql_interpolation.py`, hook stages pre-push and manual) parses every tracked Python source and refuses an interpolation construct — an f-string, a percent-format, a concatenation or a `format` call — whose literal text is SQL-shaped: an anchored statement verb (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `REPLACE`, `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `GRANT`, `REVOKE`, `WITH`) plus a clause marker (`FROM`, `WHERE`, `JOIN`, `INTO`, `VALUES`, `SET`, `ON`, `USING`, `HAVING`, `GROUP BY`, `ORDER BY`, `LIMIT`, `RETURNING`, `TABLE`, `INDEX`, `UPDATE`). Within an f-string the slot decides the verdict: a value slot is always a finding, and an identifier slot passes only through a recognized guard — the fleet's identifier-validation family, a one-hop local helper that calls it, a driver quoting primitive, a `*IDENTIFIER*` regex `fullmatch`, an ALL-CAPS constant or a module-level guard-assigned constant. Each violation prints `SQL_INTERPOLATION <path>:<line>` and exits 1.

`select-star` (`pipelines_hooks/code/select_star.py`, hook stages pre-push and manual) refuses a `SELECT` that projects a bare or table-qualified `*`: tracked `.sql` files are scanned comment-aware, Python string literals through the AST with docstrings excluded structurally, and TypeScript/JavaScript string and template literals through a small scanner. Each violation prints `SELECT_STAR <path>:<line>` and exits 1; `COUNT(*)`, comments and test paths are never findings.

Both gates state their denominator (`0 violations in N files`), refuse an empty universe with exit 2 (a gate that reads nothing proves nothing), and fail closed on a syntax error or a configuration error. Per-repo policy is only `[tool.pipelines_hooks.sql_interpolation]` and `[tool.pipelines_hooks.select_star]`, each an `exclude` glob array. Neither hook enters a gate set (`pipelines_hooks/gate_sets.toml` lists the blocking gates only); the weekly advisory workflow reports them by id — `PIPE-GATES-R115` names both in the advisory default gates input and the gate standard lists them — and promotion to ci-gates or pre-commit is a follow-up decision.
