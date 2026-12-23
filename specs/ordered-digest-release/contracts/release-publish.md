# Seam: one signed-off candidate set, published byte for byte

Provider: pipelines PIPE-RELEASE-R029.7
Consumer: medulla MEDULLA-CONTRACT-R070.13

## Wire shape

The release workflow of a repository writes the candidate set, one directory without subdirectories:

- the wheels and the source archive, and any other file that belongs to the release;
- `candidate.json`: `commit` (40 hexadecimal characters), `version`, `latest` (true when `latest` must follow this version), and optionally `images`, `github_release`, `starts`, `symbols` and `follows`;
- `SHA256SUMS`: the SHA-256 and the name of every other file. The SHA-256 of this file is the digest of the set.

`images` holds `image` (the repository), `file` (the archive in the set), `index` (the digest of the image index) and `platforms` (platform to digest). The archive is one OCI image layout as a tar file with the name ending `.oci.tar`. It holds exactly one image index, one manifest for each platform and the blobs that they name. The images reach the registry only through `run --execute`. `github_release` holds `repository` and `tag`; the release exists as a draft. `starts` is the list of start proofs from the native build jobs: `name` (a wheel file or a platform of the image), `digest`, `by` (the job) and `steps`, which is always `start`, `write`, `kill`, `start`, `read`.

Every wheel and every platform of the image needs a proof that it starts, for exactly its digest: a name under `tested` in a passed smoke, or an entry in `starts`. Source archives (`.tar.gz`), symbol files (`.tar.zst`) and metadata (`.json`) hold no program and need none. The programs in the image archive are its platforms. A file of any other kind refuses the set.

`symbols` lists the symbol file of each platform wheel: `name` (the wheel), `file` (the archive in the set, its name ends `.tar.zst` and holds the build-id) and `build_id` (the identity of the native program in the wheel). A platform wheel is every wheel whose name does not end `-any.whl`. One without a symbol file in the set refuses the set with `SYMBOLS_MISSING`. The producer compares the build-id with the program itself. The symbol files reach no package index.

`follows` lists files that are published later for the same version: `name` (a wheel or source archive of this version that is not in the set), `decided` (a date) and `reason`. The later files come as a candidate set of their own, with their own smoke, sign-off and run; that set needs no `images` and no `github_release`.

The smoke test writes `smoke.json`: `passed`, `finished_at`, `checks` (a list of `name`, `passed` and an optional `detail`) and `tested` (a list of `name` and `digest`). A tested name is a file name, a platform such as `linux/amd64`, or `image index`. The commands of the provider turn it into the one evidence file:

1. `pipelines-hook release-publish record --set <dir> --smoke <smoke.json> --out <evidence.json>`, with one `--follows <file>=<date>` for each announced file
2. `pipelines-hook release-publish sign-off --set <dir> --evidence <evidence.json> --by <name>`, with `--note <text>` for the words and the time of an approval that another person gave
3. `pipelines-hook release-publish run --set <dir> --evidence <evidence.json> [--execute]`

The evidence file holds `schema` (`release-evidence/1`), `candidate_set`, `commit`, `smoke`, `sign_off` (`by`, `at`, `approves` and optionally `note`) and, when the set announces files, `follows` (file name to date). `approves` is the digest of the set, the commit, the smoke and `follows` together, so new evidence makes an old sign-off invalid.

## Refusal codes

Before any contact: `CANDIDATE_SET_INVALID`, `SYMBOLS_MISSING`, `EVIDENCE_INVALID`, `EVIDENCE_FOR_OTHER_SET`, `TESTED_OTHER_BYTES`, `SMOKE_FAILED`, `NOT_SIGNED_OFF`, `SIGN_OFF_STALE`, `NOT_STARTED` and `FOLLOWS_NOT_ACCEPTED`. After reading the services and before any change: `INDEX_DIGEST_DIFFERS`, `IMAGE_DIGEST_DIFFERS`, `IMAGE_TAG_TAKEN`, `RELEASE_TAG_DIFFERS` and `RELEASE_NOT_FOUND`. Each exits 1. A missing credential, a service that does not answer and an interrupted step exit 2; the same command repeated continues.

## Authoritative types

`pipelines_hooks/release/publish.py` owns both shapes. A caller reads only the exit code and the printed lines.

## Test vectors

`tests/hooks/test_release_publish.py` runs the three commands against a local index, a local registry and a stand-in for the GitHub API.
