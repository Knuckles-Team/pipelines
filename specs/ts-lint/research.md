# PIPE-TS-LINT — Research

Fill every section before the spec is READY. A section holds at least one real line; a bracketed placeholder or TBD counts as empty. `pipelines-hook spec-standard` checks the structure (PIPE-READINESS).

## Grounding

Every caller, entry point, data store, contract, existing row and cross-repo row the change touches, each with a `file:line` or a row ID.

- Caller: the consumer lint command loads the consumer flat config; the first consumer's config is `eslint.config.ts` in the overstory repository (`eslint.config.ts:10` of that repository).
- Entry point: the blocking-check budget that bounds any new hook id is `reference/gate-standard.md:8`.
- Existing row: the gate-set machinery rows of `PIPE-GATES` (`specs/gates/requirements.md:1`) own the pre-land/post-land split; this spec adds no hook id.
- Existing standard: the truthfulness article is `.specify/memory/constitution.md:714` (Article XXIX); the proof rules section encodes it for lint clauses.
- Consumer evidence: the first consumer already runs a strict type-checked baseline (`eslint.config.ts:12` of that repository) and an accessibility set downgraded to warn with a measured count (`eslint.config.ts:30` of that repository).
- Boundary pattern evidence: the city frontend declares its boundary blocks with group-plus-message patterns (`eslint.config.ts:95` of that repository); the contract generalizes that shape without naming a row of that repository.

## Assumptions

One entry per assumption: `A-n`, the statement, `Status:` and `Decision:`. Status is `open`, `resolved-by-fact <citation>` or `decided D-n`. A spec is not READY with any `open` entry.

- A-1: Consumers keep their own ESLint flat configs and compose the contract there. Status: resolved-by-fact `eslint.config.ts:10` of the first consumer repository. Decision: publish the contract as a reference document, not a package.
- A-2: This change adds no published hook id. Status: decided D-1. Decision: the blocking-check budget of `reference/gate-standard.md:8` stays eight; lint enforcement runs inside each consumer's toolchain; a conformance hook is a future candidate row.
- A-3: Design-token enforcement and the accessibility warn-to-error flip are out of scope. Status: decided D-2. Decision: each is a follow-up lane; the contract reserves the clauses and the ledger shape for them.

## Gap sweep

Answer each item with a row ID or `n/a: <reason>`.

- crud: n/a: the contract adds no store and no data lifecycle
- consumers: `PIPE-TS-LINT-R007`
- config: n/a: the contract adds no knob; a consumer composes clauses in its own config
- docs: `PIPE-TS-LINT-R001`, `PIPE-TS-LINT-R002`, `PIPE-TS-LINT-R003`, `PIPE-TS-LINT-R004`, `PIPE-TS-LINT-R005`, `PIPE-TS-LINT-R006`, `PIPE-TS-LINT-R007`
- observability: n/a: the consumer lint run is the observation; the contract adds no telemetry
- security-privacy: `PIPE-TS-LINT-R004`
- performance: n/a: no hot path is touched
- deploy: n/a: reference document only
- non-goals: n/a: the non-goal list is prose in `spec.md` "Scope and interfaces"; no row binds it

## Contradictions

Check each scope. A finding is `C-n` with `Resolution: resolved <row or citation>` or `Resolution: decided D-n`.

- same-repo: none found against the rows of this repository
- cross-repo-index: none found; no row of this repository names a row ID of another repository
- constitution: none found; the proof rules section encodes Article XXIX and the ledger shape obeys Article XII (no ratchets, no suppressions)
- ecosystem-boundaries: none found; pipelines owns the gate, page and release-rule surface, and a shared lint contract is gate reference material

## Alternatives

- A published preset package that consumers install. Rejected: this repository is not released and owns no package lane; a package is a later change for a lane that owns publication (Constitution XI: an abstraction needs two call sites, and the second consumer is not wired yet).
- A new published hook id that checks a consumer's config against the contract. Rejected: the blocking-check budget is eight (`reference/gate-standard.md:8`); lint runs in the consumer's own toolchain; a conformance hook is a future candidate.
- Per-repository ad-hoc rules with no contract. Rejected: that is the fragmentation this contract ends; two frontend repositories already made opposite posture decisions on the same rule families.

## Review

An independent reviewer, not the author, runs `spec-red-team`. Each finding is `R-n` and is closed by a row or a decision.

- Author: the authoring agent (lint-wave1-ts-foundation lane)
- Reviewer: an independent red-team pass over the drafted contract (second pass after the first draft)
- R-1: the first draft named the rule families by a private comparison matrix's rule numbers, which would tie the public contract to its provenance. Closed by: decided D-3. Decision: every clause is named by capability and by the enforcement rule itself, never by a list number.
- R-2: the first draft left the debt transition of the named-exports clause open between warn and error, which would let each consumer choose silently. Closed by: `PIPE-TS-LINT-R006` — the transitional severity must carry a measured count and a burn-down lane.
- R-3: the proof rules were implicit ("prove your gate") without the empty-universe failure and the universe statement. Closed by: `PIPE-TS-LINT-R007` — both requirements are now clause text, and the reference test proves the checker fires on a truncated contract.
