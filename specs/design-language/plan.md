# PIPE-DESIGN — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

One owner-directed workstream gives the fleet a single UI design language, the glass theme, across six surfaces. This plan adds the owning spec family, one canonical token source in `templates/design-language/tokens.json`, a sync/check script on the existing theme-sync pattern, and one shared conformance gate. Reuse candidates found by searching first: `scripts/sync_mkdocs_theme.py` (byte-identical sync/check), `scripts/architecture_explorer/template.html` (the reference material implementation), the Pages parity checker (fetched-public-source comparison), the axil generator `design-system/gen_qss.py` (the cheapest convergence seam), and the overstory token audit (the drift-proof pattern). The arbora-city implementation is deferred by owner directive; its row states the DOM scope only.

## Technical Context

- **Language/Version**: Python 3.14 for the gate and scripts (3.12 floor); JSON for the token source; consumer artifacts stay in each surface's language (CSS, Rust, QSS, template HTML).
- **Primary Dependencies**: none added. The gate reuses `pipelines_hooks` machinery; scripts reuse the standard library only.
- **Storage**: none. The token source is a tracked file; no store, no mirror, no sync job beyond the sync script's materialization.
- **Testing**: pytest for the source tests, the absorption test and the hook contract test; consumer bound tests stay in each surface (vitest, Playwright, Rust `#[test]`, axil pytest).
- **Target Platform**: Linux and macOS developer hosts plus GitHub CI; consumer proofs run on their own platforms.
- **Project Type**: spec family plus shared gate plus vended template asset.
- **Performance Goals**: N/A for this family; surface performance budgets stay in their owning rows.
- **Constraints**: ordinary gates never touch the network at local run time; theme assets stay byte-identical through the sync check; spec text names no third-party product; the readiness gate becomes blocking for touched directories on 2026-12-15; consumer `Depends:` amendments land only after these rows are active on the default branch.
- **Scale/Scope**: six surfaces, one token source, one gate, one sync script.

## Constitution Check

- I. One owner per concept: pass. pipelines owns the language rule; each surface owns its rendering and its proofs.
- II. Extend before you create: pass. The search is recorded in spec.md "Why a new spec"; the absorbed rows are cross-referenced, never duplicated (PIPE-DESIGN-R015).
- III. Specs describe the current state only: pass. Rows state the end state; no status text; `status.json` stays computed.
- IV. Requirements are neutral and controlled: pass. The language is named "glass theme" generically; no external design-product name appears; sentences stay short.
- V. Hard cutover, no legacy path: pass. No old path exists to cut; absorbed rows stay in place without a duplicate in this family.
- VI. Names carry no version suffix: pass. `design-language`, `tokens.json`, `sync_design_tokens.py`, `design-tokens` carry no version marker.
- VII. One engine, no second database, no sync: pass. The token source is a tracked file, not a store; the sync script materializes artifacts, it holds no state.
- VIII. Ask the graph, not a bespoke operation: pass. No new read operation; the gate reads files.
- IX. Connectors depend on the SDK: pass. The family adds no connector.
- X. Every ontology class rolls up to the core: pass. No ontology class is added.
- XI. Code stays small, simple and unduplicated: pass. One script, one gate module, one template asset; the sync pattern is reused, not cloned; the gate names tokens, not component files.
- XII. No ratchets and no suppressions: pass. No baseline entry; the drift check fails closed.
- XIII. Zero flakes: pass. Checks are deterministic file comparisons; consumer proofs keep their own zero-flake rules.
- XIV. Compile first, then review: pass. Build contract names the fast-set commands.
- XV. Python 3.14 standard, 3.12 floor: pass. The script and module use no syntax newer than 3.12.
- XVI. Install and deploy only from published releases: pass. pipelines ships as a git-referenced tool repository; consumers reference the hooks at `main`.
- XVII. Publish the gate's tool before the gate: pass. The `design-tokens` check ships inside pipelines itself; consumers adopt it through the shared gate set, never before it exists.
- XVIII. Landed means reachable: pass. The gate is wired at the `GATES` chokepoint every hook call reaches; each conformance row traces to a rendered surface artifact.
- XIX. A tag push publishes: pass. No tag, no publish path is added.
- XX. Secrets are never traced or logged: pass. The token source and the gate carry no credential material; fetched artifacts are public.
- XXI. Public files stay portable and neutral: pass. No host, private domain or local path; examples stay synthetic.
- XXII. Names, titles and artifact placement: pass. Lower-case kebab-case directory; row-ID form `PIPE-DESIGN-R<nnn>`; plan lives only here.
- XXIII. Versioning and release: pass. No version bump; pipelines is not released.
- XXIV. Specifications are complete enough to implement without assumptions: pass. Every row names files, caller chain, shape, depends and a bound or planned test; open decisions are recorded as decided assumptions.
- XXV. Small, modular units: pass. One responsibility per unit; dependencies point from surface artifacts toward the stable token source.
- XXVI. Defects are reproduced over the real protocol: pass. The drift check's planted-violation test proves the gate over the real source and a real artifact copy.
- XXVII. Dependencies track the latest release: pass. No new dependency is added.
- XXVIII. Merges and releases are gated: pass. The family lands through the normal pull-request path.
- XXIX. Checks tell the truth: pass. The gate exits with its real status; a planted violation proves it fires; an empty surface set fails.
- XXX. Every release supports three operating systems: pass. The code is pure Python plus JSON; consumer proofs run per surface platform.
- XXXI. Lifecycle is an explicit state machine: pass. No runtime lifecycle is added; the token source is a file with no states.
- XXXII. Written text is self-evident: pass. Row titles and section text carry no implied history.
- XXXIII. Ontology IRIs live under one base: pass. No namespace is minted.
- XXXIV. Systems scale out and fail small: pass. No served path is added; a gate failure blocks only the touched change.

## Project Structure

```text
specs/design-language/                  (new)
  spec.md                               (new)
  requirements.md                       (new)
  plan.md                                (new, this file)
  tasks.md                               (new)
  test-spec.md                          (new)
  data-model.md                         (new)
  research.md                            (new)
  checklists/requirements.md            (new)
  contracts/
    canonical-tokens-overstory.md       (new)
    canonical-tokens-tuig.md            (new)
    canonical-tokens-axil.md             (new)
specs/README.md                          (existing, edited: index row + bullet)
scripts/architecture_explorer/model.json (existing, edited: pipe.design node with fam design-language)
templates/design-language/tokens.json    (planned)
scripts/sync_design_tokens.py            (planned)
pipelines_hooks/design/tokens.py         (planned)
pipelines_hooks/design/__init__.py       (planned)
tests/test_design_tokens.py              (planned)
tests/test_design_language_absorption.py (planned)
tests/hooks/test_design_tokens.py        (planned)
```

## Phase 0: Research

Unknowns recorded at authoring time and their resolutions; each decision is logged in [research.md](research.md):

- **Canonical home.** Which repository owns a six-surface language? Resolved: pipelines (ownership table row "a gate, a page, or a release rule for every repository"); decided D-1.
- **"Canopy" surface.** Four meanings exist (skill, website, tuig palette, overstory material). Resolved: the surface is the Canopy architecture website; decided D-2.
- **Brand anchor.** The overstory green and the axil purple conflict. Resolved: the green is the fleet anchor; the axil default re-anchors through its generator; decided D-3.
- **Token home.** Shared package versus per-surface files versus one tracked source. Resolved: one tracked source with per-surface native artifacts and a drift gate; decided D-4.
- **arbora-city scope.** A literal fleet skin on the game engine would fight its render budgets and art direction. Resolved: DOM operator surfaces only; implementation deferred; decided D-5.
- **Absorption form.** Cross-reference versus row move. Resolved: cross-reference; rows keep IDs, families, trailers and bound tests; decided D-6.
- **Citation discipline.** Cross-repo row IDs inside rows would force a contract per pair. Resolved: rows cite test paths and same-repo rows; plan and contracts name consumer rows; decided D-7.
- **Language naming.** Resolved: "glass theme" generically; no external design-product name in spec text; the pending grandfather ruling on pre-existing overstory row text stays with the owner; decided D-8.

No unknown remains open for any row.

## Phase 1: Design

### Pre-untangled design

1. **Owner.** pipelines owns the language: the token source, the sync script, the conformance gate and the absorption mapping. Each surface repository owns its artifact and its rendered proof. The split is one row per owner; no row is split across owners.
2. **Cohesion.** Everything that changes when the language changes lives beside the token source: the token groups, the sync script's value comparison, the gate's drift check. Surface component files change for surface reasons and stay in their repositories; the family never names them in a `Shape:` sentence beyond the artifact path.
3. **Dependency direction.** Surface artifacts depend on the token source; the token source depends on nothing. The gate reads both. No import points upward; the consumer `Depends:` amendments point consumer rows toward these rows, never the reverse.
4. **Interface depth.** The public surface is one file (`templates/design-language/tokens.json`) plus one command (`pipelines-hook design-tokens`). Two call sites exist today by design: the sync script and the gate module; the module is not extracted earlier. Internals no caller reaches: none.
5. **Special cases.** The design treats every medium uniformly through the three material levels and the fallback group; the terminal and desktop "special cases" are declared translations inside the token source, not branches in code. No symptom patching: a medium that cannot blur declares palette or tonal levels, and one rule covers all.
6. **State.** No runtime state machine. The token source is a file; its states are file states (present, parsable, group-complete). Row states are the computed spec states.
7. **Environment.** Deployment varies nothing: the source ships with the repository, and consumers reference it at `main`. A consumer site's content source is configuration of the sync feature, not environment code.

### Token home and rationale

Recommendation: `templates/design-language/tokens.json` — one tracked source, with per-surface native artifacts materialized by `scripts/sync_design_tokens.py` and bound by the `design-tokens` gate.

Rationale: pipelines already vends shared presentation assets through the sync/check pattern (`templates/mkdocs-theme/` with byte-identical checks), so the mechanism exists and is proven. A shared runtime package cannot span five media (CSS custom properties, Rust constants, QSS tiers, template CSS); a shared *source* can. Per-surface files with no source would drift without a gate — the audit's axil purple outlier is exactly that failure. The source stays a file, so Article VII (no second store) holds and the gate stays deterministic.

### Material and motion translation per medium

| Medium | Material translation | Motion translation | Fallback |
|---|---|---|---|
| Web (overstory) | CSS blur tiers on the three levels; opaque text | duration tokens; interruptible transitions; reduced motion from first paint | opaque appearance; forced colors |
| Pages sites (mkdocs theme) | CSS tiers in `extra.css`; no blur dependency that breaks sync | transform/opacity transitions; reduced-motion removal | static stylesheet; no JS required |
| Canopy explorer | bespoke template CSS (reference implementation) | press scale 0.97/180 ms; pulse once; parallax | reduced-motion removal |
| Terminal (tuig) | palette levels + border treatment; no blur claimed | state changes render at once; no idle motion | no-color mode; terminal defaults |
| Desktop (axil) | flat tonal tiers in QSS; no blur claimed | state commits instantly; animation out of scope | forced colors via QSS |
| Game operator surface (city, deferred) | DOM panel chrome only | fades replace flying | reduced-motion fades |

### Absorption mapping (PIPE-DESIGN-R015)

Decision: cross-reference, no row move. Justification: the standard keeps a delivered row's ID because tests and commit trailers bind to it; `PIPE-PAGES-R049/R050` carry committed bound tests in `tests/test_architecture_explorer.py`, and the overstory seed carries its own bound proofs. A move would orphan those bindings. The language itself is a new capability no spec owns, so a new family is correct; the absorbed rows remain the surface-bound instances the language generalizes.

| Absorbed row | Family (stays) | Relationship to this family |
|---|---|---|
| `PIPE-PAGES-R049` (frosted-glass material, three levels) | ecosystem-pages-parity | PIPE-DESIGN-R003 generalizes its three levels; PIPE-DESIGN-R012 keeps the site as reference; the row gains a `Depends:` on PIPE-DESIGN-R003/R004 only after this family is active on the default branch |
| `PIPE-PAGES-R050` (navigation motion, press/pulse/parallax, reduced motion) | ecosystem-pages-parity | PIPE-DESIGN-R004 generalizes its motion rules; same ordering rule |
| `PIPE-PAGES-R051.9` (weight budget, glass levels, reduced motion) | ecosystem-pages-parity | unchanged; cites R049/R050, which stay |
| OVERSTORY-DESIGN seed, 41 rows (`overstory/specs/browser-design-system/`) | overstory (web-only; its plan states no cross-repo seams) | the seed stays the web implementation; its token row R002 and brand row R013 are elevated into PIPE-DESIGN-R001/R002 as fleet rules; its material row R002.1.1 and motion row R005.2 become the first consumer `Depends:` amendments; its acceptance debt (seed tasks) proceeds in parallel |

Consumer `Depends:` amendments (ordering-constrained, later lanes): overstory R002/R013/R002.1.1/R005.2, tuig R008, axil R013, city accessibility rows. This family lands first; the amendments follow.

### Naming and disambiguation

The language is named "glass theme" in spec text everywhere. "Canopy" names the architecture website in this family's surface map (PIPE-DESIGN-R012); it never names the skill, the tuig palette or the overstory material term in a requirement row. Each repository keeps its own internal material term. Pre-existing overstory row text is not touched by this family; its pending naming ruling is an owner decision recorded outside this family.

### Per-surface implementation plan (what changes where)

1. **tuig — first reference implementation.** Changes: `native/tuig/src/presentation.rs` palette values align to the canonical dark pair and brand anchor; palette levels and border treatment declared from the material group; a drift test compares the palettes with a vendored digest-pinned copy of the source (gates stay network-independent). Verification: existing contrast and no-color tests stay bound; new `palette_levels_match_the_canonical_source`; terminal snapshot determinism via the existing test backend. Rationale for first: the canopy palette already equals the canonical dark pair — the smallest diff in the fleet — and the terminal is the hardest translation, so proving the language medium-agnostic first de-risks every later surface.
2. **overstory — web seed adoption.** Changes: `src/index.css` tokens re-verified against the source; material/motion/type artifacts keep their names; seed acceptance debt (its open tasks) proceeds in parallel. Verification: token audit + brand pair audit stay bound; planned `canonical_source_values_match`; the material reference preview e2e stays bound; repeatable documentation screenshots serve as the visual-regression hook.
3. **axil — generator re-point.** Changes: `design-system/tokens.json` values re-anchored from the canonical source (accent purple becomes the brand anchor); `gen_qss.py` unchanged as the only writer of `axil/qt/colors.py`. Verification: regeneration-no-diff gate proves drift; planned `tokens_match_the_canonical_source`; widget screenshots as the visual hook.
4. **Canopy explorer — reference confirmation.** Changes: none expected; the template CSS already implements the three levels and motion rules. The lane confirms value equality with the source and lands the `PIPE-PAGES-R049/R050` `Depends:` wiring after this family is active on the default branch. Verification: existing explorer glass and reduced-motion tests; `motion_capture.cjs`.
5. **Pages shared theme — tier vendoring.** Changes: `templates/mkdocs-theme/extra.css` carries the material tiers, brand anchor and motion rules as CSS-only tiers; `base.mkdocs.yml` unchanged unless a token needs it. Verification: byte-identical sync check; `mkdocs build --strict` per consumer; planned `pages_theme_carries_the_material_tiers`.
6. **arbora-city — deferred.** No implementation lane now. When the owner lifts the deferral: DOM HUD/panel chrome only, hosted copy and embedded view; engine CSS, scene palette and style kit untouched; city render budgets and art direction unaffected. Verification at that time: a browser proof of the operator surface chrome.

Sequencing (producer first): token source and gate (rows R001–R008, R016) → tuig (R010) → overstory (R009, parallel with seed acceptance debt) → axil (R011) → Pages theme (R013) → explorer wiring (R012) → city when un-deferred (R014). The absorption test (R015) and the registry entries (index row, model node) land with this family.

## Phase 2: Task approach

`tasks.md` is generated from the rows, producer first: the token source and its tests before the gate; the gate before consumer drift proofs; conformance lanes in the sequencing above. `[P]` marks tasks that run in parallel (token groups are independent; consumer lanes are independent repositories). Each consumer lane is one task per surface because each lands in a different repository under that repository's own gates.

## Complexity Tracking

none.

## Build contract

- `uv run --frozen python -m pytest -q tests/test_design_tokens.py tests/test_design_language_absorption.py tests/hooks/test_design_tokens.py` — the family tests; every test exits with its real status and a planted violation proves the drift check fires.
- `python -m scripts.architecture_explorer.spec_families` — explorer-spec-families must pass: the `design-language` directory has a `fam` node in `scripts/architecture_explorer/model.json`.
- `pipelines-hook spec-standard`, `pipelines-hook spec-decomposition`, `pipelines-hook spec-status`, `pipelines-hook spec-trailers` on every changed spec file.
- `uvx pre-commit run --config .config/pre-commit.yaml --all-files --hook-stage pre-commit` before push; hooks are never bypassed.
- Complexity, duplication and type gates stay green with no baseline entry and no suppression (thresholds in `.config/kiss.toml` and the complexity gate config).
- `python scripts/sync_mkdocs_theme.py check` stays green after any theme asset edit.
- Readiness findings print as `ADV` until 2026-12-15; from that date the `spec-readiness` gate blocks for this directory, so the checklist and research sections stay filled.
- Code shapes: one script, one gate module, one token file; no duplicate comparison logic — the sync script and the gate share the value comparison helper.

## Production caller chain

- Gate: `pipelines-hook design-tokens` → `GATES` dict in `pipelines_hooks/cli.py:14` → planned `pipelines_hooks/design/tokens.py` `main` → reads `templates/design-language/tokens.json` plus each fetched surface artifact → exit 0 clean, 1 drift, 2 cannot run (mapping as in `pipelines_hooks/cli.py:102`).
- Sync: `python scripts/sync_design_tokens.py sync|check` (planned; pattern `scripts/sync_mkdocs_theme.py`) → materializes consumer artifacts → consumer gates prove the render: theme byte-identity (`tests/test_sync_mkdocs_theme.py::test_sync_then_check_is_byte_identical_and_detects_drift`), axil regeneration (`tests/test_design_tokens.py::test_colors_match_generated_output` in axil), overstory token audit (`src/__tests__/design-tokens.test.ts::design_system_token_audit`), tuig palette tests (`native/tuig/src/presentation.rs::baseline_themes_render_readable_static_text`).
- Explorer: `scripts/architecture_explorer/build.py` `main` → `scripts/architecture_explorer/spec_families.py` `unmapped` (`scripts/architecture_explorer/spec_families.py:29`) → `pipelines_hooks/specs/family_scope.py` `family_claims` (`pipelines_hooks/specs/family_scope.py:32`) reads the `pipe.design` node's `fam` entry; the consumer `spec-family-coverage` gate reads the model from the default branch.
- Spec pages: `scripts/spec_dashboard.py` reads `specs/README.md` and `specs/design-language/requirements.md` at build time; status stays computed.
- Obsolete paths to delete: none. This family adds; it replaces nothing.

## Cross-repo seams

- Canonical tokens → overstory web tokens: owned by `PIPE-DESIGN-R001` (pipelines) and `OVERSTORY-DESIGN-R002` (overstory); contract [contracts/canonical-tokens-overstory.md](contracts/canonical-tokens-overstory.md).
- Canonical tokens → tuig palettes: owned by `PIPE-DESIGN-R001` (pipelines) and `TUIG-RUNTIME-R008` (tuig); contract [contracts/canonical-tokens-tuig.md](contracts/canonical-tokens-tuig.md).
- Canonical tokens → axil generated colors: owned by `PIPE-DESIGN-R001` (pipelines) and `AXIL-CLIENT-R013` (axil); contract [contracts/canonical-tokens-axil.md](contracts/canonical-tokens-axil.md).

Two further contacts are not seams and hold no contract. The arbora-city DOM chrome contact (PIPE-DESIGN-R014) is deferred with the surface; its contract is authored when the deferral lifts, naming the provider row and the city consumer row. The Pages theme reaches consumer sites inside pipelines; consumer parity is already owned by `PIPE-PAGES-R008` in the same repository, so no new cross-repo contract exists for it.
