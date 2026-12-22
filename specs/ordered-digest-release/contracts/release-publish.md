# Seam: one signed-off candidate set, published byte for byte

Provider: pipelines PIPE-RELEASE-R029.7
Consumer: medulla MEDULLA-CONTRACT-R070.13

## Wire shape

The release workflow of a repository writes the candidate set, one directory without subdirectories:

- the wheels and the source archive, and any other file that belongs to the release;
- `candidate.json`: `commit` (40 hexadecimal characters), `version`, `latest` (true when `latest` must follow this version), and optionally `images` and `github_release`;
- `SHA256SUMS`: the SHA-256 and the name of every other file. The SHA-256 of this file is the digest of the set.

`images` holds `image` (the repository), `tag` (the candidate tag), `index` (the digest of the image index) and `platforms` (platform to digest). `github_release` holds `repository` and `tag`; the release exists as a draft.

The smoke test writes `smoke.json`: `passed`, `finished_at`, `checks` (a list of `name`, `passed` and an optional `detail`) and `tested` (a list of `name` and `digest`). A tested name is a file name, a platform such as `linux/amd64`, or `image index`. The commands of the provider turn it into the one evidence file:

1. `pipelines-hook release-publish record --set <dir> --smoke <smoke.json> --out <evidence.json>`
2. `pipelines-hook release-publish sign-off --set <dir> --evidence <evidence.json> --by <name>`
3. `pipelines-hook release-publish run --set <dir> --evidence <evidence.json> [--execute]`

The evidence file holds `schema` (`release-evidence/1`), `candidate_set`, `commit`, `smoke` and `sign_off` (`by`, `at`, `approves`). `approves` is the digest of the set, the commit and the smoke together, so new evidence makes an old sign-off invalid.

## Refusal codes

Before any contact: `CANDIDATE_SET_INVALID`, `EVIDENCE_INVALID`, `EVIDENCE_FOR_OTHER_SET`, `TESTED_OTHER_BYTES`, `SMOKE_FAILED`, `NOT_SIGNED_OFF` and `SIGN_OFF_STALE`. After reading the services and before any change: `INDEX_DIGEST_DIFFERS`, `IMAGE_DIGEST_DIFFERS`, `IMAGE_TAG_TAKEN`, `RELEASE_TAG_DIFFERS` and `RELEASE_NOT_FOUND`. Each exits 1. A missing credential, a service that does not answer and an interrupted step exit 2; the same command repeated continues.

## Authoritative types

`pipelines_hooks/release/publish.py` owns both shapes. A caller reads only the exit code and the printed lines.

## Test vectors

`tests/hooks/test_release_publish.py` runs the three commands against a local index, a local registry and a stand-in for the GitHub API.
