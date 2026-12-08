# PIPE-TS-LINT — Shared TypeScript lint preset contract

Owner: pipelines. Cross-repo IDs: none.
Public provenance: none. The contract is specified and owned by this repository.

## Delivery mapping

Component: shared-lint-contract
Part: pipelines.tslint — Shared TypeScript lint preset contract

Code: reference/ts-lint-preset.md tests/test_ts_lint_preset_reference.py
References: [first consumer lint config](https://github.com/Knuckles-Team/overstory/blob/main/eslint.config.ts)

## User Scenarios & Testing

### User Story 1 - A frontend maintainer lints with one shared baseline (Priority: P1)

A maintainer of a frontend repository runs the repository lint command and gets one
fleet-agreed TypeScript quality baseline, so a defect class is caught the same way in
every frontend repository.

**Acceptance Scenarios**:

1. **Given** a frontend repository that consumes the contract, **When** its lint command runs, **Then** the strict type-checked baseline, the accessibility severity policy, the boundary import pattern and the three rule families report at the severities the contract names.
2. **Given** a file that violates a contract clause, **When** the lint runs on that known-bad file, **Then** the run reports the violation with the clause's message.

### User Story 2 - A reviewer trusts a green lint run (Priority: P2)

A reviewer of a frontend change trusts a green lint run only because the run states the
files it scanned and every clause is proved to fail on a known-bad input, so a gate that
looks green while enforcing nothing cannot pass.

**Acceptance Scenarios**:

1. **Given** a clause wired by a consumer, **When** the consumer proves it against a known-bad fixture, **Then** the fixture fails and the clean fixture passes.
2. **Given** a lint run over zero files, **When** the run completes, **Then** the run fails instead of passing.

### Edge Cases

- A consumer with existing debt for a clause starts the clause at the agreed transitional severity with a measured finding count and a reviewed ledger. It never starts with a suppression list or a self-updating baseline.
- A rule that cannot see through a re-export, a custom hook or a type-level indirection: the clause names the limitation and requires the runtime companion test for that gap.
- A second frontend repository adopting the contract composes the same clauses in its own flat config. The contract adds no shared runtime package of its own.

## Requirements

- **FR-001**: Production TypeScript lints at the strict type-checked baseline; test-file relaxations are declared with a reason. Rows: `PIPE-TS-LINT-R001`.
- **FR-002**: Accessibility rules stay enabled; new code holds at error and existing debt moves through a reviewed ledger. Rows: `PIPE-TS-LINT-R002`.
- **FR-003**: Forbidden import, global and syntax classes are declared per repository and each refusal message names the owning layer. Rows: `PIPE-TS-LINT-R003`.
- **FR-004**: Raw HTML injection is refused at error and rendered markup passes an approved sanitizer. Rows: `PIPE-TS-LINT-R004`.
- **FR-005**: Effects that register listeners, subscriptions or timers return a cleanup, with a runtime leak test as companion. Rows: `PIPE-TS-LINT-R005`.
- **FR-006**: Modules export named symbols; default exports are refused. Rows: `PIPE-TS-LINT-R006`.
- **FR-007**: Every clause is proved to fail on a known-bad input and every run states its universe. Rows: `PIPE-TS-LINT-R007`.

## Success Criteria

- **SC-001**: The published contract names every clause with its enforcement mechanism, severity and proof requirement, and a reader can compose it without asking a question. Rows: `PIPE-TS-LINT-R001`, `PIPE-TS-LINT-R002`, `PIPE-TS-LINT-R003`, `PIPE-TS-LINT-R004`, `PIPE-TS-LINT-R005`, `PIPE-TS-LINT-R006`, `PIPE-TS-LINT-R007`.
- **SC-002**: The first consumer enforces every clause, proves each clause on a known-bad input, and states the files its run scanned. Rows: `PIPE-TS-LINT-R007`.

## Assumptions

- Frontend repositories keep their own ESLint flat configs; the contract is composed there, not imported as a package.
- A shared preset package is a later change for a lane that owns package publication; the contract document is the vehicle now.

## Why a new spec

Search 2026-12-08: `git grep -n "eslint\|lint\|preset" -- specs` in this repository. The
`gates` spec owns the pre-land versus post-land split and gate runs; `shared-validation`
owns bounded offline repository validation; no spec row owns a frontend lint baseline. The
`reference/` tree owns the gate, pre-commit, spec and CI standards; none covers TypeScript
lint. This spec creates the one missing contract.

## Scope and interfaces

Owned behavior: the published contract `reference/ts-lint-preset.md` and its reference test.
The contract is a standard, not a published hook id: the blocking-check budget of the gate
standard stays eight, and lint enforcement runs inside each consumer's own toolchain.
Explicit non-goals: design-token enforcement, the accessibility warn-to-error flip, wiring a
second consumer, and a conformance hook. Each is a follow-up row in its owning repository.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `PIPE-TS-LINT-R001` | Baseline | T-001 | |
| FR-002 | `PIPE-TS-LINT-R002` | Accessibility | T-002 | |
| FR-003 | `PIPE-TS-LINT-R003` | Boundaries | T-003 | |
| FR-004 | `PIPE-TS-LINT-R004` | HTML rendering safety | T-004 | |
| FR-005 | `PIPE-TS-LINT-R005` | Effect cleanup | T-005 | |
| FR-006 | `PIPE-TS-LINT-R006` | Named exports | T-006 | |
| FR-007 | `PIPE-TS-LINT-R007` | Proof rules | T-007 | |
