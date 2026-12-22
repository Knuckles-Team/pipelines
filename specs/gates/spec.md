# PIPE-GATES — Gate landing policy

Owner: pipelines. Cross-repo IDs: `MEDULLA-SCM-R008`, `MEDULLA-SDLC-R005.7`, `MEDULLA-SDLC-R014.4`, `ARBORA-OPS-R853`.
Public provenance: the [spec standard](../../reference/spec-standard.md), the [gate standard](../../reference/gate-standard.md) and the [crypto-agility standard](../../reference/crypto-agility.md).

## Delivery mapping

Component: Gates
Part: pipelines.gates — Gate landing policy

Depends-on: MEDULLA-SCM-R008

## User Scenarios & Testing

### User Story 1 - Land in seconds (Priority: P1)

An agent submits a changeset. The server runs the fast gates against the changeset tree, lands on a pass, and runs the full set afterwards. A failed post-land gate triggers a recorded decision. No step needs a local checkout.

**Acceptance Scenarios**:

1. **Given** a changeset that passes the fast set, **When** it is submitted, **Then** it lands and the full set runs afterwards.
2. **Given** a failed post-land gate, **When** no fix-forward task opens within 300 s, **Then** the changeset reverts with a recorded decision.

### User Story 2 - The graph and the page agree (Priority: P2)

A maintainer reads requirement and task states in the engine graph and on the spec-delivery page. Both must show the same states, because the gates publish the computed states with the verdicts.

**Acceptance Scenarios**:

1. **Given** a fixture repository, **When** the `spec` hook runs, **Then** the engine holds a verdict record and a state record for each row and task.
2. **Given** a state that differs between graph and page, **When** `states-agree` runs, **Then** it fails and names the row and each side.

### User Story 3 - Cross-repository citations have a contract (Priority: P3)

A spec author cites a row of another repository. A hand-written contract must name the provider row and the consumer row. It must also hold the wire shape, the refusal codes, the authoritative types and the test vectors.

**Acceptance Scenarios**:

1. **Given** a touched spec that cites another repository's row, **When** no contract covers the pair, **Then** the gate fails with a finding.
2. **Given** a covering contract, **When** the gate runs again, **Then** it passes.

### User Story 4 - A connector accounts for its whole surface (Priority: P1)

The platform builds agents, plans and routes from each connector's MCP surface. A fix lane needs the exact missing items of each connector. The gate checks the connector surface standard from the package and prints one checklist per connector.

**Acceptance Scenarios**:

1. **Given** a connector with typed tools, a data resource, agent prompts, skills and a core-rolled ontology with contracts, links and locations, **When** the gate runs, **Then** it reports no gap.
2. **Given** a connector with an action-routed tool, an unlinked prompt or a tool no contract calls, **When** the gate runs in strict mode, **Then** it exits 1 and names each item.
3. **Given** a fleet directory, **When** the census runs, **Then** each repository is read at the ref and no worktree changes.
4. **Given** a connector that serves a tool no agent lists, **When** the gate runs, **Then** it exits 1 and names the tool and the command that repairs it.

### Edge Cases

- A publish failure must not change a gate verdict.
- A platform-opened pull request gets no skip, no bypass and no merge by the platform principal.
- An unreachable engine yields an advisory finding for the state and contract checks.
- A task opened exactly at the 300 s window edge does not open the window.
- A connector that names a tool the static read cannot derive is checked live by the SDK self-check.
- A spawn built from a value the text scan cannot read is not a finding; the boundary is enforced where the spawn is visible as text.

## Requirements

- **FR-001**: The eight blocking gates partition into a pre-land fast set and a post-land full set. Rows: `PIPE-GATES-R001`.
- **FR-002**: A failed post-land gate triggers a recorded auto-revert or fix-forward decision. Rows: `PIPE-GATES-R002`.
- **FR-003**: Every blocking gate runs against the engine tree without a local checkout. Rows: `PIPE-GATES-R003`.
- **FR-004**: Gates publish verdicts and computed states to the engine. Rows: `PIPE-GATES-R004`, `PIPE-GATES-R004.3`, `PIPE-GATES-R004.5`.
- **FR-005**: A row that cites another repository's row is covered by a contract. Rows: `PIPE-GATES-R034`, `PIPE-GATES-R034.2`.
- **FR-006**: Platform-delivered pull requests keep owner-only merge and pass every gate unchanged. Rows: `PIPE-GATES-R016.116.1`, `PIPE-GATES-R016.116.2`.
- **FR-007**: Heavy Rust CI and agent build lanes run on warm build slots that deploy from one configuration on Kubernetes, Docker Compose, Podman and SSH hosts. Rows: `PIPE-GATES-R070`, `PIPE-GATES-R071`, `PIPE-GATES-R072`, `PIPE-GATES-R073`, `PIPE-GATES-R074`, `PIPE-GATES-R075`.
- **FR-008**: The shared gates hold the local-gate behaviors that repository-manager does not run itself: hook root resolution in a linked worktree, exhaustive-dispatch complexity scoring, clone gating against the merge base with fail-closed evaluation, the distinct-pair register, test module resolution in the KISS hook, digest-pinned secret-history exceptions and digest verification of a tree without a working copy. Rows: `PIPE-GATES-R076`, `PIPE-GATES-R077`, `PIPE-GATES-R078`, `PIPE-GATES-R079`, `PIPE-GATES-R080`, `PIPE-GATES-R081`, `PIPE-GATES-R082`, `PIPE-GATES-R083`, `PIPE-GATES-R084`.

- **FR-009**: Every connector accounts for its tools, resources, prompts, skills and ontology parts, and every connector repository runs the check. Rows: `PIPE-GATES-R014`, `PIPE-GATES-R014.8`, `PIPE-GATES-R106`.
- **FR-010**: Advisory security scans report on every pull request and never block: a code-scanning analysis and a dependency review run outside the gate sets and every release lane. Rows: `PIPE-GATES-R111`, `PIPE-GATES-R111.1`, `PIPE-GATES-R111.2`, `PIPE-GATES-R111.3`.
- **FR-011**: The cryptographic posture is one approved standard: TLS 1.3 preferred, hybrid key exchange where peers support it, migration to ML-KEM, ML-DSA and SLH-DSA per FIPS 203, FIPS 204 and FIPS 205, a crypto inventory per component, quarterly re-inventory, advisory only. Rows: `PIPE-GATES-R112`, `PIPE-GATES-R112.1`, `PIPE-GATES-R112.2`, `PIPE-GATES-R112.3`.
- **FR-012**: The Lean toolchain is spawned only inside a connector repository: the published `lean-boundary` gate refuses a `lean` or `lake` process spawn in the tracked sources of any other repository with a located finding, and a repository that declares the connector entry point is exempt. Rows: `PIPE-GATES-R113`.
- **FR-013**: SQL statement text is never built by interpolation: the published `sql-interpolation` gate refuses f-string, percent-format, concatenation and `format`-call construction of SQL-shaped text, a value slot is always a finding and an identifier slot passes only through a recognized validation guard. Rows: `PIPE-GATES-R114`, `PIPE-GATES-R114.1`, `PIPE-GATES-R114.3`.
- **FR-014**: Production queries never select every column with a star: the published `select-star` gate refuses a `SELECT` projecting a bare or table-qualified `*` in tracked SQL, Python and TypeScript/JavaScript sources; comments, `COUNT(*)` and test paths are never findings. Rows: `PIPE-GATES-R114`, `PIPE-GATES-R114.2`, `PIPE-GATES-R114.3`.
- **FR-015**: The weekly advisory workflow reports the query-security gates by default: the advisory default gates input names both ids and the gate standard lists them. Rows: `PIPE-GATES-R115`.
- **FR-016**: Every served tool of every connector belongs to one of its agents, and each wheel packs prompts, a table and drafts that match the served surface. Rows: `PIPE-GATES-R134`, `PIPE-GATES-R134.1`, `PIPE-GATES-R134.2`, `PIPE-GATES-R134.3`, `PIPE-GATES-R134.4`, `PIPE-GATES-R134.5`, `PIPE-GATES-R134.6`, `PIPE-GATES-R134.7`.
- **FR-017**: The effects gate and the SDK give one effect for one operation. Rows: `PIPE-GATES-R135`.

## Success Criteria

- **SC-001**: A landing decision completes in seconds from the changeset tree. Rows: `PIPE-GATES-R001`.
- **SC-002**: Engine states equal the generator states for every row and task of a revision. Rows: `PIPE-GATES-R004.6`.
- **SC-003**: An uncovered cross-repository citation in a touched spec never lands. Rows: `PIPE-GATES-R034.5`.
- **SC-004**: A warm one-file-change check takes under 60 seconds and a cold prime under 15 minutes on an 8-job slot. Rows: `PIPE-GATES-R075`.

- **SC-005**: The fleet census lists every missing item of every connector and changes no checkout. Rows: `PIPE-GATES-R014.9`.
- **SC-006**: A contract test proves both security workflows pinned, least-privilege and unreferenced by any release lane or gate set. Rows: `PIPE-GATES-R111.3`.
- **SC-007**: A contract test proves the standard document carries the mandated posture, inventory and cadence, and that the README links it. Rows: `PIPE-GATES-R112.3`.
- **SC-008**: A repository that spawns the Lean toolchain outside its connector entry point fails the pre-push hook with one located finding per spawn site. Rows: `PIPE-GATES-R113`.
- **SC-009**: An interpolated SQL statement fails the hook with one located finding per construction site, and a guarded identifier slot passes. Rows: `PIPE-GATES-R114.1`.
- **SC-010**: A production `select *` fails the hook with one located finding per query, and comments and test paths never fire. Rows: `PIPE-GATES-R114.2`.
- **SC-011**: The advisory default gates name both query-security ids, a known-bad planted query is reported by each gate, and a clean query is not. Rows: `PIPE-GATES-R115`.
- **SC-012**: A connector whose written prompt hides one tool fails its push, and listing the tool makes it pass. Rows: `PIPE-GATES-R134.6`.

## Assumptions

- The arbora `source.*` operations accept the verdict and state records.
- No merge queue exists by design.

## Why a new spec

Search: `git grep -n "gate\|landing\|revert" -- specs` on pipelines main. The families PIPE-PAGES, PIPE-RELEASE, PIPE-IDENTITY, PIPE-CONNSPEC and PIPE-VALIDATION own no landing policy, gate partition or post-land failure handling. This spec owns them.

## Scope and interfaces

Pipelines owns the gate-set policy and the published gate behavior. The changeset store, tree reads and decision records live in Medulla. The served landing operations live in arbora. This spec builds no engine storage and no client transport. Advisory checks enter neither set.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `PIPE-GATES-R001` | [Gate partition](plan.md#gate-partition) | T-001 | |
| FR-002 | `PIPE-GATES-R002` | [Failure policy](plan.md#failure-policy) | T-002, T-003 | |
| FR-003 | `PIPE-GATES-R003` | [Tree-based execution](plan.md#tree-based-execution) | T-004 | |
| FR-004 | `PIPE-GATES-R004.3` | [Engine records](plan.md#engine-records-pipe-gates-r004-pipe-connspec-r009-pipe-release-r009) | T-034 | |
| FR-005 | `PIPE-GATES-R034.2` | [Existing wiring and graph automation](plan.md#existing-wiring-and-graph-automation) | T-039 | |
| FR-006 | `PIPE-GATES-R016.116.1` | [Quality and release gates](plan.md#quality-and-release-gates) | T-055, T-056 | |
| FR-007 | `PIPE-GATES-R070` | [Warm build slots](plan.md#warm-build-slots-pipe-gates-r070-to-r075) | T-079, T-080, T-081, T-082, T-083, T-084 | |
| FR-010 | `PIPE-GATES-R111.1` | [Advisory security scans](plan.md#advisory-security-scans-pipe-gates-r111) | T-316, T-317, T-318, T-319 | |
| FR-011 | `PIPE-GATES-R112.1` | [Crypto agility](plan.md#crypto-agility-pipe-gates-r112) | T-320, T-321, T-322 | |
| FR-012 | `PIPE-GATES-R113` | [Lean toolchain boundary](plan.md#lean-toolchain-boundary-pipe-gates-r113) | T-323 | |
| FR-013 | `PIPE-GATES-R114.1`, `PIPE-GATES-R114.3` | [Query-security gates](plan.md#query-security-gates-pipe-gates-r114) | T-324, T-325, T-326, T-327, T-328, T-329, T-330, T-331, T-339, T-340 | |
| FR-014 | `PIPE-GATES-R114.2`, `PIPE-GATES-R114.3` | [Query-security gates](plan.md#query-security-gates-pipe-gates-r114) | T-332, T-333, T-334, T-335, T-336, T-337, T-338, T-339, T-340 | |
| FR-015 | `PIPE-GATES-R115` | [Query-security gates](plan.md#query-security-gates-pipe-gates-r114) | T-341, T-342 | |
| FR-016 | `PIPE-GATES-R134` | [Agent coverage](plan.md#agent-coverage-of-served-tools-pipe-gates-r134) | the `PIPE-GATES-R134` entries of test-spec.md | |
| FR-017 | `PIPE-GATES-R135` | [Agent coverage](plan.md#agent-coverage-of-served-tools-pipe-gates-r134) | the `PIPE-GATES-R135` entry of test-spec.md | |
