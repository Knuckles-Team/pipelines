# PIPE-RELEASE data model

## State machine: publish-token
The upload token of `PIPE-RELEASE-R038.3`. The state and its dates are one entry of the publishing list; the token itself is never in it.
| From | Event | To |
|---|---|---|
| Active | replace | Replaced |
| Active | revoke | Revoked |
| Replaced | revoke | Revoked |
Initial: `Active`, written when the new token has published or passed a test upload.
Terminal: `Revoked`.
Refusal: `PUBLISH_TOKEN_EXPIRED` for a release that finds no `Active` token younger than 90 days.
Illegal pairs: `replace` in `Replaced`; every event in `Revoked`.

## State machine: ReleaseCandidate

States: `built` (first), `smoked`, `signed_off`, `publishing`, `published`, `rejected`. `published` and `rejected` are final.

| Event | From | To | Guard |
| --- | --- | --- | --- |
| `smoke_passed` | `built` | `smoked` | the tested digests are the ones of the set |
| `smoke_failed` | `built` | `rejected` | none |
| `sign_off` | `smoked` | `signed_off` | a person, and a proof for each required platform |
| `reject` | `smoked`, `signed_off` | `rejected` | none |
| `publish` | `signed_off` | `publishing` | none |
| `publish` | `publishing` | `publishing` | a repeat after a stop |
| `all_published` | `publishing` | `published` | every file is at its place |

Every other pair is refused with `CANDIDATE_TRANSITION_REFUSED`.
