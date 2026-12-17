# PIPE-RELEASE — Data model

## Types

| Type | Fields | Owner and location |
|---|---|---|
| `CandidateRecord` | `schema` (2), `candidate_id`, `commit`, `state`, `manifest_digest`, `required_platforms`, `evidence_digest`, `sign_off` (signer, evidence digest), `history` | pipelines, `pipelines_hooks/release/candidate_machine.py` (planned). One JSON document per candidate. |
| `CandidateEvidence` | `schema` (1 or 2), `passed`, `manifest` (name, version, sha256, commit), `image.digest`, `checks`, `legs` (platform, sha256, passed, run) | The cluster smoke run; read by `pipelines_hooks/release/candidate.py`. |

## State machine: release-candidate

Lifecycle: `release-candidate`, rows `PIPE-RELEASE-R035.1` and `PIPE-RELEASE-R035.2`. One transition function, `transition` in `pipelines_hooks/release/candidate_machine.py` (planned), takes the record and an event and returns the next record. Ontology: class `ReleaseCandidateMachine` is a subclass of the core `StateMachine`; each state is an instance of `State`; each edge is a `Transition` fired by a `TransitionEvent` and guarded by a `TransitionGuard`.

| From | Event | To |
|---|---|---|
| BUILT | start_smoke | SMOKING |
| SMOKING | record_evidence_pass | EVIDENCED |
| SMOKING | record_evidence_fail | FAILED |
| EVIDENCED | sign_off | SIGNED_OFF |
| SIGNED_OFF | begin_publish | PUBLISHING |
| PUBLISHING | confirm_published | PUBLISHED |
| PUBLISHING | interrupt | SIGNED_OFF |
| BUILT | withdraw | WITHDRAWN |
| SMOKING | withdraw | WITHDRAWN |
| EVIDENCED | withdraw | WITHDRAWN |
| SIGNED_OFF | withdraw | WITHDRAWN |
| BUILT | supersede | SUPERSEDED |
| SMOKING | supersede | SUPERSEDED |
| EVIDENCED | supersede | SUPERSEDED |
| SIGNED_OFF | supersede | SUPERSEDED |

Initial: BUILT.
Terminal: PUBLISHED, FAILED, WITHDRAWN, SUPERSEDED.
Refusal: `ILLEGAL_TRANSITION` for an illegal pair; the guard codes of R035.1 for a guarded edge whose guard fails. A refusal keeps the state.
Illegal pairs: every pair of state and event the table does not list. Terminal states take no event. PUBLISHING takes only confirm_published and interrupt; it refuses withdraw and supersede so that an upload in progress is never abandoned half done. EVIDENCED takes no start_smoke, so evidence is recorded once.
