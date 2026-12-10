# PIPE-DESIGN — One glass design language across six surfaces

Owner: pipelines. Cross-repo IDs: `TUIG-RUNTIME-R008`, `AXIL-CLIENT-R013`, `OVERSTORY-DESIGN-R002`, `OVERSTORY-DESIGN-R013`, `PIPE-PAGES-R049`, `PIPE-PAGES-R050`.

## Delivery mapping

Component: design-language
Part: pipelines.design — Design language

References: [Ecosystem Pages parity](../ecosystem-pages-parity/spec.md)

## Purpose and user stories

The fleet shows one UI design language on six surfaces: the overstory web interface, the tuig terminal interface, the axil desktop interface, the Canopy architecture website, the shared GitHub Pages sites, and the arbora-city operator surfaces. The language is the glass theme: translucent layered surfaces, blur and elevation tokens, brand-anchored accent colors, and motion with reduced-motion fallbacks. This family owns the language itself, its token source, its fallback and accessibility floors, its per-surface conformance rules, and its absorption mapping. Each surface keeps its native rendering and its own bound proofs.

### User Story 1 - One visual language across surfaces (Priority: P1)

A person moves between the six surfaces and sees one brand anchor, one material system, one motion scale, and one type and spacing system. The surfaces render the language from one canonical token source through their native artifacts.

**Acceptance Scenarios**:

1. **Given** the canonical token source, **When** each surface materializes its artifact from the source, **Then** the brand pair, material levels, motion scale, type scale and spacing scale match the source values.
2. **Given** a surface whose default accent differed from the brand anchor, **When** its token generator re-anchors to the source, **Then** the rendered accent is the brand anchor and regeneration produces no diff.

### User Story 2 - Every surface stays usable without the decoration (Priority: P1)

A person with reduced-motion, reduced-transparency, forced-colors, no-color or unavailable-renderer settings keeps every function, status and control. The material never carries information by itself.

**Acceptance Scenarios**:

1. **Given** `prefers-reduced-motion` is set, **When** the surface paints, **Then** nonessential motion is removed from first paint and status feedback stays visible.
2. **Given** a no-color terminal or an opaque appearance, **When** the surface renders, **Then** text, status and controls stay intact and no information is lost.
3. **Given** a GPU-composited rendering path, **When** the fallback engages, **Then** a plain-CSS or opaque rendering preserves the same functions.

### User Story 3 - Drift is caught before it ships (Priority: P1)

A maintainer changes a token or a surface artifact, and the shared gate reports the drift before merge. The absorbed rows keep their IDs, so committed trailers and bound tests keep resolving.

**Acceptance Scenarios**:

1. **Given** a planted value change in one surface artifact, **When** the design-tokens check runs, **Then** it exits nonzero and names the surface and the token.
2. **Given** a surface artifact that no longer derives from the source, **When** the check runs, **Then** the check fails closed instead of skipping the surface.

### Edge Cases

- A terminal renderer has no blur or compositing. The material translates to palette levels and border treatment there. A row that assumed blur on every medium would be unfalsifiable on the terminal.
- A static-site renderer keeps theme assets byte-identical. Material changes must survive the sync check and the strict build.
- A canvas-drawn node does not take backdrop blur. Opaque fills appear only under reduced transparency or forced colors.
- The arbora-city 3D scene and its scene material kit stay outside this language. Only DOM operator surfaces conform.
- A moved or renamed absorbed row would break committed `Spec:` trailers and bound tests. Rows are cross-referenced by ID, never moved.

## Requirements

- **FR-001**: One tracked canonical token source defines every token group of the language. Each surface artifact derives from it. Rows: `PIPE-DESIGN-R001`.
- **FR-002**: One brand anchor and one dark neutral pair hold in light and dark. Semantic colors stay independent. Rows: `PIPE-DESIGN-R002`.
- **FR-003**: One material system with three levels: chrome, control, reading. Each medium translates the levels. Rows: `PIPE-DESIGN-R003`.
- **FR-004**: One motion scale with press feedback, interruptible transitions, and reduced motion from first paint. Rows: `PIPE-DESIGN-R004`.
- **FR-005**: Fallbacks preserve every function on every medium. Rows: `PIPE-DESIGN-R005`.
- **FR-006**: Accessibility floors hold: contrast, non-color status, focus, target size, keyboard reach, text sizing. Rows: `PIPE-DESIGN-R006`.
- **FR-007**: One type scale, one spacing scale, same-origin fonts, and density with coarse-pointer overrides. Rows: `PIPE-DESIGN-R007`.
- **FR-008**: One state vocabulary: seven states render with distinct text, and long operations are interruptible. Rows: `PIPE-DESIGN-R008`.
- **FR-009**: The overstory web interface conforms from the canonical source. Rows: `PIPE-DESIGN-R009`.
- **FR-010**: The tuig terminal interface conforms and serves as the first reference implementation. Rows: `PIPE-DESIGN-R010`.
- **FR-011**: The axil desktop interface conforms through its generated-token pipeline. Rows: `PIPE-DESIGN-R011`.
- **FR-012**: The Canopy architecture website conforms and stays the material reference. Rows: `PIPE-DESIGN-R012`.
- **FR-013**: The shared Pages theme and its sites conform under the byte-identical sync. Rows: `PIPE-DESIGN-R013`.
- **FR-014**: The arbora-city operator surfaces conform within their DOM scope. Implementation deferred. Rows: `PIPE-DESIGN-R014`.
- **FR-015**: The absorbed rows keep their IDs and families. This family cross-references them. Rows: `PIPE-DESIGN-R015`.
- **FR-016**: One conformance gate binds the source to every surface artifact. Rows: `PIPE-DESIGN-R016`.

## Success Criteria

- **SC-001**: The canonical source covers eight token groups: color, type, spacing, material, motion, floors, fallback, state. Rows: `PIPE-DESIGN-R001`.
- **SC-002**: The brand pair `#04bd88` on `#16251a` and the dark pair `#f1f5eb` on `#121c17` meet 4.5:1 in both themes. Rows: `PIPE-DESIGN-R002`.
- **SC-003**: Five surfaces are implementable now; the sixth (arbora-city) is deferred by owner directive. Each carries a bound or planned test. Rows: `PIPE-DESIGN-R009`, `PIPE-DESIGN-R010`, `PIPE-DESIGN-R011`, `PIPE-DESIGN-R012`, `PIPE-DESIGN-R013`, `PIPE-DESIGN-R014`.
- **SC-004**: Every consumer sync or regeneration check passes after its materialization: theme byte-identity, axil regeneration no-diff, overstory token audit, tuig palette tests. Rows: `PIPE-DESIGN-R013`, `PIPE-DESIGN-R011`, `PIPE-DESIGN-R009`, `PIPE-DESIGN-R010`.
- **SC-005**: Reduced motion removes nonessential motion from first paint on every surface that moves. Rows: `PIPE-DESIGN-R004`, `PIPE-DESIGN-R005`.
- **SC-006**: A planted token drift fails the design-tokens check with a surface-and-token finding. Rows: `PIPE-DESIGN-R016`.

## Assumptions

- A-1: The canonical home of the language is this family; the ownership table routes a rule for every repository to pipelines. Status: decided D-1. Decision: pipelines owns the language; each surface owns its rendering.
- A-2: "Canopy" names the architecture website in this family. Status: decided D-2. Decision: the surface "canopy" is the Canopy architecture explorer, not the canopy skill, the tuig palette name, or the overstory material term.
- A-3: The brand anchor is the fleet green with its paired dark foreground. Status: decided D-3. Decision: the anchor elevates the overstory brand row; the axil default accent re-anchors to it.
- A-4: The token home is `templates/design-language/tokens.json` with a sync/check script. Status: decided D-4. Decision: one tracked source, per-surface native artifacts, drift checked by the shared gate.
- A-5: The arbora-city implementation is deferred. Status: decided D-5. Decision: the row states the DOM scope; the plan sequences it last.
- A-6: Absorption is cross-reference, not row move. Status: decided D-6. Decision: absorbed rows keep IDs, families, trailers and bound tests.
- A-7: Cross-repo row-ID citations stay out of requirement rows. Status: decided D-7. Decision: rows cite test paths and same-repo rows only; the plan and contracts name the consumer rows.
- A-8: The language is named generically "glass theme" in spec text. Status: decided D-8. Decision: no external design-product name appears in this family; the pending grandfather ruling on pre-existing overstory row text stays with the owner and outside this family.

## Why a new spec

Search recorded 2026-12-06. Read: `pipelines/specs/ecosystem-pages-parity/` (PIPE-PAGES-R049/R050 own the Canopy site's material and motion; the family owns pages parity, not a fleet language), `pipelines/specs/gates/`, `pipelines/specs/spec-readiness/`, `overstory/specs/browser-design-system/` (the 41-row web seed; its plan states "Cross-repo seams: None" and its contract owns the browser surface only), `tuig/specs/terminal-runtime/` (R008 owns the terminal theme contract for one medium), `axil/specs/desktop-client/` (R013 owns the generated-token pipeline for one medium). No spec owns a design language spanning six surfaces. The ownership table routes "a gate, a page, or a release rule for every repository" to pipelines. A new spec is therefore correct, and it absorbs nothing: the site rows and the web seed keep their IDs (PIPE-DESIGN-R015).

## Scope and interfaces

Owned: the language definition (token groups, naming, material levels, motion scale, fallback and accessibility floors), the canonical token source and its sync/check mechanism, the conformance gate, the per-surface conformance rules, and the absorption mapping.

Surface map ("canopy" disambiguation):

| Surface | Repository | Rendering | Conformance row |
|---|---|---|---|
| overstory web interface | overstory | web tokens, primitives | PIPE-DESIGN-R009 |
| tuig terminal interface | tuig | palette levels, borders | PIPE-DESIGN-R010 |
| axil desktop interface | axil | generated tokens, QSS tiers | PIPE-DESIGN-R011 |
| Canopy architecture website | pipelines | explorer template CSS | PIPE-DESIGN-R012 |
| shared GitHub Pages sites | pipelines + consumers | shared theme stylesheet | PIPE-DESIGN-R013 |
| arbora-city operator surfaces | arbora-city | DOM HUD and panels | PIPE-DESIGN-R014 (deferred) |

The word "Canopy" names the architecture website in this family. It does not name the canopy skill (markdown-only harness instructions), the tuig palette name, or the overstory material term. Each repository keeps its own internal material term.

Non-goals: the 3D scene fidelity language (stays in the overstory seed and the city art direction), resize continuity rows (stay in their owning families), AI-output presentation rows (next wave, after the token/material/motion spine is active), ergonomics rows beyond the floors (next wave), and any runtime component library. This family names tokens, materials, behaviors and gates; it does not name other repositories' component files.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `PIPE-DESIGN-R001` | plan.md Phase 1 | T-001 | |
| FR-002 | `PIPE-DESIGN-R002` | plan.md Phase 1 | T-002 | |
| FR-003 | `PIPE-DESIGN-R003` | plan.md Phase 1 | T-003 | |
| FR-004 | `PIPE-DESIGN-R004` | plan.md Phase 1 | T-004 | |
| FR-005 | `PIPE-DESIGN-R005` | plan.md Phase 1 | T-005 | |
| FR-006 | `PIPE-DESIGN-R006` | plan.md Phase 1 | T-006 | |
| FR-007 | `PIPE-DESIGN-R007` | plan.md Phase 1 | T-007 | |
| FR-008 | `PIPE-DESIGN-R008` | plan.md Phase 1 | T-008 | |
| FR-009 | `PIPE-DESIGN-R009` | plan.md Phase 1 | T-009 | |
| FR-010 | `PIPE-DESIGN-R010` | plan.md Phase 2 | T-010 | |
| FR-011 | `PIPE-DESIGN-R011` | plan.md Phase 2 | T-011 | |
| FR-012 | `PIPE-DESIGN-R012` | plan.md Phase 1 | T-012 | |
| FR-013 | `PIPE-DESIGN-R013` | plan.md Phase 2 | T-013 | |
| FR-014 | `PIPE-DESIGN-R014` | plan.md Phase 2 | T-014 | |
| FR-015 | `PIPE-DESIGN-R015` | plan.md Phase 1 | T-015 | |
| FR-016 | `PIPE-DESIGN-R016` | plan.md Build contract | T-016 | |
