# PIPE-PAGES — Ecosystem Pages

Part: pipelines.pages — Ecosystem pages

## Purpose and user stories

A visitor opens any ecosystem repository's address and lands on its page in the front site. A maintainer gets that without writing Pages configuration of their own. The generated reference pages and Canopy come from the same registries as the specs.

## User Scenarios & Testing

### User Story 1 - Old addresses lead to the front site (Priority: P1)

A visitor follows a repository's old Pages address and lands on that repository's page in the front site.

**Given** a repository that calls the shared Pages workflow, **When** the workflow runs, **Then** its site holds only redirects to the hub page, to Canopy and to each documentation page.

### User Story 2 - A caller passes only what the workflow declares (Priority: P1)

A maintainer calls the shared Pages workflow with the one input it declares.

**Given** a caller that passes an input the workflow no longer declares, **When** the contract test runs, **Then** it names the input.

### Edge Cases

- A repository missing from the registry fails with `REPOSITORY_NOT_LISTED`.
- A repository with both documentation folders forwards the pages of each.
- A duplicate consumer identity, a mutable revision or an absent revision fails before any comparison.
- An untracked local overlay or a dirty fetched tree fails even when tracked assets match.
- A changed commit with identical assets still marks the earlier receipt historical.
- An escaped symlink or a missing content source fails closed.

## Requirements

- **FR-6 — Benchmarks from receipts.** The Pages build renders one benchmarks page from the release's benchmark receipts; every number links its receipt with its dataset, hardware class, date and comparison arm, and a case with no receipt reads `not run`. Rows: PIPE-PAGES-R105, PIPE-PAGES-R105.1.
- **FR-7 — Connector coverage.** The Pages build renders the connector coverage report, with each connector listed once with its class, verdict and failing element names. Rows: PIPE-PAGES-R105.2.
- **FR-8 — Case studies carry a reproduction receipt.** A published case study without a receipt, with a number that differs from its receipt, with a missing section or with an empty Limits section fails the build. Rows: PIPE-PAGES-R126.
- **FR-9 — Time to first useful agent.** A weekly run of the cold-start eval publishes the wall clock, steps and errors to the first answered grounded question as a receipt, and fails on a missed target or a regression of more than 25 percent. Rows: PIPE-PAGES-R127.

## Success Criteria

- **SC-004 — Generated pages match registries.** Every generated reference page equals the render of its registry in check mode. Rows: PIPE-PAGES-R005, PIPE-PAGES-R010.
- **SC-005 — Every number has a receipt.** A 12-receipt fixture renders 12 numbers with 0 broken links, removing one receipt removes its number and the build passes, and the build takes at most 30 seconds. Rows: PIPE-PAGES-R105.1.
- **SC-006 — Case studies are reproducible.** The gate fails the fixtures with no receipt, a mismatched number and an empty Limits section, and passes the positive fixture. Rows: PIPE-PAGES-R126.
- **SC-007 — The first-agent time is a receipt.** Five runs record a median wall clock of at most 600 seconds, at most 15 steps and 0 errors, and a regression of more than 25 percent fails the weekly run. Rows: PIPE-PAGES-R127.

## Assumptions

- The front site renders each repository's README and documentation from its release tag.
- Canopy and the generated reference pages are built from the registries in this repository.

## Acceptance scenarios

1. A connector and a project each get redirects to the matching hub page.
2. An old documentation address forwards to its section on the hub page.
3. A repository's delivery address forwards to its view in Canopy.

## Traceability

1. Six valid consumers at immutable commits yield six exact-ref results; repeated runs yield identical verification fields.
2. One stale/modified asset, changed commit, or untracked overlay produces a nonzero result naming the consumer and asset, with no current-pass receipt.
3. A newly declared consumer is included without editing a hard-coded repository tuple.
4. A fetch failure or missing public artifact is explicitly unverified rather than successful.
5. A build over 12 benchmark receipts renders 12 numbers each linking its receipt; with one receipt removed its case reads `not run` and the build passes (PIPE-PAGES-R105.1).
6. A case study with no receipt or with a number that differs from its receipt fails the build, and a study with a non-empty Limits section and matching numbers passes (PIPE-PAGES-R126).

## Interfaces and exclusions

The declaration contains `{repository, revision, content_source, shared_theme_enabled}` and optional site URL. The schema-versioned receipt carries source/comparison digests and no secrets. Runtime deployment manifests, identity routing, and site content belong to their owners. [arbora portable deployment](https://github.com/Knuckles-Team/arbora/tree/main/specs/portable-deployment) owns its runtime contract; [repository-manager](https://github.com/Knuckles-Team/repository-manager/tree/main/specs) owns repository catalog inputs. This spec has sufficient detail without those documents.

## Traceability

| Requirement | Design | Tests | Evidence |
|---|---|---|---|
| FR-6 | [Benchmarks and case studies](plan.md#benchmarks-case-studies-and-first-agent-time) | P-6, N-7 | the generated page and its link report |
| FR-7 | [Benchmarks and case studies](plan.md#benchmarks-case-studies-and-first-agent-time) | P-7 | the generated coverage page |
| FR-8 | [Benchmarks and case studies](plan.md#benchmarks-case-studies-and-first-agent-time) | P-8, N-8 | gate findings per fixture |
| FR-9 | [Benchmarks and case studies](plan.md#benchmarks-case-studies-and-first-agent-time) | P-9, N-9 | the weekly receipt |

## Open decision

Select the public declaration location and approver for new consumers before activation. Both choices must preserve immutable revisions and source provenance. Source implementation alone does not establish Pages release acceptance.

Requirement IDs are defined in [requirements.md](requirements.md); delivery state per ID is in `status.json`.
