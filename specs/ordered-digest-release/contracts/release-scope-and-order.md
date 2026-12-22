# Seam: release scope, order, readiness and notes facts come from the engine

Governing spec: [spec.md](../spec.md).
Provider: medulla MEDULLA-SDLC-R018.10
Provider: medulla MEDULLA-SDLC-R018.11
Provider: medulla MEDULLA-SDLC-R018.12
Provider: medulla MEDULLA-SDLC-R018.13
Provider: medulla MEDULLA-SDLC-R018.14
Provider: arbora ARBORA-OPS-R853.8
Consumer: pipelines PIPE-RELEASE-R036
Consumer: pipelines PIPE-RELEASE-R036.1
Consumer: pipelines PIPE-RELEASE-R036.2
Consumer: pipelines PIPE-RELEASE-R036.3
Consumer: pipelines PIPE-RELEASE-R036.4

## Wire shape

The scripts call the served operation `spec.query` with `{question, subject}`. The questions are `release_scope`, `release_order`, `release_readiness` and `release_notes_facts`. The rows are the engine rows unchanged, as the provider contract `release-scope-and-order.md` states them. The sign-off is proposed with `governed.action.propose` and the kind `release.signoff`.

A scope file `releases/<repository>/<slot>.yml` holds `{repository, slot, version?, rows[], needs_smoke, needs_sign_off, answer_digest, over_size_reason?}`. It names public rows only and holds no status.

The sign-off covers `{release, artifact_digests[], scope_digest, over_size_reason?}`, holds for seven days and is never replaced by a pushed tag.

## Refusal codes

- `SCOPE_ORDER_BROKEN`, `SCOPE_ANSWER_UNAVAILABLE`, `SCOPE_TOO_LARGE`, `SCOPE_CONTENT_REFUSED` and `SCOPE_MISSING` for scope files.
- `RELEASE_NOT_READY` for a release with a missing check.
- `NOTES_TEXT_REFUSED` for a title that breaks the plain-text rules.
- `RELEASE_ORDER_CYCLE` passes through from the engine.

## Authoritative types

- medulla `SpecQuestion` in `crates/medulla-source-types/src/spec_question.rs`.
- `scripts/release_scope.py` for the scope file.

## Test vectors

- `tests/test_release_scope.py::test_a_proposal_places_every_open_row_and_check_refuses_a_double_scope`.
- `tests/test_release_scope_served.py::test_a_scoped_release_goes_from_proposal_to_notes`.
