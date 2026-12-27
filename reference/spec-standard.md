# Spec standard (spec-standard)

This standard governs every `specs/` tree in the ecosystem. Each repository links here and keeps no local copy of these rules. The `spec-standard` gate enforces the mechanical rules. The `spec-status`, `spec-decomposition`, and `spec-trailers` gates enforce the row lifecycle.

## Extend first

Read the existing specs before any code change and before any new spec text.

1. Search the owning repository: `git grep -n "<term>" -- specs`. Search the other owners by ID prefix.
2. If a spec owns the behavior, extend that spec. Use one of the three extension forms below.
3. If a spec in another repository owns the behavior, add the row there. Link the row from the dependent spec by ID.
4. Create a new spec only for a capability that no spec owns. Record the search and its result in the `spec.md` section "Why a new spec".

One capability has one owning spec. A second spec, planner, selector, or store for an owned capability is a defect.

## Ownership boundaries

One repository owns each kind of requirement. Ask these questions in order. The first "yes" names the owner.

| Question about the requirement | Owner | Examples |
|---|---|---|
| Is it a fact, a vocabulary term, a query, or a choice among options? | medulla | Model facts, the decision that selects tools, run-trace vocabulary |
| Is it a mechanism inside a run, or the application of a decision? | agent-utilities | The run loop, context management, the signed dispatch envelope |
| Is it a check when work enters the system, or a served operation? | arbora | Admission, the operation registry, the gateway |
| Is it a property of a tool, a source, or a connector contract? | agent-connector-sdk | Read-only flags, argument schemas, certification |
| Is it the behavior of one external system? | That connector repository | One vendor's operations and mappings |
| Is it something a person sees or does? | agent-webui, agent-terminal-ui, geniusbot | Views, controls, honest states |
| Is it a gate, a page, or a release rule for every repository? | pipelines | Hooks, the spec-delivery page, this standard |

A requirement that needs two answers becomes two linked rows, one in each owner. Each row cites the other by ID.

A client must read a served operation. A client must not compute a decision and must not call the engine directly.

arbora must hold no policy table. agent-utilities must hold no fact store. Only the engine decides among options.

A design section in `plan.md` must trace the requirement to the live call path. It names the entry point, each function on the path, and the place the new behavior attaches. A row that no production caller reaches is not delivered.

## Extension forms

| Form | Use | Where |
|---|---|---|
| Child row | Narrow, split, or complete an existing requirement | `<ID>-R012.4` under `<ID>-R012` in `requirements.md` and `tasks.md` |
| New rollup | Add a requirement that the spec owns but does not state | Next free `R###` at the end of the same spec |
| Correction | Change a wrong or outdated statement | Edit the row and the `plan.md` text in place. The commit message states the reason. |

A spec states the current requirements only. A moved or renamed row takes its new ID in every file; no row is left behind under the old ID. A removed requirement is deleted from the spec. Git history holds every previous state. A delivered row keeps its ID, because tests and commit trailers bind to it. Every active row ID matches `^[A-Z][A-Z0-9]*(-[A-Z0-9]+)*-R[0-9]{3}(\.[0-9]+)*$`; an older form such as `DS-01` is renamed, and the `.config/spec-aliases.toml` entry `"DS-01" = "<ID>-R012"` keeps old `Spec:` trailers resolving. An exact retired standard ID can also map to its current row, for example `"FOO-R002.2.2.3.1" = "FOO-R002.2.3.1"`. The old ID must have no current requirement row, including a retired tombstone, and the target must be an active requirement row. Alias chains, cycles and targets that start with a retired prefix are refused. An exact alias whose key starts with a retired prefix is allowed; it applies before the prefix mapping. Exact aliases apply only to the named ID, not its children. Trailer validation still requires a bound test for the canonical target and refuses unknown IDs.

## Audits, reviews, and carry-overs

An audit, a review, a gap analysis, and a carry-over produce findings. Findings are not a capability, so they never get a spec directory.

- A finding against a row lands as a child row or a correction in the spec that owns the row.
- A missing requirement lands as a new rollup in the spec that owns the capability.
- A finding against another repository lands in that repository's owning spec.
- An audit leaves no record in the spec beyond the rows it changed. The commit message and the pull request hold the method and the result.

Directory names and spec IDs must not contain `audit`, `review`, `gap`, `carryover`, `followup`, or `fix`.

## Own words

A requirement states what this platform must do, in this platform's terms.

- A requirement must not name another product, vendor, harness, framework, or competing system.
- A requirement must not define itself by comparison, such as "like X" or "parity with X".
- A requirement may name an open protocol, format, or standard that the platform implements.
- A connector requirement names the one external system it integrates. No other spec names that system.
- Spec content is self-contained. A spec row must not reference third-party products, systems, papers, or repositories as inspiration, analysis, or comparator — no product or system names, no "surveyed/comparator/inspired-by" framing, no paper or arXiv citations in rows or in plan References sections. External names may appear only where the row is about integration support, interop, or use of that product's API/protocol (for example a connector for an external service, a git-compatible export, or an arXiv API source type). Comparative analysis and research grounding live in the owning spec's `research.md` (see "Research"), stated as capabilities and techniques. Source records with digests live outside the repository, never in its `specs/` tree.
- A value taken from a paper is a starting default. A measurement on this platform replaces it.

A rollup must include a wiring row and a hot-path proof row. The wiring row names the production call site as `file:line`. The hot-path proof row is an integration test that enters at the real entry point and observes the effect through the wired call site. A unit test of a function that no production caller reaches does not prove a rollup.

## Names

| Item | Rule | Example |
|---|---|---|
| Spec ID | `<OWNER>-<AREA>`, upper case, hyphen-separated, no numeric suffix | `MEDULLA-IDENTITY` |
| Owner prefix | The owner map in the repository `specs/README.md` | `MEDULLA`, `MERISTEM`, `ARBORA`, `SCION`, `OVERSTORY`, `TUIG`, `AXIL`, `UNDERSTORY`, `PIPE`, `US` |
| Directory | The area in lower case, hyphen-separated, with no numeric prefix | `specs/identity/` for `MEDULLA-IDENTITY` |
| File and directory names | Lower-case kebab-case. Upper case only for `README.md`, `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, `LICENSE` and `CHANGELOG.md`. Recorded `evidence/` files keep the name of their tool | `test-spec.md` |
| Headings and row titles | Sentence case headings. A row title is a bold sentence that ends with a period | `**Short name.**` |
| Placement | Plans only in `specs/<family>/plan.md`, templates only in `.specify/templates/`, the constitution only in `.specify/memory/` | |
| Title line | The first line of `spec.md`: `# <ID> — <Title>` with an em dash | `# MEDULLA-IDENTITY — Engine identity and scope` |
| Row ID | `<ID>-R<nnn>`, children `.n`, three digits | `MEDULLA-IDENTITY-R007.2` |
| Index | One line per spec in `specs/README.md`: `` [`<ID>`](<dir>/spec.md) — <one sentence> `` | |

Prefixes follow the owning repository name; old prefixes resolve through spec-aliases (`"EG-" = "MEDULLA-"` in `.config/spec-aliases.toml` of the owning repository). `pipelines-hook spec-prefix-rename` performs the rewrite in a repository checkout and is idempotent.

A connector repository uses its repository name as the area, in upper case, after the owner prefix `CONN`. Example: `CONN-JELLYFIN-MCP`.

A directory that predates this standard keeps its name until its spec is next extended. The ID and title rules apply now.

## How to add a requirement

Never write a spec header, row or rollup by hand. `pipelines-hook spec new` and `pipelines-hook spec add-row` write them, and every place that needs your words holds a `[NEEDS CLARIFICATION: ...]` marker. The clarification check fails until you replace each marker. Then one command checks the family:

```bash
PIPELINES_READINESS_BLOCKING=1 pipelines-hook spec
```

Run both from the repository root. First decide where the requirement belongs (Extend first, Ownership boundaries). Most requirements extend an existing family.

### Path A: append a row to an existing family

1. Choose the parent. It is the row whose behaviour the new row is one verifiable part of. For a new top-level capability of the family, the parent is the spec ID itself (`PIPE-WIDGETS`), and the command adds the next `Rnnn`.
2. Run `pipelines-hook spec add-row <family> <parent>`, for example `pipelines-hook spec add-row widget-cache R001`. It numbers the next child (`R001.2` after `R001.1`), so never pick a number yourself.
3. The command writes the child row after the parent's last descendant, its test entry, its failure-mode matrix line and its task line. A parent that already lists its children in `Depends:` gains the new child there. A leaf parent becomes a rollup: its prerequisites move to the new child and the parent lists the child. A parent still holding the generated skeleton loses its own test, matrix and task lines. A written leaf parent keeps them: the command prints a note, and you delete them unless the parent keeps behaviour of its own.
4. Replace every marker. `Trigger:` starts with When, While or If. `Outcome:` is one observable result. `Refuses:` names codes the code really emits, or `none`. The acceptance cell is the bound test as `path::name`, and the test carries the row ID (`# spec: <row ID>`).
5. Run the check command. Never write a state: the rollup parent's state is computed from its children (`pipelines-hook spec-status --write` shows it in the gitignored `status.json`).

The row it adds, under the parent `PIPE-WIDGETS-R001`:

<!-- scaffold: add-row requirements.md -->
```markdown
| `PIPE-WIDGETS-R001.2` | **[NEEDS CLARIFICATION: short name]** [NEEDS CLARIFICATION: the actor and the behaviour it must show] Trigger: When [NEEDS CLARIFICATION: the event that starts the behaviour]. Outcome: [NEEDS CLARIFICATION: one observable outcome]. Refuses: none. Caller chain: [NEEDS CLARIFICATION: entry point to the new code]. Shape: [NEEDS CLARIFICATION: files, types and the existing helper to reuse]. Depends: none. | `[NEEDS CLARIFICATION: path::name of the test that proves the row]` |
```

The parent then lists both children:

<!-- scaffold: add-row parent -->
```markdown
| `PIPE-WIDGETS-R001` | **[NEEDS CLARIFICATION: short name]** [NEEDS CLARIFICATION: what the children deliver together] Depends: PIPE-WIDGETS-R001.1, PIPE-WIDGETS-R001.2. | Rolls up its child rows. |
```

The test entry, the matrix line and the task line it adds:

<!-- scaffold: add-row test entry -->
```markdown
- `PIPE-WIDGETS-R001.2`: [NEEDS CLARIFICATION: path::name of the bound test and what it observes]
```

<!-- scaffold: add-row matrix line -->
```markdown
| `PIPE-WIDGETS-R001.2` | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] | [NEEDS CLARIFICATION: a covering row ID, or n/a: the reason] |
```

<!-- scaffold: add-row tasks.md -->
```markdown
- [ ] T002 [US1] PIPE-WIDGETS-R001.2 [NEEDS CLARIFICATION: the task that delivers the row]
```

### Path B: create a new family

1. Pick the ID and the directory name (Names): an upper-case spec ID with the repository prefix and a lower-case kebab-case directory.
2. Pick the part. Run `pipelines-hook spec new <family> --id <ID> --title <title> --component <component>` with no `--part`: it exits 2 and lists the part ids this repository's specs already declare. Reuse one when the family belongs to it. Otherwise name a new child of the repository's top-level part, which `scripts/architecture_explorer/registry.json` maps under `pages_node`, and pass `--label` with its human name.
3. Run it again with `--part`, for example:

```bash
pipelines-hook spec new widget-cache --id PIPE-WIDGETS --title "Widget cache" --component Gates --part pipelines.widgets --label Widgets
```

4. It writes `spec.md`, `requirements.md`, `test-spec.md`, `plan.md`, `tasks.md`, `research.md` and `checklists/requirements.md`, and lists the family in `specs/README.md`. `spec.md` holds exactly one `Component:` line and one `Part:` line. `requirements.md` holds the rollup row `R001` and its first child `R001.1`; add more children with Path A.
5. Replace every marker, check each `checklists/requirements.md` item, and have a reviewer who is not the author fill `## Review` in `research.md` (Spec readiness). Then run the check command.

The header it writes in `spec.md`:

<!-- scaffold: new spec.md -->
```markdown
# PIPE-WIDGETS — Widget cache

Owner: pipelines. Cross-repo IDs: none.

## Delivery mapping

Component: Gates
Part: pipelines.widgets — Widgets
```

The rollup row and its first child in `requirements.md`:

<!-- scaffold: new requirements.md -->
```markdown
| ID | Requirement | Acceptance |
|---|---|---|
| `PIPE-WIDGETS-R001` | **[NEEDS CLARIFICATION: short name]** [NEEDS CLARIFICATION: what the children deliver together] Depends: PIPE-WIDGETS-R001.1. | Rolls up its child rows. |
| `PIPE-WIDGETS-R001.1` | **[NEEDS CLARIFICATION: short name]** [NEEDS CLARIFICATION: the actor and the behaviour it must show] Trigger: When [NEEDS CLARIFICATION: the event that starts the behaviour]. Outcome: [NEEDS CLARIFICATION: one observable outcome]. Refuses: none. Caller chain: [NEEDS CLARIFICATION: entry point to the new code]. Shape: [NEEDS CLARIFICATION: files, types and the existing helper to reuse]. Depends: none. | `[NEEDS CLARIFICATION: path::name of the test that proves the row]` |
```

`tests/test_spec_scaffold.py` proves that each block above is the generator's output and that the family passes the spec gates once its markers are filled, so this section cannot drift from the gates.

## Files

The standard adopts the file layout of the [upstream spec-driven toolkit](https://github.com/github/spec-kit) and adds the requirement register. Each spec directory holds these required files:

| File | Content |
|---|---|
| `spec.md` | Outcome, prioritized user stories, edge cases, `FR-` and `SC-` labels, assumptions, scope, "Why a new spec" |
| `plan.md` | The plan template sections (see "Plan format"), as they are now |
| `requirements.md` | One table row per requirement ID |
| `tasks.md` | One numbered task per requirement row, producer first |
| `test-spec.md` | One test row per requirement, with the proving test name |

Each repository also holds `.specify/memory/constitution.md`. It is one page. It links the organization standards by public URL and adds only the rules of that repository. `.specify/templates/constitution-template.md` is the starting text.

The templates live only in `.specify/templates/`: `spec-template.md`, `plan-template.md`, `tasks-template.md`, `checklist-template.md`, `constitution-template.md`, plus `requirements-template.md` and `test-spec-template.md`. Pipelines owns them. `scripts/sync_spec_templates.py` copies them into a repository, and the published `spec-templates` hook fails when a repository's copy differs. A `specs/_template/` directory is a finding.

Status is derived, never committed. `pipelines-hook spec-status --write` computes `specs/<dir>/status.json` (gitignored) from `requirements.md`, `Spec:` trailers in Git history, test bindings and the frozen `.config/spec-legacy-landings.json`. Page builders, the architecture explorer and CI gates compute it the same way at read time, so pull requests carry only source and two pull requests on one spec never conflict on status. A tracked `specs/*/status.json` fails the `spec-status` gate.

The four states are `SPECIFIED`, `LANDED`, `VERIFIED` and `RETIRED`. No spec file writes a state. The upstream `Status:` header is not used.

A live row that has no bound test yet names the version it is planned for, with the clause `Release: X.Y.Z.` in its text. This is a plan and not a state. `pipelines-hook spec-release --version X.Y.Z` runs at a release and stops the version when one of its own rows, or a row without this clause, has no bound test.

Design, architecture, coverage, and cross-repository notes are sections of `plan.md`. Files named `design.md`, `architecture.md`, `coverage.md`, or `cross-repo.md` must not exist.

## Optional artifacts

A spec directory may also hold these optional artifacts. The plan step adds each one only where it carries real content, and the analysis check requires it there:

| Artifact | Content | Required when |
|---|---|---|
| `contracts/` | One human-written `.md` contract document per cross-repo seam: a Wire shape section, a Refusal codes section, and `Provider:` and `Consumer:` lines that name the row IDs on both sides (see "Contracts"). No generated contract | `plan.md` lists a seam under `## Cross-repo seams` |
| `data-model.md` | Entities, fields and relations | A row adds types, ontology classes or tables |
| `quickstart.md` | The shortest path that shows the feature working; it names the scenario or test command that runs the served proof | A row is a served behaviour row (its text says "served" or "hot-path proof") |
| `research.md` | Findings that support a decision in `plan.md`, stated in this platform's terms | `## Phase 0` lists unknowns; the file must not exist when it says "no unknowns" |
| `checklists/` | Requirement-quality checklists; `checklists/requirements.md` is filled before landing from `.specify/templates/checklist-template.md` | Always, for a touched spec |

The `spec-verifier` skill writes its report to `checklists/analysis.md`. The check fails for a touched spec and is advisory for any other spec; a row finding fails when the change adds the row.

## Contracts

A contract is the boundary registry entry for one seam between two repositories. The file is `specs/<family>/contracts/<seam>.md`. An author writes it by hand. No generator writes a contract.

A contract holds these lines and sections:

| Part | Content |
|---|---|
| `Provider: <repository> <ROW-ID>` | The repository and the row that provide the seam |
| `Consumer: <repository> <ROW-ID>` | The repository and the row that consume the seam |
| `## Wire shape` | The request and the response, or the record, that crosses the seam |
| `## Refusal codes` | Each code the provider returns and what it means |
| `## Authoritative types` | Links to the code types in the owning repositories |
| `## Test vectors` | Links to the files that hold the vectors both sides test against |

A row that cites a row of another repository must be covered by a contract that names both rows. The `contract-coverage` check enforces this on touched specs. The engine ingests contracts as a seam graph, and routing uses that graph to find the owners on both sides.

## Narrative and task format

`spec.md` uses these sections, in this order after the delivery mapping:

1. `## User Scenarios & Testing` holds stories headed `### User Story N - <title> (Priority: P1)`. Each story lists acceptance scenarios as `**Given** …, **When** …, **Then** …`. The subsection `### Edge Cases` closes the section.
2. `## Requirements` holds `FR-` labels. `## Success Criteria` holds `SC-` labels. Each label names the `-R` rows it maps to. Each named row must exist in `requirements.md`. The labels restart at 001 in each spec; only the row IDs are unique across the ecosystem.
3. `## Assumptions` holds the assumptions that bound the scope.

A question that blocks a row carries the marker `[NEEDS CLARIFICATION: <question>]`. The marker must be resolved and deleted before the row lands; the gate fails while one remains in `spec.md` or `requirements.md`.

A task line in `tasks.md` reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. The task number and the row ID are required. The `[P]` and `[US1]` tokens are optional.

## Plan format

`plan.md` follows the plan template of the [upstream spec-driven toolkit](https://github.com/github/spec-kit), plus three sections of this platform. The sections, in order:

1. `## Summary`
2. `## Technical Context` with the fields Language/Version, Primary Dependencies, Storage, Testing, Target Platform, Project Type, Performance Goals, Constraints and Scale/Scope
3. `## Constitution Check`: each principle of the repository constitution, pass or fail, with the justification
4. `## Project Structure`: real repository paths
5. `## Phase 0: Research`: unknowns and their resolution, written to `research.md` when any unknown exists
6. `## Phase 1: Design`: written to `data-model.md`, `contracts/` and `quickstart.md` as applicable
7. `## Phase 2: Task approach`
8. `## Complexity Tracking`: each constitution violation with its justification
9. `## Build contract`: the real gate thresholds and code shapes
10. `## Production caller chain`: entrypoint to owner, with file and line
11. `## Cross-repo seams`: each seam by the row ID that owns it

## Pre-untangled design

A new or amended row describes the untangled design, so the code that follows never needs a later redesign. `plan.md` states under `## Phase 1: Design`, in one line each:

1. **Owner.** The one repository and unit that owns the behaviour, by the [ecosystem boundaries](ecosystem-boundaries.md) table. A row split across owners is filed as one row per owner.
2. **Cohesion.** What changes together with this behaviour and lives beside it, and what changes for another reason and stays apart.
3. **Dependency direction.** Every new import or call points toward code that changes less. A row that needs an upward dependency or a cycle states the interface that reverses it.
4. **Interface depth.** The small public surface that hides the work, and the internals no caller reaches. A new abstraction names its two current call sites by file, or the answer is `none`; with one call site the design uses concrete code.
5. **Special cases.** The cases the design avoids by treating them uniformly. A branch that patches one symptom is not a design.
6. **State.** A lifecycle is an explicit state machine with named states, events and legal transitions, never a flag, a string or a nullable timestamp.
7. **Environment.** Anything a deployment must vary is configuration of a specified feature. A script in an environment repository is a row in the owning repository.

An answer may be `none` with its reason. The consistency analysis reports a plan with a `## Phase 1: Design` section that lacks an answer for any of the seven items, or whose interface depth answer declares a new abstraction but names fewer than two call-site files. The finding fails when the change touches `plan.md` and is advisory otherwise. An upward or cyclic dependency is enforced by the `coupling` gate, and custom code in an environment repository by the `environment-config-only` gate (Article XI, Article XXV, Article I).

## Secret-bearing data

A row that adds or changes a served response, a log, a trace, an error or an evidence file states how it keeps credential material out (constitution Article XX). A response states which fields are secret-bearing and that the connector model layer removes or redacts them by default through the shared SDK redaction capability. A tool that must return a newly minted secret states that it returns the secret once, in a field marked secret-bearing (`x-secret-bearing`). A row, a test vector and an evidence file never hold a secret value: a fixture builds a credential-shaped string at run time. The `secret-fields` gate checks connector models, schemas, served output schemas and recorded outputs (`PIPE-GATES-R097`).

## Consistency analysis

The gate also runs a cross-file analysis of each spec directory, the counterpart of the upstream analyze step. It reports an active row with no task line, a task naming no existing row, a behaviour row with neither a bound test nor a test-spec entry, an `FR-` or `SC-` label cited but not defined (or defined twice) in `spec.md`, an open clarification marker in any design file, and a plan whose Phase 1 design answers are missing or name a new abstraction with fewer than two call sites (see Pre-untangled design). A backticked repository path in a row must exist unless its bullet or table row says it is planned (`(planned`, `(new`, `does not exist yet`, `owning change adds`). A rollup parent is covered by its child rows. A row finding fails when the change adds the row; the others fail when their file is touched.

## Complete rows

A behaviour row holds enough text to implement without an assumption. Each active row that is not a rollup parent carries a `Caller chain:` sentence (entry point to the new code), a `Shape:` sentence (files, types and the existing helper to reuse) and a served test as `path::name`. It also names, where they apply, the files, types and fields, refusal codes from the one taxonomy, the write path, the knobs with starting values, the `Depends:` clause (see Row dependencies), the `Formal:` clause when the row names a theorem (see States), and each cross-repository seam by ID on both sides. A row never says TBD. The check fails a row the change adds and is advisory for any other row.

## Delivered means

The standard is opinionated about what a delivery must satisfy, not about how long it takes or who does it. A row is delivered when all of these hold:

1. The row's behaviour is fully implemented, as its text says.
2. It is wired to its production entry point, and a search finds a production caller outside the new code and its tests.
3. Every test level the row's test-spec names passes.
4. The tests are bound to the row.
5. The gates verify it.

There is no time limit, no unit-of-work size, and no rule about how many agents deliver a row or how they are scheduled. *Recommendation, not a rule:* group rows that share an entry point into one bundle, and deliver bundles in dependency order, producer first (see [bulk delivery](bulk-delivery.md)). Resource rules (build-host placement, no builds on the development host, concurrency caps that protect hardware) are separate and stay in force.

## Row dependencies

Every requirement row carries a `Depends:` clause in its Requirement cell, after the `Shape:` sentence, because a row is one table line. The clause lists the row IDs the row needs before it can be delivered, in the same repository or another, or says `Depends: none`.

```markdown
| `FOO-R004` | **Cache reads.** The reader serves repeats from memory. Caller chain: ... Shape: ... Depends: FOO-R002, BAR-R017.1. | `tests/t.py::test_a` |
| `FOO-R005` | **Name the cache.** ... Depends: none. | `tests/t.py::test_b` |
```

- A prerequisite that no row defines, such as a type, method, table or contract nobody has specified, gets its own row first. The dependent row then lists that row. A row never depends on prose.
- A design question is not a dependency. Decide it from the constitution and record the decision in `research.md` or `plan.md`; a row that waits on an open question carries a `[NEEDS CLARIFICATION: ...]` marker instead.
- A rollup parent lists its children or `none`. A child lists the siblings it needs, not its parent.
- `Depends:` is the only spelling. Delivery tooling and the gate read no other.
- The list is conjunctive: the row needs every listed row. Never write alternatives (`X or Y`) or a conditional prerequisite in prose next to row IDs; decide the alternative, or give the open prerequisite its own row and list it. Name a row by its full ID (`FOO-R002`) or a relative one (`R002`, `.1`); a token that looks like a row ID but is none (`FOO-REPO-INGEST`) is refused.
- *Gate*: `spec-standard` fails a `Depends:` ID that names no active row and any dependency cycle among a repository's rows. It checks an ID of another repository against the cross-repository index when `PIPELINES_SPEC_ID_INDEX` names one, and accepts it otherwise. It fails a clause whose prerequisites hold an `or` alternative or a malformed row-like token, with the same reader and the same messages the spec pages use, so such a row fails in its own repository before a page refuses it. A row with no `Depends:` clause is a warning (`ADV`, one line per spec) until 2027-01-01. From that date it is an error for every active row.

## Requirements checklist

Before a spec lands its author fills `checklists/requirements.md` from `.specify/templates/checklist-template.md`. An unchecked item is a finding.

## Research

Research that feeds a feature goes in the owning spec's `research.md`, never in a private notes tree.

- It describes capabilities and techniques only. It names no external project, product or vendor.
- It records each decision with its rationale and the alternatives that were rejected, in this platform's terms.
- Assessments of other systems become a capability comparison with no names.
- Once the research lands, the spec, plan and tasks follow in the same change, wired to production. The Complete rows rules apply.

*Why*: a spec-kit research file already exists for this, and a private location is invisible to the next implementer. *Gate*: `spec-standard` (Optional artifacts and Third-party names).

## Commit trailers

Git reads trailers only from the last paragraph of a commit message. Put `Spec: <ID>` directly above the `Co-Authored-By:` line, with no blank line between them. A blank line between them leaves no `Spec:` trailer and the `spec-trailers` gate fails. A `Spec:` value lists IDs separated by commas, whitespace or `/`; a bare `R###` after a separator inherits the preceding prefix, and `none (<reason>)` is one exemption, whatever punctuation the reason has. A rollup parent named in a trailer is proven by its children: it passes when every leaf under it has a bound test, and the gate names the unbound leaves. Every lane brief repeats this rule. *Gate*: `spec-trailers`.

A dependency-update bot's commit needs no `Spec:` trailer when it changes only dependency manifests and lock files. The repository lists the bot as exact `name` and `email` in `.config/spec-bots.toml` (`[[dependency_bot]]` tables); the commit is treated as `Spec: none (deps)`. A commit from the same bot that touches any other path is checked like any other. *Gate*: `spec-trailers`.

## Registries keyed on spec directories

A page, explorer model, index or dashboard that maps by spec directory name changes in the same pull request that adds, renames or removes a spec directory. A new directory with no entry fails the page build after the merge and blocks later changes to that page. *Gate*: the spec-standard `Part:` check (`PIPE-PAGES-R063.2`) fails when a spec declares no valid part.

## Rows

- One requirement per row. One row is one verifiable behaviour, or a rollup of such rows. A row has no time or effort size.
- A row names the file it touches and the test that proves it.
- A cross-repository prerequisite is a row in the owning repository. The dependent row links it by ID.

## States

| State | Definition |
|---|---|
| `SPECIFIED` | The requirement is written. No code for it is on the default branch. |
| `LANDED` | A commit that carries its ID in a `Spec:` trailer is on the default branch. |
| `VERIFIED` | It is `LANDED` and a test bound to its ID exists. |

A spec's state is the lowest state of its rows.

A row may carry a `Formal:` clause naming its theorem as `<namespace>/<name>`. A formal row reaches `VERIFIED` only when its theorem's check is recorded against the row's current content hash; a stale proof leaves the row at `LANDED`. The four states form a bounded lattice, `SPECIFIED` below `LANDED` below `VERIFIED` with `RETIRED` as the absorbing element, and the computed state is the lattice meet: it is monotone through rollups and never raises a state above its rows.

No other state, acceptance value or status label exists. Do not write a status line in `spec.md`, `plan.md`, `tasks.md` or `test-spec.md`; the generator owns the state.

## Vocabulary and ontology alignment

A spec is data before it is a page. Each repository keeps one glossary, and every domain term in its specs comes from that glossary.

- **One glossary per repository.** The glossary defines each term once. Each entry maps to a class of the medulla spec-driven-development ontology. A spec must not define a term the glossary lacks, and must not use a second name for a glossary term.
- **Typed graph data.** Spec rows, their `Depends:` links, cross-repository seams, bound tests and refusal codes are typed graph data. Each has a class and a stable ID, so a spec ingests into the knowledge graph without a custom parser.
- **Row, commit, test.** Each landed row links to the commits that carry its `Spec:` trailer, by commit hash, and to its bound test. The graph then holds the chain row, commit, test.
- **Validation.** SHACL shapes validate the ingested specs. The existing Python gates stay the enforcement until those shapes ship. The shapes and the ingest are tracked as MEDULLA-SDD rows (filed in medulla).
- **Gate.** `PIPE-GATES-R100` checks a repository's specs against its glossary and the ontology mapping.

## Ontology IRIs

Constitution Article XXXIII sets the rule; `PIPE-GATES-R101` checks it. A spec that adds or changes a vocabulary states its module and keeps to these rules.

- **One base.** Every ontology IRI the ecosystem mints is `https://knuckles-team.github.io/ontology/<module>#` (an ontology header is the same without the `#`).
- **Domain modules.** A module is named for the domain it covers: `core`, `harness`, `decision`, `orchestration`, `architecture`, `safety`, `connector/<system>`. No path segment is a product, repository or package name, so a rename never touches stored data.
- **HTTPS, no version.** The namespace is `https` and versionless. A version appears only in `owl:versionIRI`, as `.../ontology/<module>/<version>`.
- **Defined once.** The base is the core ontology constant of the engine. Packs and connectors derive their namespaces from it through the connector SDK's ontology generation. No spec, test or source file types the base by hand.
- **Collisions.** Before two namespaces merge into one module, compare their local names. If one name means two things, keep two modules.
- **Standard vocabularies stay.** W3C, Dublin Core, schema.org, FIBO, OGC and similar namespaces are used as published.
- **Gate.** `ontology-iri` fails a custom namespace outside the base, an `http://` custom namespace, a path segment or fragment token equal to a product or repository name or abbreviation, and a versioned namespace. It checks the changed files of a change.

## Wording

Spec prose follows the MEDULLA-STE-Lite standard in [ste.md](ste.md):

- Keep each sentence to 20 words or fewer.
- Use the active voice with a named actor.
- Use `must`, `should`, or `may` as the only modals.
- State a measured value, not a fuzzy quantity.
- Use one term per concept.

New and changed spec text must pass `ste-staged`. A repository opts in by adding `specs` to `[tool.pipelines_hooks.ste].paths`.

## Spec readiness

A spec is READY when it is thick: no assumption, gap or contradiction is left for the implementer. Every spec follows one formula, in this order, and `spec-standard` checks the structure of each step (PIPE-READINESS). The skeleton for `research.md` is `templates/spec/research.md`.

1. **Grounding.** Before any row is written, `research.md` `## Grounding` lists every caller, entry point, data store, contract, existing row and cross-repository row the change touches. Each entry carries a `file:line` or a row ID. Find the other repositories' rows with `pipelines-hook spec-id-index`. Gate `READY-GROUNDING-CITE`.
2. **Row shape.** Each non-rollup row holds `Trigger: When|While|If ...`, `Outcome:` (one sentence, one observable outcome), `Refuses:` (codes from the one taxonomy as upper-case words joined by underscores, a one-word code like `UNAVAILABLE` included, or `Refuses: none.`), the bound test as `path::name`, and `Depends:`. Gates `READY-ROW-TRIGGER`, `READY-ROW-OUTCOME`, `READY-ROW-REFUSES`, `READY-DEPENDS`.
3. **Failure-mode matrix.** `test-spec.md` holds `## Failure modes`, one table line per non-rollup row, with the columns `Row`, `Invalid input`, `Missing dependency`, `Concurrency or race`, `Partial failure`, `Retry and idempotency`, `Timeout or limit`, `Authz boundary`, `Upgrade, migration, rollback`. A cell is the ID of a covering row of the spec or `n/a: <reason>`; an empty cell is a finding. A row also needs a test-spec entry outside the matrix. Gates `READY-FM-MISSING`, `READY-FM-CELL`, `READY-FM-REF`, `READY-TEST-ENTRY`. There is no per-spec `failure-modes.md`.
4. **Lifecycles.** A row for a lifecycle carries `Lifecycle: <name>`. `data-model.md` then holds `## State machine: <name>` with a `From | Event | To` edge table and the lines `Initial:`, `Terminal:`, `Refusal:` (the typed refusal) and `Illegal pairs:` (every state and event pair the table does not allow). Gate `READY-LIFECYCLE`.
5. **Assumption ledger.** `## Assumptions` lists `- A-n: <statement>. Status: open | resolved-by-fact <citation> | decided D-n. Decision: <text>`. A spec is not READY with an `open` entry. Gates `READY-ASSUMPTION-OPEN`, `READY-ASSUMPTION-SHAPE`.
6. **Gap sweep.** `## Gap sweep` answers `crud`, `consumers`, `config`, `docs`, `observability` (trace events, metrics), `security-privacy`, `performance`, `deploy` and `non-goals`, each with a row ID of the spec or `n/a: <reason>`. Gates `READY-GAP-ITEM`, `READY-GAP-ROW`.
7. **Contradiction sweep.** `## Contradictions` has a line for each scope: `same-repo`, `cross-repo-index` (`pipelines-hook spec-id-index`), `constitution` and `ecosystem-boundaries`; each finding is `C-n ... Resolution: resolved <cite> | decided D-n`. Gates `READY-CONTRA-SCOPE`, `READY-CONTRA-OPEN`.
8. **Alternatives.** `## Alternatives` lists each alternative with `Rejected: <reason>`. Gate `READY-ALT`.
9. **Adversarial review.** A reviewer who is not the author runs the `spec-red-team` skill. `## Review` names `Author:` and `Reviewer:` (different, and not `pending`); each finding is `R-n ... Closed by: <row ID> | decided D-n`. Gates `READY-REVIEW-OPEN`, `READY-REVIEW-REVIEWER`.

The six sections `Grounding`, `Assumptions`, `Gap sweep`, `Contradictions`, `Alternatives` and `Review` must exist and hold a real line (gate `READY-SECTION`). `research.md` therefore exists for every spec. Every `Depends:` ID must resolve, which the Dependencies check already enforces.

*Rollout*: there is no baseline and no suppression. Until 2026-12-15 every readiness finding prints with the `ADV` prefix. From that date a change must make ready every row it adds or edits, every research item (`A-n`, `C-n`, `D-n`, `R-n`) those rows cite and every research item it edits; their findings fail. A row cites only items that `research.md` holds (`READY-RESEARCH-REF`). A new `requirements.md` makes its whole directory ready. An edit to a row's `Depends:` clause reaches the row like any other edit; a row line that only moved does not. A token inside a code span is no citation. Every other finding is debt: it prints with `ADV`, and each run prints `spec-readiness: <repository>: N of M spec(s) non-conforming; debt R row(s) and S spec-level finding(s); ...`. The spec delivery dashboard shows the same debt. `PIPELINES_READINESS_BLOCKING=1` enforces it earlier. *Gate*: `spec-standard`, rows `PIPE-READINESS-R001` to `PIPE-READINESS-R005`.

## The gate

`pipelines-hook spec-standard` checks each spec directory:

| Check | Finding |
|---|---|
| File set | A required file is absent, a forbidden file exists, or an optional artifact has the wrong kind |
| Clarification | `spec.md` or `requirements.md` holds an open `[NEEDS CLARIFICATION: …]` marker |
| Narrative | `spec.md` lacks prioritized stories, Given/When/Then scenarios, Edge Cases or Assumptions, or an `FR-` or `SC-` label names no existing row |
| Task line | A `tasks.md` task does not match the numbered task line or names no existing row |
| Plan | `plan.md` lacks a template section or a Technical Context field |
| Dependencies | A `Depends:` ID names no active row, the rows form a cycle, or a clause holds an `or` alternative or a malformed row-like token. A row with no `Depends:` clause warns until 2027-01-01, then fails |
| Analysis | A row has no task line or no test, a task names no row, a label is orphaned, or a design file holds an open marker |
| Checklist | A `checklists/*.md` file holds an unchecked item |
| Status | A spec file writes a `Status:` line |
| Constitution | The repository has no `.specify/memory/constitution.md` (advisory) |
| Title line | `spec.md` line 1 does not match `# <ID> — <Title>` |
| Spec ID | The ID has a numeric suffix, or an active row ID does not match the row-ID regex or does not start with the ID |
| Names | The directory name or the ID contains a forbidden word |
| Artifact names and placement | A name under `specs/` or `.specify/` is not lower-case kebab-case (allowlist above), a spec directory has a numeric prefix, or a plan, template or constitution sits outside its one place. A path the change does not touch is advisory |
| Optional artifacts | A required optional artifact is absent, or `research.md` exists without unknowns |
| Templates | `.specify/templates/` differs from the vended templates (`spec-templates`) |
| Index | `specs/README.md` does not list the spec |
| Part declaration | `spec.md` holds no `Part:` line, more than one, a malformed id, an id whose first segment is not the repository's own top-level part, or two specs label one part id differently (Delivery relationships). A spec directory the change does not touch is advisory |
| Contract coverage | A touched spec's row cites another repository's row and no contract names the pair |
| Connector overlap check | A connector repository's `CONN-` spec `spec.md` holds no `## Overlap check` section; the finding is blocking when the change touches the spec directory and advisory for an untouched one |
| Readiness | A row the change adds or edits, or a research item it edits or such a row cites, lacks a thick-spec element: a failure-mode matrix line, a test-spec entry, the row shape, a state machine, a held research item or a closed item (hook IDs `READY-*`; staged until 2026-12-15, then blocking for what the change reaches; the rest is printed debt) |
| Third-party names | Authored `specs/**/*.md` text names a product or project on the denylist in `pipelines_hooks/specs/third_party_names.toml` |

The clarification, file-set, title, ID, name, index and third-party checks always fail on a finding. The narrative, task-line, plan, analysis, checklist, status and part-declaration checks fail for a file the change touches, that is a staged file or a file that differs from the base revision, and are advisory for every other file. An advisory finding prints with the prefix `ADV` and does not change the exit code. An older spec is rewritten when it is next extended.

The gate exits 0 when clean, 1 on a finding, and 2 when it cannot run. It has no baseline and no suppression.

The third-party name check ignores inline code, fenced code, URLs, link targets, spec IDs and recorded `evidence/` files. A lowercase identifier, such as a connector ID, is not a product name. The `[allow]` table in the same file lists the target system that a connector repository may name.

## Delivery relationships and implementation mapping

Every core repository and connector uses the shared spec-delivery generator.
The generator reads declarations from `spec.md` and `plan.md` outside fenced examples.
These source files survive status regeneration. Do not hand-edit generated status fields.

```markdown
Component: Gateway
Part: gateway.door — Door and admission
Depends-on: LOCAL-SPEC-R001, [Remote host](https://github.com/OWNER/REPO/blob/REV/specs/host/spec.md)
Extends: [Base spec](../base/spec.md)
References: [Related spec](../related/spec.md)
Code: ../../src/gateway.py:42 ../../tests/test_gateway.py
```

- `Depends-on` declares a prerequisite. Local spec or requirement IDs resolve to their owning spec.
- Cross-repository targets must supply a public GitHub source link. Prefer an immutable revision.
- `Extends` and `References` do not imply prerequisite order. An ordinary spec link is a reference.
- Shared files, prose mentions, and `Unblocks` statements never create prerequisite edges.
- `Code` names source files. Relative paths resolve beside the declaration, then from the repository root.
- Existing source citations also provide file mappings. The view separates implementation, test, and documentation paths.
- A file link proves neither coverage nor delivery. Missing paths stay unresolved; external paths stay unverified.
- `Component` groups specs within their repository. Missing component metadata produces an `Unassigned` group.
- `Part: <dotted id>`, optionally followed by ` — <label>`, declares where the spec places itself on the Canopy architecture page. Each `specs/<family>/spec.md` holds exactly one `Part:` line in the declaration block beside `Component:`. The first segment is the repository's own top-level part id from `scripts/architecture_explorer/registry.json`; later segments name child parts, for example `Part: city.game.space — Space and planets`. A repository owns its own child parts: the Canopy build creates each repository's child parts from the union of its specs' `Part:` ids, and a repository never declares a part inside another repository's tree. The spec-standard gate in the owning repository reports `PART_MISSING` (no `Part:` line), `PART_MALFORMED` (the id is not dotted lowercase segments, or more than one `Part:` line), `PART_OUTSIDE_REPO` (the first segment is not the repository's own top-level part) and `PART_LABEL_CONFLICT` (two specs give one part id different labels). The build never refuses for placement: an undeclared or outside family places on its repository's top-level part and is listed under that part's `Unplaced` heading with its gate code.
- Missing declarations mean unknown dependencies or unmapped code. They never establish completeness.

The shared page must show every spec, including isolated specs, through repository and component groups.
The page replaces the Concepts column with Code references. The concept corpus remains a separate documentation surface.
The architecture view uses accessible package diagrams and exports escaped Mermaid source with labelled dependency edges.
Existing Mermaid diagrams in `plan.md` remain available as source. Absence of a plan diagram stays visible.
Relationships and code mappings must not change delivery states, recorded history, or timelines.


References declarations accept explicit links, canonical spec or requirement identifiers, and relative file paths. Other prose remains unparsed source evidence; its words do not become relationship targets. Unknown canonical identifiers remain unresolved references.

## Implementation-ready rows

A row is implementation-ready when a writer can deliver it without a design decision. Authors follow these rules; the stages that deliver rows are in the [bulk delivery standard](bulk-delivery.md).

- `Depends:` lists every prerequisite row, or says `none`, including rows of other specs and of other repositories. Inline prose citations do not count.
- No row leaves a design choice open. It names the storage home (table, key and value type), the wire fields (name, type, bounds), the refusal codes, the served method that owns the behaviour, the generated files, and the knob home.
- A row's chain respects crate layering and never implies a dependency cycle.
- Paths cited in Verification and Shape exist, or are marked planned at the exact post-layout path, and do not contradict each other.
- A performance cap names the gate that enforces it, and that gate supports the metric (p50 or p99).
- A row verified by another row's test names that test's `path::name` and binds to it.

## Priority from competency questions

A competency question is an ordinary spec row whose ID starts with `MEDULLA-CQ-`. No registry, goal type, or `Serves:` field exists. A row serves a competency question when that question row reaches it through `Depends:` edges, including edges across repositories. List prerequisites in the requirement cell:

```markdown
| `X-R001` | **Title.** Text. Depends: MEDULLA-FOO-R004, SCION-BAR-R002. | Verification |
```

The organization architecture page computes `priority` for each open row. No `status.json` carries it and a person never edits it.

```text
priority = (10 x competency-question rows that transitively depend on the row
            + 2 x open rows it transitively unblocks) x 0.5 if non-functional
```

- An open row is `SPECIFIED`. A `LANDED`, `VERIFIED`, or `RETIRED` row is done and has no `priority`.
- A row in a spec whose ID holds `GATES`, `PAGES`, `DOCS`, `HYGIENE`, or `STANDARD` is non-functional.
- The page also lists `frontier` (open leaf rows whose prerequisites are all done) and `unserved` (open functional leaf rows that no competency question reaches).
- Only the page sees every repository, so cross-repository `Depends-on` edges count. It labels the unserved rows "No CQ dependency path". This means no CQ reaches the row through CQ → Depends-on → requirement edges, not that architecture placement or implementation links are missing.
- A release bundle is a group of open rows joined by cross-repository `Depends-on` edges. The page derives it and nobody declares it. Its steps follow the release train: medulla, agent-connector-sdk, agent-utilities, arbora, the front ends, then connectors. Its priority is the maximum row priority.

## When a caller chain counts

A delivered leaf row with a `Caller chain:` is checked when its status is computed (PIPE-CONNSPEC-R001.7). Write each step as one code reference, optionally with its file: `name` (`path`), joined by `->`. A broken chain leaves the row SPECIFIED, and `spec-status` names the step. The step is printed only: status documents and pages carry the state, and a CI log lists the row alone.

- a named function exists and nothing calls it outside tests;
- no entry point loads a named TypeScript module;
- a table composes handler names for a named operation and no function has that name;
- the chain says that no production caller exists.

Chain text out of date is listed and counted, and keeps the state: a named path or function is not in the tree, or the tree contradicts the statement that no caller exists. Correct the text in the next change to the row.

What the tree can not decide is reported as not provable and keeps its state. A public method of a published client that sends a declared operation counts as called. Another exported name of a published package without a caller inside is decided in the importing repositories, which the page build checks out; when one can not be fetched the build fails and names it. `spec-status` fetches nothing by itself: such a name is not provable there unless `--importers` fetches them or `--consumer PATH` or `PIPELINES_SPEC_CONSUMERS` names checkouts. A row without a chain is counted and keeps the general rule.

## Removing code

A push that deletes a product source file that another file or a test named, without moving it, names a row for it (PIPE-CONNSPEC-R001.6). The row writes the file, or a directory above it ending in `/`, in backticks and says `Behaviour now: <repository> <row id>`, `Behaviour now: served nowhere` or `Behaviour now: ended on purpose: <what holds instead>`. A row that says served nowhere is sent back by `Spec-Reopen`. Ended on purpose is for behaviour that nobody gets back, such as the reading of an old store: the row says what a person gets instead, such as a named refusal, and counts only when a test of exactly that is bound to the row. A built row never leaves `requirements.md`.

## Sending a delivered row back to SPECIFIED

A row is never deleted because its work turned out to be missing. When no served way reaches the code of a delivered row,
rewrite the row so that it can be built without a question, remove the test markers that claim it, and declare it:

```text
Spec: none (the behaviour is served by nothing)
Spec-Reopen: DEMO-R001, DEMO-R002
Spec-Reopen-Reason: No operation, tool, page or command calls the code of these rows.
```

The declaration cancels every landing of these IDs up to its own commit, also those of the legacy list.
A later commit that names the ID in `Spec:` lands it again. Reverting the declaration restores the earlier state.
The reason needs at least 20 characters. Every ID must be a requirement row, and no test may still claim it.
Use the section below instead when the behaviour is served and only its test proves too little.

## Withdrawing invalid verification evidence

Keep the owning IDs in `Spec:` trailers when correcting invalid acceptance evidence.
Add these trailers to a commit in the correction PR:

```text
Spec: DEMO-R001
Spec-Withdraw: DEMO-R001
Spec-Withdrawal-Reason: Refusal tests do not prove the required successful query.
```

The reason must contain at least 20 characters. Repeat it exactly in the owning `plan.md`, with each withdrawn ID.
The declaration applies to the entire PR range from its merge base.
It may follow earlier correction commits; history need not be rewritten.
Every withdrawn ID must be known, remain in a `Spec:` trailer, and lose an existing Rust comment binding, unless it was never bound (below).
No acceptance binding for that ID may remain in the current tree.

Allowed changes are deliberately narrow:

- Remove standalone Rust `// spec: ID` comments, or replace them with the canonical comment below.
- Add text to owning `plan.md` files without deleting existing text.
- Reopen owning task checkboxes for the declared IDs.

```rust
// Partial refusal coverage for DEMO-R001; successful-operation acceptance remains open.
```

Requirements, executable code, other comments, file modes, filenames, build configuration and workflows must remain unchanged.
Markers inside strings or block comments cannot qualify as a source withdrawal.
Missing reasons, unknown IDs, absent old bindings, retained bindings, and mixed feature changes fail closed.
Unsupported binding languages remain subject to the ordinary rule.
Other named IDs still need bound tests. The independent canonical status gate remains mandatory.
This mechanism withdraws verification evidence; it does not waive acceptance requirements or prove implementation completion.

### Withdrawing an ID that was never bound

Sometimes a range delivers under `Spec: ID`, but the change that would prove the ID was reverted before landing.
The ID then has no binding to remove. Withdraw it in one commit of its own, with the same three trailers:

```text
Spec: DEMO-R002
Spec-Withdraw: DEMO-R002
Spec-Withdrawal-Reason: The proving change was reverted from the batch; acceptance stays open.
```

The never-bound form applies only when every one of these holds:

- No binding (`mark.spec("ID")`, `// spec: ID` or `# spec: ID`) names the ID at the merge base or at HEAD.
- The owning `plan.md` at HEAD contains the ID and the exact reason text.
- The owning `tasks.md` at HEAD has a task line for the ID, and every such line is unchecked (`- [ ]`).
- The declaring commit, compared with its parent, changes only files in the owning spec directory.
  It may add lines to `plan.md`, uncheck the ID's task lines in `tasks.md`, and change `status.json`.
  Any other path fails, including any `.rs` file. Files must already exist, and modes must stay the same.

Only the declaring commit is restricted. Earlier commits in the range may change code, and every other named ID still needs a bound test.
An ID bound at the merge base always follows the removal rules above for the whole range.
