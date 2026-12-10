# PIPE-READINESS — Research

## Grounding

- Caller: `.pre-commit-hooks.yaml:555` runs `pipelines-hook spec-standard`, which reaches `pipelines_hooks/specs/standard.py:378` (`main`).
- Entry point: `pipelines_hooks/specs/standard.py:287` (`check_spec`) is where each spec directory is checked.
- Touched scope: `pipelines_hooks/specs/narrative.py:146` (`is_touched`) decides blocking for the other spec checks.
- Edited rows and items: `pipelines_hooks/specs/narrative.py:212` (`edited_readiness`) reads the diff against the base; `pipelines_hooks/specs/narrative.py:203` (`_moved_lines_dropped`) drops a line the base holds word for word.
- Reach: `pipelines_hooks/specs/standard.py:207` (`readiness_scope`) and `pipelines_hooks/specs/readiness.py:319` (`subject`) decide which findings a change reaches.
- Debt: `pipelines_hooks/specs/standard.py:239` (`readiness_summary`) prints the debt, and `pipelines_hooks/specs/standard.py:268` (`readiness_debt`) writes it for the dashboard.
- Dashboard: `.github/workflows/pages_pipeline.yml:289` computes the debt file, and `scripts/spec_dashboard_render.py:34` (`readiness_debt_text`) renders it.
- Row source: `pipelines_hooks/specs/analysis_rows.py:10` (`leaf_row_texts`) lists the active non-rollup rows.
- Existing row check: `pipelines_hooks/specs/completeness.py:26` (`check_complete_rows`), owned by `PIPE-GATES-R045`.
- Dependency check: `pipelines_hooks/specs/dependencies.py:62` (`check_dependencies`) resolves `Depends:` IDs and the cross-repository index.
- Research artifact rule: `pipelines_hooks/specs/artifacts.py:151` (`check_research`) required `research.md` to be absent when there were no unknowns.
- Existing rows: `PIPE-GATES-R044` (optional artifacts), `PIPE-GATES-R045` (complete rows), `PIPE-GATES-R005` (third-party names).
- Cross-repo rows: `US-SPECREADY-R001` in universal-skills owns the authoring and review skills; this spec needs none of its rows.
- Store: none; `pipelines_hooks/specs/readiness.py:1` reads files and writes nothing.
- Generator entry: `pipelines_hooks/cli.py:253` dispatches `pipelines-hook spec new`, `spec add-row` and `spec parts` to `pipelines_hooks/specs/scaffold.py`.
- New family: `pipelines_hooks/specs/scaffold.py:521` (`main_new`), `pipelines_hooks/specs/scaffold.py:318` (`choose_part`) and `pipelines_hooks/specs/scaffold.py:288` (`new_family`).
- New row: `pipelines_hooks/specs/scaffold.py:410` (`add_row`) numbers the child and rewrites the parent's `Depends:` clause.
- Part rule: `pipelines_hooks/specs/part_line.py:89` reports `PART_MISSING`; the generator writes the line that rule reads.
- Fix text: `pipelines_hooks/specs/standard.py:431` prints each failing finding through `pipelines_hooks/specs/howto.py:36` (`with_fix`).
- Standard section: `reference/spec-standard.md:92` ("How to add a requirement") holds the skeleton blocks the test compares.

## Assumptions

- A-1: Every repository runs `spec-standard` from pipelines. Status: resolved-by-fact `.pre-commit-hooks.yaml:555`. Decision: the gate is a member of `spec-standard`, not a new hook.
- A-2: A new spec may not have a `research.md` today. Status: decided D-1. Decision: readiness requires it for every spec, so `check_research` no longer fails an existing one.
- A-3: Existing specs do not carry the new row clauses. Status: decided D-7. Decision: from 2026-12-15 the rows and research items a change reaches block; every other finding prints as debt on every run and on the dashboard.
- A-4: The matrix lives in one place. Status: decided D-3. Decision: `test-spec.md` under `## Failure modes`, never a per-spec `failure-modes.md`, because `test-spec.md` is already required and the matrix proves rows.
- A-5: The lifecycle table lives in `data-model.md`. Status: decided D-4. Decision: `## State machine: <name>`, since `data-model.md` already holds types.

## Gap sweep

- crud: PIPE-READINESS-R001.1
- consumers: PIPE-READINESS-R002
- config: PIPE-READINESS-R002
- docs: PIPE-READINESS-R005
- observability: PIPE-READINESS-R004
- security-privacy: n/a: it reads checked-out text and sends nothing
- performance: n/a: text reads only, bounded by file size
- deploy: n/a: the hook ships in the existing pipelines package
- non-goals: n/a: this spec does not judge whether a row is true, only that its elements exist

## Contradictions

- same-repo: C-1, C-2
- cross-repo-index: none found; `PIPE-READINESS-` is a new prefix and no row of another repository uses it
- constitution: none found against the gate articles
- ecosystem-boundaries: none found; pipelines owns the spec standard and its gates
- C-1: `PIPE-GATES-R044` said `research.md` exists exactly when Phase 0 lists unknowns, which readiness contradicts. Resolution: decided D-1; the R044 row text and its bound test name now say `research.md` is required with unknowns and allowed without.

- C-2: `PIPE-READINESS-R002` blocked a whole touched directory, which owner decision D23 replaces with row-level reach; the standard text said the same. Resolution: decided D-7; `PIPE-READINESS-R002` and the standard's Rollout paragraph now state row-level reach.

## Alternatives

- A per-spec `failure-modes.md`. Rejected: a fifth required file, and the matrix proves rows, which `test-spec.md` already does.
- A new hook `spec-readiness`. Rejected: every repository would have to register it; a member of `spec-standard` reaches all of them with no consumer change.
- A baseline of non-conforming specs. Rejected: the owner rule is no ratchets; the count prints instead.
- Blocking a whole touched directory. Rejected: a one-row edit in a large spec would have to make hundreds of unrelated rows ready, which stalls every repository; owner decision D23 chose row-level reach.
- Judging row quality with a model. Rejected: the gate must be deterministic; judgement is the reviewer's step.

## Decisions

- D-1: `research.md` is required for every spec; `PIPE-GATES-R044` is reworded to match.
- D-2: Rollout is staged to 2026-12-15, then the reach of D-7 blocks. This is a dated grace period, not a baseline: nothing is listed or suppressed, debt keeps counting, and `PIPELINES_READINESS_BLOCKING=1` enforces earlier. The date is a code constant, so moving it is a reviewed change. The rollback is a change of that constant; no per-run switch relaxes the gate.
- D-3: The matrix lives in `test-spec.md`.
- D-4: The lifecycle table lives in `data-model.md`.
- D-5: The gate fails open when git cannot name the touched paths (an untouched directory is advisory); this is the existing behaviour of every touched-scope gate and the full CI run on the default branch is the backstop. Not changed here.
- D-7: Owner decision D23 (2026-12-10) sets the blocking scope at row level. A change must make ready every row it adds or edits, every research item those rows cite and every research item it edits. A new `requirements.md` makes its whole directory ready. Every other finding is debt: it prints with `ADV`, is counted on every run and is shown on the delivery dashboard. There is no baseline file. D23 names no exemption, so an edit to a row's `Depends:` clause reaches the row like any other edit (R-9); only a line that moved unchanged does not.
- D-8: Reach is what D23 names and nothing wider or narrower. A change that edits only `test-spec.md` (a matrix or test entry), deletes a research item, or edits a `research.md` line that is no `A-n`/`C-n`/`D-n`/`R-n` item reaches no row: the row is neither added nor edited, so its findings stay debt, and a regression shows as a higher debt count. A `requirements.md` the base does not hold at that path is new and reaches its whole directory: that covers a renamed spec directory (no move detection, as for `added_row_ids`) and a run with no base, where `upstream_base` returns `None` and the whole history is unpublished. A first `research.md` makes every item in it edited. Each of these blocks more, never less.
- D-9: The generator writes a `[NEEDS CLARIFICATION: ...]` marker wherever only the author can write. The clarification check fails until each marker is replaced, so a generated family can never land unwritten. The skeletons in the standard are the generator's output for one example, and `PIPE-READINESS-R006.4` keeps them equal.
- D-10: The retired `SPEC_FAMILY_UNMAPPED` refusal has no successor code. `PART_MISSING` covers a family with no place, and its fix names `pipelines-hook spec parts`.
- D-11: Only failing findings carry the fix text. Advisory debt lines stay unchanged, so the printed debt keeps its size.
- D-12: A rollup that says `Depends: none` and holds children keeps `none`; `spec add-row` extends only a clause that already lists children. The standard allows `none`, and rewriting an author's choice would hide the edit.
- D-6: Independence of the reviewer is attested by the `Reviewer:` line, not proven; the gate checks it is present, not `pending` and different from the author, and judgement stays with the reviewer. A `D-n` named in a closure is not looked up; a follow-up row to verify it would need a decisions section format shared with every spec, so it is not added here.

## Review

- Author: the authoring agent
- Reviewer: independent agent (spec-red-team, step-9 adversarial reviewer)
- R-1: contradiction with `PIPE-GATES-R044` ("exists exactly when Phase 0 lists unknowns") and its row cited a test name that no longer exists, and C-1 named only the code. Closed by: decided D-1
- R-2: rows cited the hook at `.pre-commit-hooks.yaml:519` while Grounding cites `:526`, the real line. Closed by: PIPE-READINESS-R001.1
- R-3: date-staged rollout versus no ratchets and the other scoped gates, which block a touched file at once. Closed by: decided D-2
- R-4: `PIPE-READINESS-R001.7` did not cover a `pending` reviewer, which the code reports as `READY-REVIEW-REVIEWER`. Closed by: PIPE-READINESS-R001.7
- R-5: `PIPE-READINESS-R002` did not name the date constant or the environment switch, and the refusal codes (`READY_X_Y`) differ from the printed IDs (`READY-X-Y`) with no stated mapping. Closed by: PIPE-READINESS-R002
- R-6: fail-open when git cannot list touched paths, and the unchecked `D-n` and attested reviewer. Closed by: decided D-5
- R-7: reviewer independence and `D-n` existence are not machine-checked. Closed by: decided D-6
- R-8: do `READY-*` messages always name spec, row or section, and file? Checked: the spec comes from the `spec-standard: specs/<dir>:` prefix, the file is always present, and the subject is a row ID, an `A-n`/`C-n`/`R-n`, or a named section. `READY-SECTION`, `READY-FM-MISSING` (no table) and `READY-REVIEW-REVIEWER` name a section rather than a row, which is correct. No gap. Closed by: PIPE-READINESS-R001.1
- R-9: the `Depends:`-only exemption narrowed binding owner decision D23 ("rows a change adds or edits") and D-7 attributed it to D23. `edited_readiness` now counts a `Depends:` edit and drops only a line that moved unchanged; D-7, the row, the standard and the test say so. Closed by: PIPE-READINESS-R002
- R-10: `ITEM_RE` false positives. Of 8,071 row lines in the medulla and arbora specs, 3 hold an item token: 2 are the order ID `A-1001` inside code spans (false), 1 is `A-3` pointing at an assumption in `spec.md` (a real citation `READY-RESEARCH-REF` rightly reports when that row is edited). `cited_items` now ignores code spans. Closed by: PIPE-READINESS-R001.13
- R-11: a matrix-only or test-spec-only edit, a deleted research item and an edited non-item `research.md` line reach no row, so a change can lower readiness of an untouched row without blocking. Closed by: decided D-8
- R-12: a renamed spec directory, a run with no base and a first `research.md` were checked for escapes: each reaches more, not less (the whole directory or every item). Closed by: decided D-8
- R-13: the summary and dashboard called research-item findings "spec-level" without saying so. Closed by: PIPE-READINESS-R004
- R-14: the workflow step was checked: the same step already imports `pipelines_hooks`, `python -c '...' --readiness-debt F` hands `--readiness-debt F` to `sys.argv[1:]`, and `--root` defaults to the checkout. `create_snapshot` reading the file had no test; one is added, and no test mutates the process environment. Closed by: PIPE-READINESS-R005
- R-15: Grounding cited `narrative.py:203` for `edited_readiness` and `readiness.py:317` for `subject`, which had drifted. Closed by: PIPE-READINESS-R002
- R-16: (reviewer: adversarial reviewer for the how-to change) `add_row` skipped the `Depends:` update for a rollup that lists children in relative form (`.1`), and placed the child by list order, not file position. Closed by: PIPE-READINESS-R006.2
- R-17: a rollup that says `Depends: none` with children keeps `none`, which the standard allows ("lists its children or `none`"). Closed by: decided D-12
- R-18: `PIPE-READINESS-R006.4` claimed the gates pass for the filled example, but its test only compares blocks, and the comparison accepted a shortened line. The outcome now names line equality and the test compares whole lines. Closed by: PIPE-READINESS-R006.4
- R-19: the `PIPE-READINESS-R006.1` Partial failure reason cited the exists check, which does not cover a write error midway. Closed by: PIPE-READINESS-R006.1
- R-20: the standard did not say that a written leaf parent keeps its test, matrix and task lines, or that `spec new` without `--part` exits 2. Closed by: PIPE-READINESS-R006.4
- R-21: fix texts checked against the real findings (`PART_*`, `has no bound test`, `lacks a test as path::name`, `READY-TEST-ENTRY`, `READY-FM-MISSING`, `has no task line`, marker, unchecked item). Each phrase matches and each fix is correct. Closed by: PIPE-READINESS-R006.3
