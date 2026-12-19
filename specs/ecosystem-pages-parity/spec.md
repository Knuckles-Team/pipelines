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

## Assumptions

- The front site renders each repository's README and documentation from its release tag.
- Canopy and the generated reference pages are built from the registries in this repository.

## Acceptance scenarios

1. A connector and a project each get redirects to the matching hub page.
2. An old documentation address forwards to its section on the hub page.
3. A repository's delivery address forwards to its view in Canopy.

## Traceability

Requirement IDs are defined in [requirements.md](requirements.md); delivery state per ID is in `status.json`.
