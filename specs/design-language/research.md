# PIPE-DESIGN — Research

## Grounding

- Ownership routing: `reference/spec-standard.md:27-28` (the ownership table row "Is it a gate, a page, or a release rule for every repository? -> pipelines"); rows `PIPE-DESIGN-R001`.
- Absorbed site rows: `specs/ecosystem-pages-parity/requirements.md:336` (`PIPE-PAGES-R049`), `:337` (`PIPE-PAGES-R050`), `:347` (`PIPE-PAGES-R051.9`); row IDs `PIPE-PAGES-R049`, `PIPE-PAGES-R050`.
- Web seed: `overstory/specs/browser-design-system/requirements.md` (41 rows; token row `OVERSTORY-DESIGN-R002`, brand row `OVERSTORY-DESIGN-R013`, material row `OVERSTORY-DESIGN-R002.1.1`, motion row `OVERSTORY-DESIGN-R005.2`); `overstory/src/index.css`; `overstory/src/__tests__/design-tokens.test.ts`.
- Terminal surface: `tuig/native/tuig/src/presentation.rs:6` (`THEMES`), `:72` (canopy palette `#f1f5eb`/`#121c17`), `:210` (contrast test); row `TUIG-RUNTIME-R008`.
- Desktop surface: `axil/specs/desktop-client/requirements.md:37` (row `AXIL-CLIENT-R013`); `axil/design-system/tokens.json`; `axil/design-system/gen_qss.py`; `axil/qt/colors.py`.
- City surface: `arbora-city/src/css/engine.css` (`.city-engine` tokens); `arbora-city/kit/style/style.json`; row `CITY-ACCESS-R001`.
- Theme vending: `templates/mkdocs-theme/`; `scripts/sync_mkdocs_theme.py`; `tests/test_sync_mkdocs_theme.py:23`.
- Explorer model: `scripts/architecture_explorer/model.json` (`pipe.pages` node); `scripts/architecture_explorer/spec_families.py:29`; `pipelines_hooks/specs/family_scope.py:32`; rows `PIPE-GATES-R061`, `PIPE-GATES-R061.1`.
- Gate wiring: `pipelines_hooks/cli.py:14` (`GATES`), `pipelines_hooks/cli.py:102` (`run_gate` exit mapping); `specs/ecosystem-pages-parity/contracts/coverage-admission.md` (the fetch-and-compare precedent).
- Own-words rule: `pipelines_hooks/specs/third_party_names.toml` (no design-product term is listed; the rule is enforced by the spec-standard third-party check).
- Readiness timing: `specs/spec-readiness/requirements.md` (rows `PIPE-READINESS-R001` to `PIPE-READINESS-R003`; advisory until 2026-12-15, then blocking for touched directories).

## Assumptions

- A-1: The canonical home of a six-surface language is pipelines. Status: decided D-1. Decision: pipelines owns the language rule; each surface owns its rendering. The alternatives are rejected in `## Alternatives`.
- A-2: "Canopy" names the architecture website among the four existing meanings. Status: decided D-2. Decision: the surface map in spec.md pins the meaning; requirement rows never use the word for another meaning.
- A-3: The fleet accent anchor is the brand green with its paired dark foreground. Status: decided D-3. Decision: the anchor elevates the overstory brand row to a fleet rule; the axil default accent re-anchors through its generator; user palette selections keep their derived foregrounds.
- A-4: The token home is one tracked file with per-surface native artifacts. Status: decided D-4. Decision: `templates/design-language/tokens.json` plus `scripts/sync_design_tokens.py` plus the `design-tokens` gate.
- A-5: The arbora-city implementation is deferred. Status: decided D-5. Decision: owner directive; the row states the DOM scope; the plan sequences it last; no engine change is scheduled.
- A-6: Absorption is cross-reference, not row move. Status: decided D-6. Decision: absorbed rows keep IDs, families, bound tests and committed trailers; consumer `Depends:` amendments follow the ordering constraint.
- A-7: Cross-repo row IDs stay out of requirement rows. Status: decided D-7. Decision: rows cite test paths and same-repo rows; the plan and the contracts name the consumer rows.
- A-8: The language is named "glass theme" generically in spec text. Status: decided D-8. Decision: no external design-product name appears; the pending grandfather ruling on pre-existing overstory row text is an owner decision tracked outside this family.

## Gap sweep

- crud: n/a: the family adds no store; the token source is a tracked file owned by `PIPE-DESIGN-R001`.
- consumers: `PIPE-DESIGN-R009`, `PIPE-DESIGN-R010`, `PIPE-DESIGN-R011`, `PIPE-DESIGN-R012`, `PIPE-DESIGN-R013`, `PIPE-DESIGN-R014`.
- config: `PIPE-DESIGN-R001` (the token source is the fleet design configuration); `PIPE-DESIGN-R016` (the gate set wiring).
- docs: `PIPE-DESIGN-R013` (the shared theme documents the tiers for consumer sites); the surface docs stay in their repositories.
- observability: n/a: the family ships no trace events or metrics; the gate verdict is its output.
- security-privacy: n/a: no credential material crosses a seam; fetched artifacts are public repositories; `PIPE-DESIGN-R016` keeps the fetch read-only.
- performance: `PIPE-DESIGN-R004` (motion budgets); surface performance budgets stay in their owning rows.
- deploy: n/a: pipelines is a git-referenced tool repository; a merge to `main` is the delivery (`PIPE-DESIGN-R016` ships in the same repository).
- non-goals: n/a: the 3D scene language, resize-continuity rows, AI-presentation rows and ergonomics rows beyond the floors are excluded here; they stay in their owning families or land in a later wave (spec.md "Scope and interfaces").

## Contradictions

- C-1 same-repo: `PIPE-PAGES-R049` already owns a frosted-glass material with three levels; a second material vocabulary in this family would duplicate it. Resolution: decided D-6 — cross-reference; this family generalizes, the site row stays the bound instance.
- C-2 cross-repo-index: consumer rows `TUIG-RUNTIME-R008`, `AXIL-CLIENT-R013`, `OVERSTORY-DESIGN-R002` exist in their repositories today (verified at the grounding cites above); no row here redefines them. Resolution: resolved — verified at grounding; amendments are consumer-side and ordering-constrained.
- C-3 constitution: Article IV (neutral requirements) versus the pre-existing external design-product names in overstory row titles. Resolution: decided D-8 — this family uses the generic name and never propagates the phrase; the grandfather ruling stays with the owner and outside this family; overstory specs are not touched here.
- C-4 ecosystem-boundaries: "Is it something a person sees or does?" routes views to surface repositories, but the six-surface language is a rule for every repository. Resolution: resolved — `reference/spec-standard.md:28` routes gates, pages and release rules to pipelines; per-surface rendering stays with the surface owners.

## Alternatives

- Canonical home in overstory: Rejected: its plan states "Cross-repo seams: None" and its contract owns the browser surface only; making it cross-surface contradicts its own boundary and drags a web vocabulary into terminal, desktop and game specs.
- One shared runtime token package consumed by all surfaces: Rejected: five media cannot share one package (CSS custom properties, Rust constants, QSS tiers, template CSS); the sync/check pattern already vends assets and stays file-based.
- Move `PIPE-PAGES-R049/R050` into this family: Rejected: the standard keeps a delivered row's ID because tests and commit trailers bind to it; a move would orphan committed bindings and rewrite history the pages already cite.
- Per-surface token files with no canonical source: Rejected: drift with no gate is the observed failure (the desktop default accent is off-anchor today); the drift gate is the point of the family.
- Literal glass on every medium including the terminal: Rejected: a terminal renderer has no blur or compositing; an unfalsifiable row on one surface fails the Complete-rows rule; palette levels and border treatment are the declared translation.

## Review

Author: design-language spec lane (authoring session).
Reviewer: adversarial re-read of the authored family (spec-red-team pass, run after authoring, before landing).

- R-1: The first row drafts cited consumer row IDs inside requirement cells, which would force a contract per cited pair. Closed by: decided D-7; rows cite test paths and same-repo rows only; the plan and contracts name the consumer rows.
- R-2: The material row as first drafted assumed blur on every medium and was unfalsifiable on the terminal. Closed by: `PIPE-DESIGN-R003` per-medium translations and `PIPE-DESIGN-R005` fallbacks.
- R-3: The family risked propagating the external design-product phrase through the absorbed overstory material row. Closed by: decided D-8; the family uses "glass theme"; the absorbed rows are cited by ID, never quoted.
- R-4: The conformance gate risked passing when a surface artifact was absent. Closed by: `PIPE-DESIGN-R016` fails closed; the empty-surface case is a failure, proved by T-016.
