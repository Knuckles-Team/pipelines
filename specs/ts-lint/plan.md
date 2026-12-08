# PIPE-TS-LINT — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

The frontend repositories lint with per-repository ESLint flat configs and no shared
contract, so the same defect classes are enforced differently or not at all across frontends.
This change publishes one contract document, `reference/ts-lint-preset.md`, that names every
clause (strict type-checked baseline, accessibility severity policy, boundary import pattern,
HTML rendering safety, effect cleanup, named exports), the proof rules each consumer owes, and
the ledger shape for existing debt. A reference test in this repository guards the contract
text. Consumers compose the clauses in their own configs; this change wires no consumer and
adds no hook id.

## Technical Context

- **Language/Version**: Markdown contract; Python 3.14 reference test.
- **Primary Dependencies**: none added; the contract names consumer-side tooling (`eslint`, `typescript-eslint`, `eslint-plugin-react`, `eslint-plugin-jsx-a11y`) as declared dependencies of the consumers.
- **Storage**: N/A.
- **Testing**: pytest contract test; proof level is contract (the test reads the tracked document).
- **Target Platform**: GitHub repositories; consumer lint runs on Node 22 and newer.
- **Project Type**: standard and reference document with a guard test.
- **Performance Goals**: N/A.
- **Constraints**: the blocking-check budget stays eight (`reference/gate-standard.md`); no new published hook id; no package publication lane in this repository.
- **Scale/Scope**: two frontend repositories today; the contract text scales to any number of consumers.

## Constitution Check

- Article I (one owner per concept): pass — pipelines owns the shared contract; each consumer owns its own enforcement wiring.
- Article II (extend before create): pass — the search is recorded in `spec.md` "Why a new spec"; no existing row owns a lint baseline.
- Article IV (requirements neutral): pass — no third-party product name beyond declared dependencies and open tooling; no comparison framing.
- Article XI (small units): pass — one document and one guard test; no shared package is created for one consumer.
- Article XII (no ratchets, no suppressions): pass — the contract bans self-updating baselines and requires a reviewed ledger with owner and review date.
- Article XVII (publish the tool before the gate): pass — no new gate tool; consumers' existing tooling enforces the clauses.
- Article XXIX (checks tell the truth): pass — the proof-rules clause requires known-bad proof, a universe statement and empty-universe failure.

## Project Structure

```text
reference/ts-lint-preset.md          (new) the published contract
tests/test_ts_lint_preset_reference.py (new) the guard test
specs/ts-lint/spec.md                (new)
specs/ts-lint/plan.md                 (new) this file
specs/ts-lint/requirements.md          (new)
specs/ts-lint/tasks.md                 (new)
specs/ts-lint/test-spec.md             (new)
specs/ts-lint/research.md              (new)
specs/ts-lint/checklists/requirements.md (new)
specs/README.md                       (existing; index line added)
```

## Phase 0: Research

No unknowns. The grounding citations live in `research.md` "Grounding"; every assumption is
closed there (no `open` entry).

## Phase 1: Design

- **Owner.** pipelines owns the contract text and its guard test. Each consumer owns its
  enforcement wiring in its own repository; no consumer row is delivered here.
- **Cohesion.** The clause set and the proof rules change together and live in one document.
  Consumer configs change for their own reasons and stay in their own repositories.
- **Dependency direction.** Consumers reference the contract by URL; the contract imports
  nothing. The guard test depends only on the tracked document.
- **Interface depth.** The contract's public surface is its section set; the guard test names
  each section, so a rename or removal fails the test instead of drifting.
- **Special cases.** Debt transitions are treated uniformly: one reviewed-ledger shape for
  every clause, never a per-clause suppression list.
- **State.** No lifecycle. The row states of the spec standard are the only states.
- **Environment.** Nothing a deployment varies; the contract is version-controlled text.

## Phase 2: Task approach

Tasks run producer first: the contract sections (T001–T007) land before the guard test (T008),
which reads them. T009 verifies. The seven section tasks may run in parallel; the test and the
verification do not.

## Complexity Tracking

None. The change adds one document and one test; no constitution violation is carried.

## Build contract

- `uv run --frozen python -m pytest tests/test_ts_lint_preset_reference.py -q` exits 0.
- `uv run --frozen pipelines-hook spec-standard` exits 0 for this repository.
- `uvx pre-commit run --config .config/pre-commit.yaml` passes for the changed files.
- Code shape: the guard test parses the contract by section heading; each clause section holds
  at least one non-empty line; the truncated-contract case proves the checker fails on a
  missing section (positive and adversarial case for the one invariant).

## Production caller chain

Entry point: a consumer repository's lint command (for example the `lint` script and the
pre-commit `eslint-staged` hook of the first consumer) loads the consumer `eslint.config.ts`.
That config applies the contract clauses; the contract text itself is reached by a reader or
an adopter through the published reference. In this repository the caller chain is:
`tests/test_ts_lint_preset_reference.py::check_contract` reads
`reference/ts-lint-preset.md`; no obsolete path is deleted.

## Cross-repo seams

None owned by a row of this repository. No row of this repository names a row ID of another
repository, so no contract file is required here. A consumer that depends on these rows owns
its side of the seam in its own `specs/` tree and cites these rows by ID.
