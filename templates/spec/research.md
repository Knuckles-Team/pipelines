# [ID] — Research

Fill every section before the spec is READY. A section holds at least one real line; a bracketed placeholder or TBD counts as empty. `pipelines-hook spec-standard` checks the structure (PIPE-READINESS).

## Grounding

Every caller, entry point, data store, contract, existing row and cross-repo row the change touches, each with a `file:line` or a row ID.

- Caller: `path/to/file.py:123` calls the code this change edits.
- Entry point: `path/to/entry.py:45`.
- Data store: `path/to/store.py:12`.
- Contract: `contracts/seam.md:1`.
- Existing row: `[ID]-R001`.
- Cross-repo row: `OTHER-R002` (found with `pipelines-hook spec-id-index`).

## Assumptions

One entry per assumption: `A-n`, the statement, `Status:` and `Decision:`. Status is `open`, `resolved-by-fact <citation>` or `decided D-n`. A spec is not READY with any `open` entry.

- A-1: The store accepts the key. Status: resolved-by-fact `path/to/store.py:12`. Decision: use the key as is.
- A-2: Callers retry. Status: decided D-1. Decision: the operation is idempotent by request ID.

## Gap sweep

Answer each item with a row ID or `n/a: <reason>`.

- crud: [ID]-R001
- consumers: [ID]-R002
- config: n/a: the change adds no knob
- docs: [ID]-R003
- observability: [ID]-R004
- security-privacy: [ID]-R005
- performance: n/a: no hot path is touched
- deploy: n/a: library only
- non-goals: [ID]-R006

## Contradictions

Check each scope. A finding is `C-n` with `Resolution: resolved <row or citation>` or `Resolution: decided D-n`.

- same-repo: none found against the rows of this repository
- cross-repo-index: none found with `pipelines-hook spec-id-index`
- constitution: none found
- ecosystem-boundaries: none found
- C-1: Row A says X and row B says not X. Resolution: decided D-3.

## Alternatives

- Alternative one. Rejected: the reason, in this platform's terms.

## Review

An independent reviewer, not the author, runs `spec-red-team`. Each finding is `R-n` and is closed by a row or a decision.

- Author: the authoring agent
- Reviewer: a different agent
- R-1: finding text. Closed by: [ID]-R001
