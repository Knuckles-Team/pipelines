# Arbora ecosystem constitution

This constitution states the principles that every repository of the ecosystem follows. Each principle traces to a gate, a standard or a test that enforces it today. A `plan.md` Constitution Check answers the "Plan check" question of each article.

**Version**: 1.16.0 | **Ratified**: 2026-10-31 | **Last amended**: 2026-12-22

## Core Principles

### I. One owner per concept

Each concept, fact, decision and operation has exactly one owning repository. Other repositories reference the owner by stable ID and never keep a copy.

An environment (a deployment repository for one site) holds configuration only, with zero custom code. Its needs are met by configuring standard, specified ecosystem features. A bespoke script that encodes behaviour there, such as one that defines an identity-provider client, is a gap in the owning repository: file it as a feature row in that owner's `specs/` and replace the script with configuration.

*Rationale*: Two owners drift apart. A second planner, store or policy table for an owned capability is a defect, not a convenience.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: coupling, sdk-conformance, connector-standard, spec-standard -->
- `coupling`: coupling
- `sdk-conformance`: Connector uses SDK capabilities instead of its own copies (warns)
- `connector-standard`: Connector standard - no committed central files, shared codespell, security checks, API parity, skills, connector surface, tool effects, closed schemas and install names
- `spec-standard`: Spec standard - names, file set, title, index
<!-- generated:end -->

Standards and tests:

- [Ecosystem boundaries](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md): repository table, routing procedure and forbidden-import matrix.
- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the Ownership boundaries section.
- `tests/hooks/test_coupling.py`, `tests/hooks/test_sdk_conformance.py`.

**Plan check:** Does the plan name one owning repository per part, file each part in that owner's `specs/`, and leave environment repositories with configuration only?

### II. Extend before you create

A change starts with a search of the existing specs and code. It extends the owning spec or the live component. It creates a new one only when no owner exists, and records the search.

*Rationale*: Parallel lanes otherwise produce duplicate implementations and duplicate specs. An audit or review never owns a spec of its own.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: spec-standard, spec-decomposition, spec-bind-suggest -->
- `spec-standard`: Spec standard - names, file set, title, index
- `spec-decomposition`: Spec decomposition - requirements/tasks/test-spec/status.json IDs agree
- `spec-bind-suggest`: Spec bind suggest - rank existing tests that may verify a SPECIFIED or LANDED row (read-only)
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the Extend first and Audits sections.
- `tests/test_spec_standard.py`, `tests/hooks/test_spec_bind_suggest.py`.

**Plan check:** Does the plan record the search for an owning spec and component, and extend the owner where one exists?

### III. Specs describe the current state only

A spec and its rows state what is true now. The generator computes the state of every row from rows, `Spec:` trailers and bound tests. Git holds history.

*Rationale*: A hand-written status or a history view goes stale. A computed state cannot disagree with the code.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: spec-standard, spec-status, spec-trailers -->
- `spec-standard`: Spec standard - names, file set, title, index
- `spec-status`: Spec status - generated specs/*/status.json matches requirements.md, git history and test bindings
- `spec-trailers`: Spec trailers - verified delivery or constrained evidence withdrawal
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the States and The gate sections.
- `tests/test_spec_standard.py::test_status_header_is_a_finding`, `tests/hooks/test_spec_status.py`, `tests/hooks/test_spec_trailers.py`.

**Plan check:** Does every new row state present behavior, with its test named, and no state or history text?

### IV. Requirements are neutral and controlled

Specs, plans and tasks describe our capability in generic terms and open standards. They never name a third-party product or vendor. A product name may appear only in a dependency manifest, in vendored-source attribution or in an upstream pin, such as the upstream source line of a vendored skill. Requirement text never carries one. Sentences hold 20 words or fewer and use `must`, `should` or `may`.

*Rationale*: A product name dates a requirement and ties it to a vendor. Short, uniform sentences make a requirement testable.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: spec-standard, ste-staged, ste-census, ste-staleness-census -->
- `spec-standard`: Spec standard - names, file set, title, index
- `ste-staged`: MEDULLA-STE-Lite - staged or CI docs, diff-scoped
- `ste-census`: MEDULLA-STE-Lite census - every in-scope doc, enforced
- `ste-staleness-census`: Doc staleness census - every in-scope doc, enforced
<!-- generated:end -->

Standards and tests:

- [Wording standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ste.md) and the Wording section of the spec standard.
- `tests/test_spec_third_party_names.py`, `tests/hooks/test_ste.py`.

**Plan check:** Does the new spec text avoid third-party product names and keep each sentence to 20 words or fewer?

### V. Hard cutover, no legacy path

A change that replaces a path removes the old path in the same release. The repository holds no fallback, shim, alias, compatibility layer or "remove later" row.

Hard cutover applies to code, not to stored data. Data written by the last production release still opens under the next release. That covers a store, a journal, a signed record and a persisted or signed wire identifier. The next release carries a one-way migration for that data. A release-blocking test writes the data with the published previous release and opens it with the new one.

*Rationale*: A kept legacy path doubles the surface to test and never gets removed. The operator upgrades; the code does not carry the past. An operator cannot upgrade a store that the new release refuses to open, so stored data always has a migration path.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: no-legacy-concepts, sprawl, no-stub, stubs, lockfile-version-mirrors -->
- `no-legacy-concepts`: No legacy numeric-pillar concept markers
- `sprawl`: Anti-sprawl (versioned clones, merge artifacts, tracked binaries)
- `no-stub`: No production stub markers or unmarked NotImplementedError
- `stubs`: No stub bodies and no deferred-work comments
- `lockfile-version-mirrors`: lockfile-version-mirrors
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the Rules section deletes a duplicate hook rather than keeping it.
- `tests/hooks/test_no_legacy_concepts.py`, `tests/hooks/test_hygiene.py`, `tests/hooks/test_code.py`.

**Plan check:** Does the plan delete the old path, with its callers, in the same release, and add no shim or alias? Does data written by the last production release migrate and open, proved by a release-blocking upgrade test?

### VI. Names carry no version suffix

A component, module, class or file name never carries a version marker such as `V1`, `v2` or `_new`. The version lives in package metadata and in the wire contract.

A rename of a name that is serialized is a wire change. It moves every digest, golden vector, receipt and replay record that covers the name. The same commit recomputes them, and the tests run against the final tree.

*Rationale*: A suffixed name freezes a stale generation next to the live one and invites a second implementation. A rename done only to satisfy a naming rule once changed a certificate digest, and the committed golden value was stale on arrival.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: sprawl, connector-name, project-version-sync -->
- `sprawl`: Anti-sprawl (versioned clones, merge artifacts, tracked binaries)
- `connector-name`: Connector names agree with the declared fleet name
- `project-version-sync`: Project version sync - metadata, source and documentation agree with one canonical bump configuration
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the `sprawl` member covers versioned clones.
- `tests/hooks/test_hygiene.py`, `tests/hooks/test_connector_name.py`, `tests/hooks/test_project_version_sync.py`.
- Wire rename gate: the golden-vector test of the owning unit fails when a digest is stale; the `PIPE-GATES` spec files the shared check.

**Plan check:** Does every new name describe intent, with no version or generation suffix, and does a renamed serialized name recompute its digests in the same commit?

### VII. One engine, no second database, no sync

Facts and durable state live in one engine. No repository keeps a second database, a mirror or a sync job for them. An external database is a connector source.

*Rationale*: A copy of a fact needs a sync, and a sync needs a conflict policy. One engine removes both.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: coupling, sdk-conformance, import-cycles -->
- `coupling`: coupling
- `sdk-conformance`: Connector uses SDK capabilities instead of its own copies (warns)
- `import-cycles`: Import cycles - zero eager cycles
<!-- generated:end -->

Standards and tests:

- [Ecosystem boundaries](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md): the forbidden-import matrix lists the storage packages each repository must not import.
- `tests/hooks/test_coupling.py`, `tests/hooks/test_dependency_cycles.py`.

**Plan check:** Does the plan store every fact in the one engine, with no second store or sync job?

### VIII. Ask the graph, not a bespoke operation

A catalog, lineage or source question is answered by a general query over the graph, through an existing intent tool. A new read operation is added only when no query can express it.

*Rationale*: A per-question read operation multiplies the served surface. The ontology and its competency questions already answer the question.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: connector-ontology-map, connector-surface-audit -->
- `connector-ontology-map`: Propose and apply parent classes for orphan connector ontology classes (manual)
- `connector-surface-audit`: Connector accounts for its MCP surface: typed tools, resources, agent prompts, skills, core-rolled ontology with contracts, links and data locations (reports)
<!-- generated:end -->

Standards and tests:

- [Ecosystem boundaries](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md): the worked examples route reads to the graph.
- `pipelines_hooks/hygiene/ontology_cqs.json`, `tests/hooks/test_ontology_graph_check.py`.

**Plan check:** Can every read in the plan be a graph query, and does the plan add no per-question read operation?

### IX. Connectors depend on the SDK and are called through arbora

A connector reaches its external system only through the SDK. It depends on the SDK alone. It serves one tool per API operation and serves skills, prompts and resources the fastmcp way. Callers reach a connector through arbora.

Every transport of a connector or server, such as stdio and HTTP, uses one wiring path. The same actor, entitlement and policy path serves each transport. The transport only supplies the credential. Running without authentication on a local loopback or stdio deployment is a supported mode. A destructive operation stays protected in that mode. When the client cannot prompt, the operation must require explicit confirmation through a documented parameter. A server never skips that check. A server never fails the connection in place of refusing the call.

One exception to the confirmation exists: the approval bypass of a person. A person may switch it on for themselves only. A command at the host is the only switch, and the default is off. Anyone can read at any time for whom it is on. While it is on, a request of that person counts as approved, for every kind of action. Each use is recorded before its effect. The bypass gives no new right, and a request of a third party still needs its approval.

*Rationale*: One transport, auth and TLS implementation serves every connector. Condensed action tools hide operations from callers and from the audit. A second wiring path per transport lets policy differ between transports.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: connector-standard, connector-name, connector-graphql, sdk-conformance, connector-surface-audit, release-standard -->
- `connector-standard`: Connector standard - no committed central files, shared codespell, security checks, API parity, skills, connector surface, tool effects, closed schemas and install names
- `connector-name`: Connector names agree with the declared fleet name
- `connector-graphql`: Connector GraphQL is declared via the SDK graphql extra (warns)
- `sdk-conformance`: Connector uses SDK capabilities instead of its own copies (warns)
- `connector-surface-audit`: Connector accounts for its MCP surface: typed tools, resources, agent prompts, skills, core-rolled ontology with contracts, links and data locations (reports)
- `release-standard`: release standard (connector calls the shared container pipeline; npm package calls the shared npm lane; warns)
<!-- generated:end -->

Standards and tests:

- [Ecosystem boundaries](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md): Connectors row and forbidden-import matrix.
- The connector builder of `scion-sdk` (`scion-connector`, with the `connector-builder` skill): tools, sources, ontology, prompts, skills and tests.
- `tests/hooks/test_connector_name.py`, `tests/hooks/test_connector_surface.py`, `tests/hooks/test_connector_graphql.py`, `tests/hooks/test_sdk_conformance.py`.

**Plan check:** Does the connector depend on the SDK alone, serve one tool per operation, get called only through arbora, and give every transport one wiring path?

### X. Every ontology class rolls up to the core

Every pack class extends a core class. A pack never imports the core ontology as a bridge. A parent is a reviewed class, never an invented one.

*Rationale*: An orphan class is invisible to cross-source questions. Rolling up keeps one vocabulary.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: connector-ontology-map -->
- `connector-ontology-map`: Propose and apply parent classes for orphan connector ontology classes (manual)
<!-- generated:end -->

Standards and tests:

- `pipelines-hook connector-ontology-map graph-check` reports unreachable and unrolled classes.
- `tests/hooks/test_ontology_graph_check.py`, `tests/hooks/test_ontology_orphan_map.py`.

**Plan check:** Does each new ontology class extend a core class, with no import of the core ontology?

### XI. Code stays small, simple and unduplicated

Functions, files and classes stay inside the KISS limits. Complexity stays inside the cyclomatic and cognitive caps. New clones of existing code are refused. The numbers are in the thresholds table.

Simple also means designed, not patched. Code that changes together lives together, and code that changes for different reasons is not tied together, so a change lands in one place. Interfaces are deep: a small surface hides a lot of behaviour, and a wrapper that only forwards a call is removed. Dependencies and call order are explicit: no hidden global state and no unstated sequence. Dead code, unused parameters and speculative generality are deleted, not kept for later. A new abstraction (an interface, trait, protocol, base class, port, factory, wrapper or option parameter) is added only when two call sites need it today. One caller gets the concrete code; the abstraction is extracted when the second caller lands, in that change. A defect is fixed by redesigning the cause; a special-case branch that patches one symptom is a sign the design is wrong, and the count of special cases is the measure of progress. Tests assert behaviour through the public surface and fail only on a regression, never on a refactor. The redesign procedure is the `codebase-untangle` skill in universal-skills.

*Rationale*: Small units are testable and reviewable. Duplicates drift apart. One tool measures each property.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: kiss-staged, kiss-census, complexity, dupehound-changed, jscpd-differential, jscpd-census, scanner-versions -->
- `kiss-staged`: KISS - staged Python/Rust, diff-scoped
- `kiss-census`: KISS census - every tracked file plus orphan modules, enforced
- `complexity`: Complexity (cccc) - no new or worsened function over the caps; census when [tool.complexity] asks
- `dupehound-changed`: Clone gate - changed functions (dupehound)
- `jscpd-differential`: Clone gate - new blocks (jscpd, merged-tree differential)
- `jscpd-census`: Clone census - tracked tree (jscpd, advisory)
- `scanner-versions`: Pinned native scanners are installed at their exact versions
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the Advisory checks section lists the clone and complexity gates.
- `tests/hooks/test_kiss.py`, `tests/hooks/test_complexity.py`, `tests/hooks/test_clones.py`, `tests/hooks/test_structural_limits.py`.

**Plan check:** Do all new and changed units stay inside the limits in the thresholds table, with no copy of existing code, no dead or pass-through code, no hidden state, no special case that a redesign would remove, and no new abstraction with fewer than two current call sites?

### XII. No ratchets and no suppressions

A finding is fixed at its cause. A threshold is never raised to fit what passes, a finding is never suppressed, and a baseline never hides debt. Debt stays visible in the census.

*Rationale*: A ratchet turns a gate into a record of past failures. Exposed debt gets paid down.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: swallowed-errors, event-loop-blocking, kiss-census, complexity, pre-commit-patch-safety -->
- `swallowed-errors`: Swallowed errors - no cause-dropping handler added
- `event-loop-blocking`: Event-loop blocking - no blocking call added in async code
- `kiss-census`: KISS census - every tracked file plus orphan modules, enforced
- `complexity`: Complexity (cccc) - no new or worsened function over the caps; census when [tool.complexity] asks
- `pre-commit-patch-safety`: No live uncommitted work parked in the pre-commit patch cache
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): a hook that only keeps another gate passing is deleted.
- The header of `.config/kiss.toml` states that the file is not a baseline.
- `tests/hooks/test_code.py`, `tests/hooks/test_hygiene.py`, `tests/hooks/test_complexity_exempt_score.py`.

**Plan check:** Does the plan fix each finding at its cause, with no raised limit, suppression or baseline entry?

### XIII. Zero flakes

A test either passes or fails for a reason. A gate never counts a re-run pass for a product failure. A flaky test is fixed at its cause and proved by repeated parallel runs.

*Rationale*: A gate that passes on retry measures luck. Only a lost runner or similar infrastructure failure may be re-run, and the run states it.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: tests-fast, test-layout, gate-set -->
- `tests-fast`: Fast tests - only the tests the pushed diff affects (120 s cap)
- `test-layout`: Test layout independence - isolated order and fixture inventory
- `gate-set`: Gate sets - run the pre-land fast or the post-land full set against a source
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the Gate sets section classifies a failure as product or infrastructure.
- `tests/hooks/test_landing_policy.py`, `tests/hooks/test_test_layout_independence.py`, `tests/hooks/test_fast_tests.py`.

**Plan check:** Do the new tests pass in any order and in parallel, with no gate that accepts a re-run pass?

### XIV. Compile first, then review

Verification runs the cheapest decisive check first: format, hygiene, secrets, types, then the affected tests. A reviewer reads a change only after it compiles and the fast set passes.

*Rationale*: A compile failure found at review wastes a human pass. The fast set decides in seconds.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: gate-set, tests-fast, uv-lock-check -->
- `gate-set`: Gate sets - run the pre-land fast or the post-land full set against a source
- `tests-fast`: Fast tests - only the tests the pushed diff affects (120 s cap)
- `uv-lock-check`: uv.lock is current (uv lock --check; never mutates)
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the Gate sets section declares the fast set.
- `pipelines_hooks/gate_sets.toml`, `tests/hooks/test_gate_sets.py`.

**Plan check:** Does the plan name the fast-set commands that run before review?

### XV. Python 3.14 standard, 3.12 floor

Everything that runs uses Python 3.14. Package metadata keeps a 3.12 floor, tooling targets that floor, and each repository has one backward leg on 3.12.

*Rationale*: One runtime keeps environments equal. The floor keeps downstream users supported.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: project-version-sync, uv-lock-check, lockfile-version-mirrors -->
- `project-version-sync`: Project version sync - metadata, source and documentation agree with one canonical bump configuration
- `uv-lock-check`: uv.lock is current (uv lock --check; never mutates)
- `lockfile-version-mirrors`: lockfile-version-mirrors
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the Python version section.
- [CI standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ci-standard.md): the `backward-python` input.
- [Python wheel release readiness](https://github.com/Knuckles-Team/pipelines/blob/main/reference/python-release-readiness.md).

**Plan check:** Does the change run on Python 3.14, use no syntax newer than 3.12, and keep the one 3.12 leg?

### XVI. Install and deploy only from published releases

Every package installs from the public package index. A deployment uses a published release. A git, path or URL source is a development aid and never a release dependency.

*Rationale*: A source install cannot be reproduced or audited. A published release has one digest and one identity.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: dependency-readiness, packaging-roles, uv-lock-check, supply-chain, release-standard -->
- `dependency-readiness`: RELEASE dependency readiness (repository-manager)
- `packaging-roles`: Packaging role/extra closure (explicit contract and evidence paths)
- `uv-lock-check`: uv.lock is current (uv lock --check; never mutates)
- `supply-chain`: Immutable workflow, container and dependency sources
- `release-standard`: release standard (connector calls the shared container pipeline; npm package calls the shared npm lane; warns)
<!-- generated:end -->

Standards and tests:

- [Ecosystem boundaries](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md): the opening rule on package installs.
- [Python wheel release readiness](https://github.com/Knuckles-Team/pipelines/blob/main/reference/python-release-readiness.md), [container runtime](https://github.com/Knuckles-Team/pipelines/blob/main/reference/container-runtime.md) and [publication identity](https://github.com/Knuckles-Team/pipelines/blob/main/reference/publication-identity.md).
- `tests/hooks/test_dependency_readiness.py`, `tests/hooks/test_supply_chain.py`, `tests/test_release_version_guard.py`.

**Plan check:** Does every dependency and deployment in the plan come from a published release?

### XVII. Publish the gate's tool before the gate

A gate that a consumer adopts must run from a published release of its tool. The shared hooks are referenced at `main`, and a hook is removed only after its last reference is gone.

*Rationale*: A gate that needs an unpublished tool fails every consumer for a reason that is not theirs.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: gate-set, validate -->
- `gate-set`: Gate sets - run the pre-land fast or the post-land full set against a source
- `validate`: Repository validation
<!-- generated:end -->

Standards and tests:

- [Pre-commit standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/precommit-standard.md): Rules 1 and 2.
- [CI standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ci-standard.md).
- `tests/hooks/test_catalogue.py::test_every_registered_gate_is_published`.

**Plan check:** Is the tool of every gate in the plan already published, before any consumer adopts the gate?

### XVIII. Landed means reachable

A row is delivered only when a production caller reaches it. The plan names the entry point, the call path and the wiring site. An orphan module is not delivered.

A control such as an authorization, a validation or a lifecycle rule is wired at the function that every caller reaches, not at the one entry point the author was reading. A test enters through each entry point that reaches the control.

*Rationale*: Code that nothing calls proves nothing. A hot-path test proves the wiring. A control placed at one entry point leaves the other callers unprotected, and a fix there changes nothing for them.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: kiss-census, import-cycles, no-stub, spec-trailers, spec-decomposition -->
- `kiss-census`: KISS census - every tracked file plus orphan modules, enforced
- `import-cycles`: Import cycles - zero eager cycles
- `no-stub`: No production stub markers or unmarked NotImplementedError
- `spec-trailers`: Spec trailers - verified delivery or constrained evidence withdrawal
- `spec-decomposition`: Spec decomposition - requirements/tasks/test-spec/status.json IDs agree
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the wiring row and hot-path proof row rules.
- `tests/hooks/test_kiss.py`, `tests/hooks/test_spec_decomposition.py`, `tests/hooks/test_spec_trailers.py`.
- [Delivery practice](https://github.com/Knuckles-Team/pipelines/blob/main/reference/delivery-practice.md): the Verification section states the chokepoint rule.

**Plan check:** Does the plan trace the row from a production entry point to the new code, with a hot-path test, and does it place each control at the function every caller reaches?

### XIX. A tag push publishes, with no manual approval

A release is a `v*` tag pushed by a maintainer. The tag runs the publish jobs. A push to the default branch never publishes, and no workflow holds a merge or push token.

*Rationale*: One trigger makes a release reproducible and auditable. A manual approval step hides who released what.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: release-standard, project-version-sync, supply-chain -->
- `release-standard`: release standard (connector calls the shared container pipeline; npm package calls the shared npm lane; warns)
- `project-version-sync`: Project version sync - metadata, source and documentation agree with one canonical bump configuration
- `supply-chain`: Immutable workflow, container and dependency sources
<!-- generated:end -->

Standards and tests:

- [CI standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ci-standard.md): the Connector pipeline and Auto-merge and releases sections.
- [Trusted runner policy](https://github.com/Knuckles-Team/pipelines/blob/main/reference/trusted-runner-policy.yml).
- `tests/test_no_merge_workflows.py`, `tests/test_connector_release_pipeline.py`, `tests/test_trusted_runner_contract.py`.

**Plan check:** Does the release path publish only on a `v*` tag push, with no approval step and no merge token?

### XX. Secrets are never traced or logged

A credential never appears in a trace, a log, a command echo, a commit or a tracked file.

- **No credential in a served response.** A served response never carries credential material. Secret-bearing fields (tokens, secrets, passwords, keys, registration tokens, webhook secrets, connection strings that hold credentials) are removed or redacted at the connector's model layer, by default, through the shared SDK redaction capability. A connector never passes a remote response through unredacted.
- **A minted secret is returned once.** A tool that must return a newly minted secret returns it once, in a field annotated as secret-bearing (`x-secret-bearing`), and never again on a read.
- **No secret value in logs, traces, errors or evidence.** Logs, traces, error messages and evidence files carry the name of a credential, never its value. A test builds a credential-shaped value at run time; no fixture holds one.
- **Never print an environment or a secret store.** An agent or a script never prints an environment, a pod's environment, a secret manifest or a secret store. It reads the one value it needs by name and uses it without echoing it.
- **A leaked secret is rotated.** A credential that reached a response, a log, a trace, a terminal or a tracked file is rotated at its issuer and its consumers move to the new value. Deleting the copy is not a fix.

*Rationale*: A leaked credential must be rotated everywhere. Prevention is cheaper than rotation. A served response is the widest leak: every caller, trace and evidence file of the call receives it.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: secrets, security-sanitizer, secret-history, secret-fields, stdout-writes, env-sprawl -->
- `secrets`: Secrets and identity - credentials, host/identity data, commit identities
- `security-sanitizer`: Security and garbage sanitizer
- `secret-history`: Credential-shaped content in the unpublished commit range
- `secret-fields`: Secret fields - no served response, schema or recorded output carries credential material
- `stdout-writes`: Stdio JSON-RPC purity (no stdout writes in the served surface)
- `env-sprawl`: Configuration - environment read only in the declared module
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the `secrets` group members.
- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): "Secret-bearing data".
- `tests/hooks/test_security.py`, `tests/hooks/test_code.py`, `tests/hooks/test_secret_fields.py`.

**Plan check:** Does the plan keep every credential out of served responses, logs, traces, errors, evidence, commands and tracked files, return a minted secret once, and rotate any leaked one?

### XXI. Public files stay portable and neutral

A public file describes capabilities generically. It never names a host, private domain, internal network, local path, deployment topology, private repository or internal tool. It holds no personal identity or operator-specific name. Environment facts live only in private operations repositories. A commit carries an allowlisted identity.

*Rationale*: A public artifact outlives its environment. A local path or private name breaks for every other reader.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: tracked-privacy, source-path-portability, public-surface, commit-identity, commit-identity-range -->
- `tracked-privacy`: Tracked artifacts contain no host-specific data, local or model identities
- `source-path-portability`: Source path portability - tracked package paths are cross-platform legal
- `public-surface`: Public README/AGENTS surface contract
- `commit-identity`: Commit identity - the commit being made has an allowlisted author and committer
- `commit-identity-range`: Commit identity (range) - every commit in the outgoing/incoming range is allowlisted
<!-- generated:end -->

Standards and tests:

- [Tracked artifact privacy](https://github.com/Knuckles-Team/pipelines/blob/main/reference/privacy.md).
- `scripts/check_public_specs.py`, `tests/hooks/test_privacy.py`, `tests/hooks/test_source_path_portability.py`, `tests/hooks/test_identity_commit.py`.

**Plan check:** Do the new public files contain only portable, neutral text?

### XXII. Names, titles and artifact placement

File and directory names are lower-case kebab-case. A tool may require upper case for `README.md`, `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, `LICENSE` and `CHANGELOG.md`. A spec directory is the stable lower-case family ID with no numeric prefix. A requirement ID is upper case `<PREFIX>-R<n>`. A heading uses sentence case. A row title is a bold sentence that ends with a period. A plan lives only in specs/<family>/plan.md, a template only in `.specify/templates/` and the constitution only in `.specify/memory/`.

*Rationale*: One predictable place and one spelling for each artifact lets a person, a tool and a gate find it without a search. A second copy drifts.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: spec-standard, spec-templates -->
- `spec-standard`: Spec standard - names, file set, title, index
- `spec-templates`: Spec templates - .specify/templates equals the vended pipelines templates
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the Names, Files and Optional artifacts sections.
- `tests/test_spec_placement.py`, `tests/test_spec_templates.py`, `tests/test_spec_artifacts.py`.

**Plan check:** Do all new files and directories use lower-case kebab-case names and sit in the one place the constitution names for them?

### XXIII. Versioning and release

One tool, `autoversioner`, is the only way a version changes. It reads the one source of the repository and finds every place that mirrors it from project metadata, so a repository carries no bump configuration. Nobody hand-edits a version field. The `version-agreement` gate checks that every place agrees, and `bump-files-retired` refuses a bump2version file or dependency. A `v*` tag push publishes the package, the image and the pages with no manual approval. A release ships only delivered cross-repository spec bundles (the PIPE-RELEASE bundle rows), in dependency order.

A contract change ships with its consumers. A change is a contract change when it renames or removes anything that another ecosystem repository imports, calls, stores or signs. Its bundle carries the matching change to every ecosystem consumer. The producer tags only after each consumer passes its tests against the new release candidate. A consumer never adds a ceiling to escape a producer's break.

*Rationale*: One path for a version keeps every copy equal. A tag that publishes without a hand step leaves nothing to forget. A bundle ships whole, so a consumer never sees half a change. A producer that tags before its consumers pass leaves every consumer broken or pinned behind.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: version-agreement, bump-files-retired, project-version-sync, release-standard -->
- `version-agreement`: Version agreement - every place that carries the version agrees with the one source
- `bump-files-retired`: Bump files retired - no bump2version, bumpversion or bump-my-version file or dependency
- `project-version-sync`: Project version sync - metadata, source and documentation agree with one canonical bump configuration
- `release-standard`: release standard (connector calls the shared container pipeline; npm package calls the shared npm lane; warns)
<!-- generated:end -->

Standards and tests:

- [Python release readiness](https://github.com/Knuckles-Team/pipelines/blob/main/reference/python-release-readiness.md).
- `tests/hooks/test_version_agreement.py`, `tests/hooks/test_project_version_sync.py`, `tests/hooks/test_release_standard.py`, `tests/test_release_bundle.py`, `tests/test_no_merge_workflows.py`.

**Plan check:** Does the change bump versions only through `autoversioner` and land in a delivered bundle? If it renames or removes anything another ecosystem repository imports, calls, stores or signs, does the bundle migrate every consumer, and does each consumer pass against the release candidate before the tag?

### XXIV. Specifications are complete enough to implement without assumptions

Every behaviour row names the production caller chain from the entry point to the new code, the exact files to create or change, the types and fields, the refusal codes from the one refusal taxonomy, the write path, the knobs with starting values (safety and gate knobs are fixed), the `Depends:` row IDs, each cross-repository seam by ID on both sides with a contract document, a test as `path::name` at the proof level the acceptance names, and one `Shape:` sentence that names the files, the types and the existing helper to reuse. Every requirement row also states its prerequisites in a `Depends:` clause that lists prerequisite row IDs (same or other repository) or says `Depends: none`. A prerequisite that no row defines, such as a type or method nobody has specified, gets its own row first. A design question is not a dependency: it is decided from this constitution and recorded in `research.md` or `plan.md`. The `spec-standard` gate fails a `Depends:` ID that resolves to no row and any dependency cycle, and warns on a row with no `Depends:` clause until the date the spec standard names.

A spec is ready only when an implementer who reasons little could deliver every row from the text alone. It holds no open `[NEEDS CLARIFICATION]` marker, no "TBD" and no undefined term, and the Build contract of its plan lists the real gate thresholds.

*Rationale*: A row that leaves a choice open makes each implementer design a different structure. A complete row makes the result the same for everyone.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: spec-standard -->
- `spec-standard`: Spec standard - names, file set, title, index
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the Complete rows and Consistency analysis sections.
- `pipelines_hooks/specs/completeness.py`, `tests/test_spec_completeness.py`.

**Plan check:** Could an implementer with no context deliver each row from its text alone?

### XXV. Small, modular units

Each package, crate and module has one responsibility. The dependency graph between packages and crates is acyclic and layered downward. Dependencies point toward the code that changes less, so the stable core never imports a volatile edge. A caller depends on a unit's public interface and never on its internals; a reach into another unit's private module is a defect. A pull request compiles only the units it touches and their dependents. A repository constitution may set a size limit for its units.

Every unit of a multi-unit workspace also builds and tests alone, with the feature set that CI uses. A check that passes only in the unified build does not prove a unit. Test-only behavior of code that moves to another unit is kept through a named `test-support` feature, because the language's test-only flag applies only to the unit under test.

*Rationale*: A small unit builds fast and reviews fast. A cycle or a wide unit forces every change to rebuild the world. A unit that builds only beside its neighbors, or with features that its neighbors enable, breaks for its own consumers. Splitting code across units changed the behavior of its moved tests.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: kiss-staged, kiss-census -->
- `kiss-staged`: KISS - staged Python/Rust, diff-scoped
- `kiss-census`: KISS census - every tracked file plus orphan modules, enforced
<!-- generated:end -->

Standards and tests:

- [Ecosystem boundaries](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ecosystem-boundaries.md): the forbidden-import matrix.
- `tests/hooks/test_kiss.py`, `tests/hooks/test_structural_limits.py`.
- Import-direction check: the `PIPE-GATES` spec files the layer-order extension of the `coupling` gate.
- Per-unit isolation gate: the `PIPE-GATES` spec files the CI job that builds and tests each unit with `--all-features` and `-p <unit>`.

**Plan check:** Does the change keep one responsibility per unit, point every new dependency toward the more stable unit, reach no internal of another unit, add no dependency cycle, compile only the units it touches and their dependents, and build and test each touched unit alone with the CI feature set?

### XXVI. Defects are reproduced, fixed at the root and proved over the real protocol

A defect is reproduced first, over the real protocol. A fix counts only when a real client over the real transport demonstrates it. Simulated dependencies are allowed where needed. Reading code is not proof. An error carries its type and message, with secrets redacted. An error that hides its cause is a defect. A shared or platform defect is fixed in the shared SDK first, and then consumers raise their floors. Every fix ships a regression test over the real transport, bound to its spec row. Platform support requires a passing job on that real platform, such as a Windows runner. A monkeypatched platform test does not count.

*Rationale*: A fix proved only by reading code often misses the failing path. A fix in one consumer leaves every other consumer broken.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: swallowed-errors, spec-trailers, spec-bind-suggest, tests-fast -->
- `swallowed-errors`: Swallowed errors - no cause-dropping handler added
- `spec-trailers`: Spec trailers - verified delivery or constrained evidence withdrawal
- `spec-bind-suggest`: Spec bind suggest - rank existing tests that may verify a SPECIFIED or LANDED row (read-only)
- `tests-fast`: Fast tests - only the tests the pushed diff affects (120 s cap)
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): the `Spec:` trailer and bound test rules.
- [CI standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ci-standard.md): a platform claim needs a job on that platform.
- `tests/hooks/test_code.py`, `tests/hooks/test_spec_trailers.py`.

**Plan check:** Does the plan reproduce the defect over the real protocol, fix it in the shared SDK when shared, and bind a real-transport regression test to the row?

### XXVII. Dependencies track the latest release

A dependency floor follows the latest published release. When upstream publishes a release, a repository raises the floor and refreshes its lock in an ordinary change, and an upgrade is welcome in any change. A pre-release is never a floor. A ceiling or an exact pin on a dependency needs a recorded blocker that names the dependency and the reason.

*Rationale*: An old floor keeps known defects and blocks the shared platform from moving. Small steady upgrades cost less than one late migration.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: uv-lock-check, supply-chain, dependency-readiness -->
- `uv-lock-check`: uv.lock is current (uv lock --check; never mutates)
- `supply-chain`: Immutable workflow, container and dependency sources
- `dependency-readiness`: RELEASE dependency readiness (repository-manager)
<!-- generated:end -->

Standards and tests:

- [Gate standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/gate-standard.md): the Python version section records a dependency that blocks a newer runtime.
- [Python wheel release readiness](https://github.com/Knuckles-Team/pipelines/blob/main/reference/python-release-readiness.md).
- `tests/hooks/test_dependency_readiness.py`, `tests/hooks/test_supply_chain.py`.

**Plan check:** Does the change raise each dependency floor to the latest release, or record the blocker that keeps a ceiling or pin?

### XXVIII. Merges and releases are gated

A change reaches `main` only through a pull request that passed `CI required`, and a merged version reaches users only through a tag on a green `main` commit. Seven rules hold in every repository.

1. **`main` requires the single check `CI required`.** Every repository's `main` requires exactly that one check through the org ruleset "Main integrity". Each repository emits that check from a caller job that needs the shared pipelines. *Why*: a repository without the required check merges before CI runs, and a differently named check leaves the ruleset unable to block. *Gate*: the scheduled ruleset audit fails with the list of repositories that drift, and `scripts/apply_repo_ci_settings.sh` is the only tool that applies the ruleset.
2. **Auto-merge is the normal way to merge, and only where `CI required` is required.** The owner arms auto-merge on each pull request and GitHub merges when the check passes. Where `main` requires no check, auto-merge merges at once, so nobody arms it there. *Why*: auto-merge without a required check turns "after CI" into "now". *Gate*: the same ruleset audit lists every repository that allows auto-merge without the required check, and the agent rules in Development Workflow forbid arming it there.
3. **A merged commit never carries a CI-skip marker.** The subject and the body of a pull request and of its merge or squash commit never contain `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]` or `[actions skip]`. *Why*: a marker commit runs no workflow, so it deploys no Pages and a tag on it publishes nothing. *Gate*: the job `ci-skip-marker` of the shared gates workflow fails a pull request whose title or body holds a marker, and `CI required` then fails.
4. **A release is a `v*` tag on a green `main` commit, and every merged version is published.** A version on `main` that no tag released is a defect. *Why*: an unpublished version leaves users on an old release while the specs claim the new one. *Gate*: the publish jobs run only on a `v*` tag push, and the scheduled release-drift audit fails when the version on `main` is unpublished and its head commit is more than a day old.
5. **Only the owner account merges.** No workflow, bot or agent merges or tags, and the ruleset has no bypass actor. *Why*: one merging identity makes each merge and release attributable. *Gate*: `tests/test_no_merge_workflows.py` fails a workflow that merges or holds a merge token, and the ruleset script writes no bypass actor.
6. **A pair of pull requests whose order matters is held, and automation honors the hold.** Both carry the `hold` label until the owner releases them in order. Automation that arms merges skips a held pull request and disarms one that is armed. *Why*: automation that arms every green pull request merges a dependent change before its prerequisite, and either order can break the consumer. *Gate*: the `PIPE-GATES` spec files the check that a held pull request has no armed merge, and the agent rules in `reference/delivery-practice.md` forbid arming it.
7. **A merged branch is never reused.** The next change starts on a new branch from the default branch. *Why*: after a squash merge the old branch shares no history with `main`, so later commits on it conflict with their own earlier content. *Gate*: the `PIPE-GATES` spec files the check that fails a pull request whose head branch already merged.

*Rationale*: On 2026-11-01, auto-merge landed pull requests before CI in repositories whose `main` required no check, and squash subjects with a skip marker produced merged versions that never deployed or released. Each rule above closes one of those paths, and each is enforced by a job, so the policy cannot break silently again.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: release-standard, project-version-sync -->
- `release-standard`: release standard (connector calls the shared container pipeline; npm package calls the shared npm lane; warns)
- `project-version-sync`: Project version sync - metadata, source and documentation agree with one canonical bump configuration
<!-- generated:end -->

Standards and tests:

- [CI standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ci-standard.md): the Auto-merge and releases section, and the ruleset audit.
- `.github/workflows/gates_pipeline.yml` (job `ci-skip-marker`), `.github/workflows/ruleset_audit.yml`, `.github/workflows/release_drift.yml`.
- `scripts/apply_repo_ci_settings.sh`, `scripts/audit_ruleset_conformance.py`, `scripts/release_drift.py`.
- `tests/test_ci_skip_marker_gate.py`, `tests/test_ruleset_audit.py`, `tests/test_release_drift.py`, `tests/test_no_merge_workflows.py`.

**Plan check:** Does the change keep `CI required` as the one required check, arm auto-merge only where it is required, keep CI-skip markers out of titles, bodies and commits, hold an order-dependent pair, start from a new branch, and release only by a `v*` tag on a green `main` commit?

### XXIX. Checks tell the truth

A check reports what the tool found. A test or check step in a workflow exits with the tool's real status. It never masks a failure with `; true`, `|| true`, `|| exit 0` or an ignored-failure flag. A run that discovers zero test suites is a failure, not a pass. A gate states the set of files, units and cases it covers, and a test with a planted violation proves that the gate fires on that set.

*Rationale*: A masked step and an empty run both print green while they check nothing. Gates once reported success while they enforced little, because a glob missed seven of their checks and a missing tool crashed instead of failing.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: workflow-step-honesty, gate-set, tests-fast -->
- `workflow-step-honesty`: Workflow step honesty - no test or check step masks its failure
- `gate-set`: Gate sets - run the pre-land fast or the post-land full set against a source
- `tests-fast`: Fast tests - only the tests the pushed diff affects (120 s cap)
<!-- generated:end -->

Standards and tests:

- [Delivery practice](https://github.com/Knuckles-Team/pipelines/blob/main/reference/delivery-practice.md): the Verification section states step exit honesty.
- `pipelines_hooks/code/workflow_step_honesty.py`, `tests/hooks/test_workflow_step_honesty.py`.
- Zero-suite refusal and the planted-violation proof: the `PIPE-GATES` spec files the shared checks.

**Plan check:** Does every test or check step exit with the tool's real status, fail on zero suites, and have a test with a planted violation?

### XXX. Every release supports three operating systems on two architectures

Every published artifact supports Linux, macOS and Windows. On each operating system it supports the x86_64 and arm64 architectures. A wheel, binary, container image or desktop build ships for all six targets. A release that misses a target is a defect. A dependency that blocks a target needs a recorded blocker that names the dependency, the target and the reason. Support counts only when a CI job builds and tests the artifact on that target. A cross-compiled build without a test on the target does not count.

*Rationale*: Users run the ecosystem on laptops, servers and single-board hosts. A gap on one target makes users find it at install time, not in CI.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: source-path-portability -->
- `source-path-portability`: Source path portability - tracked package paths are cross-platform legal
<!-- generated:end -->

Standards and tests:

- [CI standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/ci-standard.md): a platform claim needs a job on that platform.
- `.github/workflows/maturin_pipeline.yml`, `.github/workflows/desktop_release_pipeline.yml`.
- Six-target release matrix: the `PIPE-GATES` spec files the check that each release workflow builds and tests every target.

**Plan check:** Does the change build and test on Linux, macOS and Windows, each on x86_64 and arm64, or record the blocker for a missing target?

### XXXI. Lifecycle is an explicit state machine

Every lifecycle or status behaviour is modelled as an explicit state machine. The machine declares a closed set of states and a closed set of transitions. Each transition names the event that fires it and the guard that must hold. One transition function per machine applies every change; no other code writes the state. An illegal transition is refused with a typed error that names the machine, the current state and the event. The state is persisted as one field of data. It is never inferred from scattered booleans, nullable timestamps or string flags; a timestamp records when a transition happened, never which state holds. The machine is described in the ontology: its states and transitions are classes that roll up to the core state-machine classes, so the engine and the door can reason about it. Tests cover every legal transition and the refusal of each illegal one.

*Rationale*: An implied machine has states nobody named. Two flags drift apart, a retry starts from a terminal state, and a recovery path is missing because no one listed it. A declared machine makes every state reachable on purpose and every exit tested.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: connector-ontology-map -->
- `connector-ontology-map`: Propose and apply parent classes for orphan connector ontology classes (manual)
<!-- generated:end -->

Standards and tests:

- `tests/test_constitution.py::test_the_state_machine_article_is_traced` keeps this article whole.
- State-machine shape check: the `PIPE-GATES` spec files the check that reports a status field written outside its transition function, a lifecycle inferred from booleans or nullable timestamps, and a machine without transition and refusal tests.

**Plan check:** Does each new or changed lifecycle declare its states, events, guards and one transition function, refuse illegal transitions with a typed error, persist the state as one field, describe the machine in the ontology and test every transition and refusal?

### XXXII. Written text is self-evident

Every pull request title and description, review comment, issue comment and commit message is self-evident to an outside reader or a fresh agent with no other context. It states what changed, why, the behaviour impact and how it was verified, in plain words. It never holds an internal reference: a hostname, a private domain, a local filesystem path, an internal tool or script name, a private repository name, internal workflow jargon (such as lane, ledger, feeder, train or wave) or a pointer to a private handoff document. A spec row ID always appears together with its one-line meaning. A test that fails the same way on the default branch is described as already failing before the change, and the text says what was run in plain words.

*Rationale*: Text that needs the author's private context cannot be reviewed, searched or audited by anyone else, and it leaks internal names into a public record. A reader should learn the change, the reason and the evidence from the text alone.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: pr-text -->
- `pr-text`: pr-text (commit message holds no internal reference, jargon or bare row ID; warns)
<!-- generated:end -->

Standards and tests:

- [Delivery practice](https://github.com/Knuckles-Team/pipelines/blob/main/reference/delivery-practice.md), section "Pull requests, comments and commit messages".
- The `pr-text` job of `.github/workflows/gates_pipeline.yml` lints the pull request title and body. It reports warnings until a caller sets `pr-text-strict`.
- `tests/test_constitution.py::test_the_written_text_article_requires_self_evident_text` keeps this article whole.

**Plan check:** Does every pull request, comment and commit message of the change state what changed, why, the behaviour impact and how it was verified, with no internal reference, no jargon and no bare row ID?

### XXXIII. Ontology IRIs live under one base

Every ontology IRI the ecosystem mints lives under one base: `https://knuckles-team.github.io/ontology/<module>#`. A module is named for the domain its vocabulary covers (for example `core`, `harness`, `decision`, `orchestration`, `architecture`, `safety`, `connector/<system>`), never for a product, repository or package, so a rename never changes stored data. The namespace is HTTPS and carries no version; a version appears only in `owl:versionIRI`, as `https://knuckles-team.github.io/ontology/<module>/<version>`. The base is defined once, as the core ontology constant of the engine, and packs and connectors derive their namespaces from it through the connector SDK's ontology generation; no other file types it by hand. Standard vocabularies (W3C, Dublin Core, schema.org, FIBO, OGC and similar) keep their own namespaces. A module of the same local name as a core term that means something different stays a separate module; two namespaces merge only when no local name collides.

*Rationale*: An IRI that names a product breaks the day the product is renamed, and every stored triple breaks with it. One domain-named, versionless HTTPS base makes identifiers outlive renames, resolves from one place, and lets one gate prove no stray namespace exists.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: ontology-iri -->
- `ontology-iri`: ontology-iri (custom ontology IRIs sit under the one https base, no product names, no versions)
<!-- generated:end -->

Standards and tests:

- [Spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md), section "Ontology IRIs", and [delivery practice](https://github.com/Knuckles-Team/pipelines/blob/main/reference/delivery-practice.md), section "Ontology IRIs".
- `tests/hooks/test_ontology_iri.py` plants each violation (http namespace, namespace outside the base, product-name segment, versioned namespace) and proves the gate fails it and passes the clean case.
- `tests/test_constitution.py::test_the_ontology_iri_article_is_traced` keeps this article whole.

**Plan check:** Does every ontology IRI the change adds or touches sit under the one HTTPS base in a domain-named, versionless module, with versions only in `owl:versionIRI`, and is the base derived from its single definition rather than typed again?

### XXXIV. Systems scale out and fail small

Design from numbers: a spec that adds a served path states its expected peak request rate and its latency budget, and sizes for the peak, not the average. Every server is stateless between requests: session state lives in the engine or in a signed token, and files live in object storage, never on a server's local disk, so any instance can answer and instances can be added or replaced at will. Scale up first and scale out when one instance cannot keep up or must not be the only one; then remove each single point of failure with health checks, at least two instances behind the balancer, and placement across failure domains.

Caches hold what is read often and changes rarely, never a value that must be exact now, such as a balance, a lease or a decision. The default is cache-aside. A write deletes the cached key rather than updating it. Every entry has a time to live with random jitter, a hot key refills through a single flight so one caller loads it, and every cache reports its hit rate. Every served read declares its consistency choice: a read that must be correct refuses rather than answer stale, and a read that may be stale says so. A caller always reads its own write: after a write, its reads go to the copy that holds it. Data split across machines is placed by a stated key with consistent hashing and virtual nodes, so adding a machine moves about one share of the keys, and a design avoids joins and transactions across shards.

Work that is slow goes on a queue between accepting and doing it. Delivery is at least once, so every handler is idempotent, every write request carries an idempotency key, and a message that fails a bounded number of times moves to a dead-letter queue with its last error. Every call has a timeout. A retry happens only for an error that may pass, such as a timeout or an unavailable answer, never for a refusal of the request itself, and it waits with exponential backoff and random jitter. Every door applies a rate limit per principal with a token bucket whose counters every instance shares, and an over-limit answer is the typed exhausted code with the time after which to retry. A dependency that keeps failing is cut off by a circuit breaker for a while; low-priority work is shed first, and a degraded answer, such as a stale cache entry marked stale, is served instead of none.

*Rationale*: These are the failure modes every growing system meets: the instance that cannot be replaced, the cache stampede, the replayed message, the retry storm and the one slow dependency that takes everything down. Stating the defaults once lets every spec adopt them by reference and every plan check them.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: spec-templates -->
- `spec-templates`: Spec templates - .specify/templates equals the vended pipelines templates
<!-- generated:end -->

Standards and tests:

- `tests/test_constitution.py::test_the_system_design_article_is_traced` keeps this article whole.
- The checklist template's System design items, checked by the analyze step of every spec.

**Plan check:** Does each new or changed served path state its peak rate and latency budget, keep servers stateless, declare its consistency choice and read-your-writes behaviour, give every call a timeout, retry only retryable errors with backoff and jitter, carry idempotency keys with idempotent handlers and a dead-letter path, rate-limit per principal with a retry time, and cache only with delete-on-write, jittered expiry, single-flight refill and a reported hit rate?

### XXXV. Releases are built on our own hosts and published from tested bytes

A release is built on our own build hosts. Hosted runners only build what our hosts cannot: macOS, Windows (for now) and aarch64. The candidate set carries a sha256 fingerprint and the exact platform tag of every file. A Kubernetes prerelease smoke runs on those exact bytes, then the owner signs off the evidence. The release candidate is one state machine: SIGNED_OFF, PUBLISHING, then PUBLISHED; an interrupt returns PUBLISHING to SIGNED_OFF. Publication matches fingerprints only, so a file the evidence does not list is never uploaded. PyPI publishes from a short-lived in-cluster job that reads its token from the secret store; npm publishes through trusted publishing with provenance. Packages release in the order of their declared dependencies. The [release process](https://github.com/Knuckles-Team/pipelines/blob/main/reference/release-process.md) is the one statement of this article. A repository's constitution records only what differs for it and links to this article.

*Rationale*: A release that tests one set of bytes and publishes another is untested. Fingerprints make the tested set and the published set one set, and a short-lived credential leaves nothing to leak from a developer host.

**Enforced by:**

Gates:

<!-- generated:begin constitution hooks: release-standard -->
- `release-standard`: release standard (connector calls the shared container pipeline; npm package calls the shared npm lane; warns)
<!-- generated:end -->

Standards and tests:

- [Release process](https://github.com/Knuckles-Team/pipelines/blob/main/reference/release-process.md).
- The release-candidate rows of the ordered-digest-release spec (`specs/ordered-digest-release/requirements.md`).

**Plan check:** Does the release build on our own hosts, seal fingerprints, smoke the exact bytes, take the owner's sign-off, and publish only the files the evidence lists?

## Additional Constraints

The limits below are rendered from the gate configuration by `scripts/constitution.py`. A change to a limit changes the configuration, and the table follows. `python scripts/constitution.py --check` fails when the table is out of date.

<!-- generated:begin constitution thresholds -->
| Limit | Value | Source |
|---|---|---|
| Blocking checks per repository | 8 | `pipelines_hooks/gate_sets.toml` |
| Pre-land fast set | `format`, `hygiene`, `secrets`, `types`, `tests-fast` | `pipelines_hooks/gate_sets.toml` |
| Post-land full set | `spec`, `tests`, `supply-chain` | `pipelines_hooks/gate_sets.toml` |
| Affected-tests cap at push | 120 s | `pipelines_hooks/ci_replica/fast_tests.py` |
| Repository validation budget | 20 s | `.config/validation.toml` |
| Pull request gate job | 10 min | `.github/workflows/connector_pr_pipeline.yml` |
| Required-check aggregate job | 5 min | `templates/workflows/ci.yml` |
| Python requirement | `>=3.12` | `pyproject.toml` |
| Python environment | `3.14` | `.python-version` |
| Cyclomatic complexity per function | 10 | `pipelines_hooks/complexity/__init__.py` |
| Cognitive complexity per function | 15 | `pipelines_hooks/complexity/__init__.py` |
| Words per sentence | 20 | `pipelines_hooks/ste/scan.py` |
| Clone similarity (dupehound, blocking) | 0.85 | `pipelines_hooks/clones/contract.py` |
| Clone similarity (dupehound, diagnostic) | 0.8 | `pipelines_hooks/clones/contract.py` |
| Clone minimum size (dupehound) | 40 tokens | `pipelines_hooks/clones/contract.py` |
| Clone minimum size (jscpd) | 50 tokens, 5 lines | `pipelines_hooks/clones/contract.py` |
| Clone similarity (KISS) | 0.9 | `.config/kiss.toml` |
| Statements per function | 35 | `.config/kiss.toml` |
| Local variables per function | 15 | `.config/kiss.toml` |
| Calls per function | 20 | `.config/kiss.toml` |
| Positional arguments | 3 | `.config/kiss.toml` |
| Indentation depth | 4 | `.config/kiss.toml` |
| Nested function depth | 2 | `.config/kiss.toml` |
| Returns per function | 5 | `.config/kiss.toml` |
| Boolean parameters | 1 | `.config/kiss.toml` |
| Statements per try block | 3 | `.config/kiss.toml` |
| Methods per class | 10 | `.config/kiss.toml` |
| Imported names per file | 30 | `.config/kiss.toml` |
| Statements per file | 200 | `.config/kiss.toml` |
| Lines per file | 300 | `.config/kiss.toml` |
| Functions per file | 10 | `.config/kiss.toml` |
| Interface types per file | 1 | `.config/kiss.toml` |
<!-- generated:end -->

A repository may set stricter limits in its own constitution. It must not set looser limits without an amendment to this constitution.

## Development Workflow

A change follows one path from requirement to release.

1. **Spec.** Search for the owner, then extend the `requirements.md` of that spec. Each row states one outcome and names the test that proves it.
2. **Plan.** `plan.md` traces the row to the live call path and answers the Plan check of every article. It adds `contracts/`, `data-model.md`, `quickstart.md` and `research.md` only where they carry content (see the spec standard).
3. **Tasks.** `tasks.md` lists numbered task lines, each naming a row ID.
4. **Implement.** Work in the owning repository only. A row is delivered when its behaviour is fully implemented, wired to its production entry point, passing every test level its test-spec names, bound to the row, and verified by the gates. How rows are grouped and ordered is a recommendation (see the [bulk delivery recommendations](https://github.com/Knuckles-Team/pipelines/blob/main/reference/bulk-delivery.md)), never a rule.
5. **Gates.** The pre-commit and pre-push hooks run the fast set. Pull request CI runs the same pre-commit file and the affected tests.
6. **Landing.** The commit carries a `Spec: <ID>` trailer. The pull request enables auto-merge, only where `main` requires `CI required`, and merges once that check passes. No title, body or commit holds a CI-skip marker.
7. **Release bundle.** A maintainer pushes a `v*` tag. The tag publishes the package, the image and the Pages site from the published release.

Agents and lanes also follow [Delivery practice](https://github.com/Knuckles-Team/pipelines/blob/main/reference/delivery-practice.md): block while work is pending, push after every green step, never reuse a merged branch, hold an order-dependent pair, verify the merged tree, and report only what ran.

Every contributor and agent works in isolation:

- One new branch and one linked worktree per change, created from `main` with the worktree operations of the repository-manager connector or with plain `git worktree add`.
- Never stash, never prune worktrees and never force-push in a shared checkout.
- Stage explicit paths only. Never stage a whole tree.
- Hooks always run. Never bypass them.
- Remove every worktree and temporary checkout when the pull request or spec delivery completes. A leftover worktree is a defect.
- One pull request per change, with auto-merge armed only where `main` requires `CI required`. Where it does not, wait for green and report the repository as drift.

## Governance

- **Authority.** This constitution outranks any repository practice that conflicts with it. A repository constitution inherits it and adds only repository-specific articles and stricter limits.
- **Amendment.** Amend by a pull request to `pipelines` that edits this file. The pull request states the impact on each article and on each repository constitution.
- **Versioning.** The constitution uses semantic versioning. A major version removes or redefines an article. A minor version adds an article or a constraint. A patch version clarifies wording.
- **Dates.** *Ratified* is the date of version 1.0.0. *Last amended* is the date of the latest merged amendment.
- **Inheritance.** Each repository keeps `.specify/memory/constitution.md`, which states the organization version it inherits and links this file.
- **Compliance.** A plan that cannot answer yes to a Plan check records the deviation. It records it in the section "Risks, alternatives, and decisions" with an owner.

**Version**: 1.16.0 | **Ratified**: 2026-10-31 | **Last amended**: 2026-12-22
