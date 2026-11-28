# PIPE-READINESS — Research

## Grounding

- Caller: `.pre-commit-hooks.yaml:526` runs `pipelines-hook spec-standard`, which reaches `pipelines_hooks/specs/standard.py:258` (`main`).
- Entry point: `pipelines_hooks/specs/standard.py:205` (`check_spec`) is where each spec directory is checked.
- Touched scope: `pipelines_hooks/specs/narrative.py:146` (`is_touched`) decides blocking against advisory.
- Row source: `pipelines_hooks/specs/analysis_rows.py:10` (`leaf_row_texts`) lists the active non-rollup rows.
- Existing row check: `pipelines_hooks/specs/completeness.py:26` (`check_complete_rows`), owned by `PIPE-GATES-R045`.
- Dependency check: `pipelines_hooks/specs/dependencies.py:62` (`check_dependencies`) resolves `Depends:` IDs and the cross-repository index.
- Research artifact rule: `pipelines_hooks/specs/artifacts.py:151` (`check_research`) required `research.md` to be absent when there were no unknowns.
- Existing rows: `PIPE-GATES-R044` (optional artifacts), `PIPE-GATES-R045` (complete rows), `PIPE-GATES-R005` (third-party names).
- Cross-repo rows: `US-SPECREADY-R001` in universal-skills owns the authoring and review skills; this spec needs none of its rows.
- Store: none; `pipelines_hooks/specs/readiness.py:1` reads files and writes nothing.

## Assumptions

- A-1: Every repository runs `spec-standard` from pipelines. Status: resolved-by-fact `.pre-commit-hooks.yaml:526`. Decision: the gate is a member of `spec-standard`, not a new hook.
- A-2: A new spec may not have a `research.md` today. Status: decided D-1. Decision: readiness requires it for every spec, so `check_research` no longer fails an existing one.
- A-3: Existing specs do not carry the new row clauses. Status: decided D-2. Decision: rollout is staged to 2026-12-15 and then blocks a touched directory; the count of the rest prints on every run.
- A-4: The matrix lives in one place. Status: decided D-3. Decision: `test-spec.md` under `## Failure modes`, never a per-spec `failure-modes.md`, because `test-spec.md` is already required and the matrix proves rows.
- A-5: The lifecycle table lives in `data-model.md`. Status: decided D-4. Decision: `## State machine: <name>`, since `data-model.md` already holds types.

## Gap sweep

- crud: PIPE-READINESS-R001.1
- consumers: PIPE-READINESS-R002
- config: PIPE-READINESS-R002
- docs: PIPE-READINESS-R003
- observability: n/a: the gate prints findings and a count; it adds no trace event or metric
- security-privacy: n/a: it reads checked-out text and sends nothing
- performance: n/a: text reads only, bounded by file size
- deploy: n/a: the hook ships in the existing pipelines package
- non-goals: n/a: this spec does not judge whether a row is true, only that its elements exist

## Contradictions

- same-repo: C-1
- cross-repo-index: none found; `PIPE-READINESS-` is a new prefix and no row of another repository uses it
- constitution: none found against the gate articles
- ecosystem-boundaries: none found; pipelines owns the spec standard and its gates
- C-1: `check_research` failed a `research.md` with no unknowns, which readiness now requires. Resolution: decided D-1.

## Alternatives

- A per-spec `failure-modes.md`. Rejected: a fifth required file, and the matrix proves rows, which `test-spec.md` already does.
- A new hook `spec-readiness`. Rejected: every repository would have to register it; a member of `spec-standard` reaches all of them with no consumer change.
- A baseline of non-conforming specs. Rejected: the owner rule is no ratchets; the count prints instead.
- Judging row quality with a model. Rejected: the gate must be deterministic; judgement is the reviewer's step.

## Review

- Author: the authoring agent
- Reviewer: pending
