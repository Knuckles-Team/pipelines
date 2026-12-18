# PIPE-CONNSPEC — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan serves the rows of `PIPE-CONNSPEC` in requirements.md. It keeps the earlier design record under Phase 1. The north star and the delivery phase of the spec close the plan.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: Named per row in requirements.md.
- **Storage**: N/A. The hooks read files and git history.
- **Testing**: pytest. Each row names the test and the proof level that it needs.
- **Target Platform**: Linux CI runners and developer machines
- **Project Type**: Library, command-line hooks and reusable CI workflows
- **Performance Goals**: N/A. A row states its own budget when it has one.
- **Constraints**: Public files stay neutral and portable. A row states any further limit.
- **Scale/Scope**: The rows of requirements.md.

## Constitution Check

- **I. One owner per concept**: No departure is recorded in this plan; the rows carry the proof.
- **II. Extend before you create**: No departure is recorded in this plan; the rows carry the proof.
- **III. Specs describe the current state only**: No departure is recorded in this plan; the rows carry the proof.
- **IV. Requirements are neutral and controlled**: No departure is recorded in this plan; the rows carry the proof.
- **V. Hard cutover, no legacy path**: No departure is recorded in this plan; the rows carry the proof.
- **VI. Names carry no version suffix**: No departure is recorded in this plan; the rows carry the proof.
- **VII. One engine, no second database, no sync**: No departure is recorded in this plan; the rows carry the proof.
- **VIII. Ask the graph, not a bespoke operation**: No departure is recorded in this plan; the rows carry the proof.
- **IX. Connectors depend on the SDK and are called through arbora**: No departure is recorded in this plan; the rows carry the proof.
- **X. Every ontology class rolls up to the core**: No departure is recorded in this plan; the rows carry the proof.
- **XI. Code stays small, simple and unduplicated**: No departure is recorded in this plan; the rows carry the proof.
- **XII. No ratchets and no suppressions**: No departure is recorded in this plan; the rows carry the proof.
- **XIII. Zero flakes**: No departure is recorded in this plan; the rows carry the proof.
- **XIV. Compile first, then review**: No departure is recorded in this plan; the rows carry the proof.
- **XV. Python 3.14 standard, 3.12 floor**: No departure is recorded in this plan; the rows carry the proof.
- **XVI. Install and deploy only from published releases**: No departure is recorded in this plan; the rows carry the proof.
- **XVII. Publish the gate's tool before the gate**: No departure is recorded in this plan; the rows carry the proof.
- **XVIII. Landed means reachable**: No departure is recorded in this plan; the rows carry the proof.
- **XIX. A tag push publishes, with no manual approval**: No departure is recorded in this plan; the rows carry the proof.
- **XX. Secrets are never traced or logged**: No departure is recorded in this plan; the rows carry the proof.
- **XXI. Public files stay portable and neutral**: No departure is recorded in this plan; the rows carry the proof.

## Project Structure

```text
specs/connector-spec-delivery/        existing: spec.md, plan.md, requirements.md, tasks.md, test-spec.md, research.md
```

Code paths are named per row in requirements.md. This plan adds no path of its own.

## Phase 0: Research

No open unknowns. The grounding citations and the digest provenance of the formal pin live in `research.md`; every assumption is closed there (no `open` entry).

## Phase 1: Design

### Approach

Each connector copies the reference callers named in PIPE-CONNSPEC-R004 and the hook configuration used in this repository. Nothing new is built here. Adoption is tracked per connector through the four child requirements, and the generated status rolls each connector up from its children.

### Order

Land the specs tree and hooks first, then the Pages caller, then the skill section, so each connector's dashboard shows real states from its first publish.

### Design answers

- **Owner:** `pipelines_hooks/specs/` owns the spec hooks; the evidence withdrawal lives in `withdrawal.py`, with Git reads in `withdrawal_git.py` and Rust comment parsing in `withdrawal_source.py`.
- **Cohesion:** each spec hook reads Git and spec files and decides one gate; withdrawal rules stay in the withdrawal modules and are called only from `trailers.py`.
- **Dependency direction:** `trailers.py` depends on `withdrawal.py`, which depends on `withdrawal_git.py`, `withdrawal_source.py`, `narrative.py` and `core/gitenv.py`; nothing in `core/` depends on the spec hooks.
- **Interface depth:** none new. `withdrawals` gains a `bound_at` callable, and `changes` gains a head revision; both are called from existing sites.
- **Special cases:** an ID never bound at the merge base or HEAD is checked per declaring commit; an ID bound at the merge base keeps the whole-range removal rule.
- **State:** none stored. Status stays generated, and every decision is recomputed from Git history and the tree.
- **Environment:** Git runs with ambient `GIT_*` variables removed, so a hook reads the repository Git resolved; a missing base fails closed.

### Landing attribution compatibility

The generator uses Git trailer parsing in the existing single history scan, with historical Spec subjects, ranges and shorthand retained. Existing merged_head and landed_in receipts remain supported: they do not preserve enough provenance to distinguish valid migrations from old parser mistakes. Correct known false receipts through targeted review rather than global invalidation.

### Amendment: retired identities (2026-10-11)

PIPE-CONNSPEC-R006 reconciles ownership moves with permanent requirement IDs. Reuse the status generator retirement parser in the standard gate. Preserve the old row as RETIRED and name its replacement; active rows still obey prefix checks. This does not repair or retire existing rows automatically.

### Repository ownership

Resolve the repository slug offline from origin, or a sole configured remote when origin is absent. This authoritative identity overrides stale generated ownership. If remote identity cannot be established, keep the prior owner, with checkout basename only as a final fallback. Keep legacy landing validation independent of identity correction.

### Amendment: CI prose comparison (2026-10-11)

PIPE-CONNSPEC-R007 closes the clean-index gap in hosted `ste-staged` runs. Reuse sanitized Git access, commit resolution, and bounded event JSON loading. Resolve explicit refs first, then GitHub event bases, then pre-commit refs outside GitHub Actions. New-ref pushes and manual runs check the last commit with full history. Never guess when a requested base is absent. Preserve local staged-index checks and per-file `(code, message)` debt subtraction.

### Generated identity

The generator reuses `standard.check_title` for canonical spec identity. A valid title governs the generated ID. Historical specs without a canonical title retain their fallback; requirement identities and landing receipts are unchanged.

#### 2026-10-16: withdraw invalid verification evidence

PIPE-CONNSPEC-R001 permits a narrow evidence-only correction without losing its Spec IDs.
A Spec-Withdraw trailer names the IDs, and Spec-Withdrawal-Reason records why acceptance evidence is invalid.
The whole PR range must preserve requirements and executable source.
Only actual Rust comment bindings may be removed, with owning plan additions, task reopening and generated status updates.
Every withdrawn ID must lose an existing binding and retain its reason in the owning plan.
Unknown IDs, missing reasons, altered code, requirements, modes, workflow or build configuration fail closed.
Other IDs still require ordinary acceptance bindings. Status remains generated from the corrected evidence.

### Amendment: never-bound evidence withdrawal (2026-11-19)

PIPE-CONNSPEC-R001.2 covers a delivery trailer whose proving change was reverted before landing, so the ID was never bound.
There is no binding to remove, so the whole-range removal rule cannot apply. A merge-train range also carries unrelated code.
The rule therefore checks only the declaring commit against its parent: owning plan additions, task reopening and `status.json`.
The ID must be unbound at the merge base and at HEAD, keep its exact reason in the owning plan, and keep its task unchecked.
IDs bound at the merge base keep the whole-range removal contract. Scoping that path per commit would let other range commits rewrite the bound test.

### Amendment: exact standard-ID renumbering (2026-10-23)

PIPE-CONNSPEC-R011 extends the existing alias loader, not trailer acceptance rules. Parse current requirement rows with the shared parser before accepting an exact standard-ID alias. The source must have no current requirement row, including a retired tombstone; the target must be an active row, not a prose mention or another alias. Reject source or target collisions with retired prefixes. Existing prefix aliases and pre-standard exact aliases retain their one-hop behavior. The ordinary trailer gate still requires a bound target test and refuses unrelated unknown IDs. A renumbering fixture checks the historical range and the current PR range independently, and preserves the original landing receipt under the new ID.

PIPE-CONNSPEC-R012 to R016 add competency-question priority. A competency question is an ordinary `MEDULLA-CQ-` row, so the Depends-on graph already carries the signal. The scorer in `priority.py` is shared by the status generator and the architecture page.

### Amendment: distinguish CQ paths from architecture links (2026-10-25)

PIPE-CONNSPEC-R016 labels the existing unserved filter “No CQ dependency path”.
Its explanation states the direction: CQ → Depends-on → requirement. The label
does not report missing architecture placement or implementation links. Keep
the existing filter, scores, classification, requirement states and evidence.
This wording change adds no dependencies and changes no competency questions.

### Amendment: canonical aggregate-hook mapping (2026-10-26)

The child `.2` verification rows use the phrase "the three spec hooks" for the
canonical spec gate contract. The current connector template publishes the
single `spec` aggregate hook alongside the other aggregate gates. At the
provider source, `pipelines_hooks/cli.py:73` defines that aggregate as
`spec-standard`, `spec-decomposition`, `spec-status`, and `spec-trailers`.
Therefore `spec` is the accepted canonical replacement for the three literal
spec hooks in the connector adoption rows; the validation test must assert this
source mapping before binding a `.2` row. This mapping changes no consumer
configuration or runtime behavior.

## Phase 2: Task approach

tasks.md carries one numbered task line for each active row. Tasks run producer first. A task marked `[P]` may run in parallel with its neighbours.

## Complexity Tracking

none

## Build contract

- Run `pipelines-hook spec` (standard, plan-conformance, decomposition, status, trailers) on every changed spec file.
- Complexity caps: cyclomatic 10 and cognitive 15 per function (`pipelines_hooks/complexity/__init__.py:8-9`). Add no baseline entry and no suppression.
- Run `pytest tests/hooks/test_spec_status.py tests/hooks/test_spec_trailers.py tests/test_spec_standard.py tests/test_connector_consumer_rollout.py` for the hook rows, and the matching `tests/test_connector_consumer_r*.py` file for a connector row.
- Reuse `parse_rows`, `generate` and `test_bindings`; add no second parser, no second status writer and no duplicate implementation.

## Production caller chain

Each row names its entry point and caller chain in its own text, with file and line. The shared entry is the pre-push `spec` group: `main` in `pipelines_hooks/cli.py:151` calls `run_group` (line 121) over `GROUPS["spec"]` (line 84). No obsolete path is deleted by this plan.

## Cross-repo seams

- `PIPE-CONNSPEC-R009.1` reads the arbora `spec.status` operation; the provider row is `MEDULLA-SDLC-R005.3`. Contract: [contracts/engine-state-read.md](contracts/engine-state-read.md).
- `PIPE-CONNSPEC-R201` applies the demotion report that the engine repository's `MEDULLA-CONTRACT-R096` writes. Contract: [contracts/spec-status-demotion.md](contracts/spec-status-demotion.md).

### North star

Deployment comes only from published package releases. Releases ship delivered cross-repository spec bundles.

### Delivery phase

Row `PIPE-CONNSPEC-R001.1` serves P5. It keeps automated dependency updates flowing without weakening the trailer rule.
