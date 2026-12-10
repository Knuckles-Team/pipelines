# PIPE-READINESS — Spec readiness

Owner: pipelines. Cross-repo IDs: none.
Public provenance: the [spec standard](../../reference/spec-standard.md) section "Spec readiness".

## Delivery mapping

Component: Spec standard
Part: pipelines.gates.valid — Shared validation

Code: ../../pipelines_hooks/specs/readiness.py ../../pipelines_hooks/specs/standard.py ../../pipelines_hooks/specs/narrative.py ../../scripts/spec_dashboard_render.py

## User Scenarios & Testing

### User Story 1 - An author writes a thick spec by formula (Priority: P1)

An author of any repository follows one fixed formula: ground the change, shape every row, fill the failure-mode matrix, name every lifecycle, close every assumption, sweep gaps and contradictions, record alternatives, and take an independent review. The author wants the gate to say exactly which element is missing, so that a spec reaches READY with no assumption, gap or contradiction left.

**Acceptance Scenarios**:

1. **Given** a spec with all six research sections, a full matrix and rows of the readiness shape, **When** `pipelines-hook spec-standard` runs, **Then** it prints no `READY-` finding for that spec.
2. **Given** a spec whose `research.md` has an open assumption, **When** the gate runs, **Then** it prints `READY-ASSUMPTION-OPEN` naming the spec and the `A-n` entry.

### User Story 2 - A maintainer sees the debt and every edited row must conform (Priority: P1)

A maintainer wants every repository to print its readiness debt, and wants every row a change adds or edits to be fully ready, so that debt is exposed, shrinks with each edit and never grows.

**Acceptance Scenarios**:

1. **Given** a repository with ten spec directories of which four do not conform, **When** the gate runs, **Then** it prints `4 of 10 spec(s) non-conforming` with the debt row count and the debt spec-level count.
2. **Given** a change that edits one row of a non-conforming spec after the blocking date, **When** the gate runs, **Then** the findings of that row and of the research items it cites fail, and every other finding prints with `ADV` as debt.
3. **Given** the pages workflow of a repository, **When** it builds the spec delivery dashboard, **Then** the title block shows the readiness debt.

### Edge Cases

- A rollup parent row is exempt from the row shape and the matrix; its children carry them.
- A retired row is exempt from every readiness check.
- A spec directory with no `research.md` fails `READY-SECTION` once per missing section and never raises.
- A matrix cell citing a row that is not an active row of the spec fails `READY-FM-REF`; a row of another repository is cited through `Depends:` and the cross-repository index, not in the matrix.

## Requirements

- **FR-001**: The six research sections exist, are non-empty and are structurally valid. Rows: `PIPE-READINESS-R001.1`, `PIPE-READINESS-R001.2`, `PIPE-READINESS-R001.3`, `PIPE-READINESS-R001.4`, `PIPE-READINESS-R001.5`, `PIPE-READINESS-R001.6`, `PIPE-READINESS-R001.7`.
- **FR-002**: Every row has a matrix line, a test-spec entry, the readiness shape, a `Depends:` clause and, for a lifecycle, a state machine. Rows: `PIPE-READINESS-R001.8`, `PIPE-READINESS-R001.9`, `PIPE-READINESS-R001.10`, `PIPE-READINESS-R001.11`, `PIPE-READINESS-R001.12`.
- **FR-003**: Rollout is staged and then blocking for the rows and research items a change reaches, with no baseline. A row cites only research items that exist. Rows: `PIPE-READINESS-R002`, `PIPE-READINESS-R001.13`.
- **FR-004**: The skeleton for `research.md` is published. Rows: `PIPE-READINESS-R003`.
- **FR-005**: Every run prints the readiness debt, and the delivery dashboard shows it. Rows: `PIPE-READINESS-R004`, `PIPE-READINESS-R005`.
- **FR-006**: One generator writes spec headers, rows and rollups, and a failing finding names its fix. Rows: `PIPE-READINESS-R006`.

## Success Criteria

- **SC-001**: The conforming fixture is clean and each single defect yields exactly one named finding. Rows: `PIPE-READINESS-R001.1`.
- **SC-002**: The per-repository debt prints on every run and on the dashboard. Rows: `PIPE-READINESS-R004`, `PIPE-READINESS-R005`.

## Assumptions

- Every ecosystem repository runs `spec-standard` from pipelines, so a rule here reaches every spec tree.
- The formula's skills live in universal-skills and are specified there (`US-SPECREADY-R001`); this spec owns only the gate and the standard text.

## Why a new spec

Searched `git grep -n "failure mode\|assumption ledger\|readiness" -- specs` in this repository: no spec owns thick-spec readiness. The `gates` spec holds the narrative, task-line and complete-rows rows (`PIPE-GATES-R045`), which stay as they are; readiness is a new capability that spans every artifact of a spec. The `connector-spec-delivery` spec owns rollout to connectors, not the content of a spec.

## Scope and interfaces

The gate is a member of `spec-standard`; it adds no hook and no command. Skills are out of scope here (universal-skills).
