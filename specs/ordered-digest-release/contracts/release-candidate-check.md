# Seam: the release-candidate check run by a publication recovery script

Provider: pipelines PIPE-RELEASE-R029.7
Consumer: medulla MEDULLA-CONTRACT-R070.5

## Wire shape

The caller runs `pipelines-hook release-candidate check --directory <dir> --candidate <evidence.json> --commit <sha>`, with one `--exempt <name>` for each staged file the candidate run did not test (the engine repository's publication step passes `--exempt demotion-report.json`). The check exits 0 and prints one line only when the sha256 of every other staged file is listed in a passing evidence file for that commit. The evidence file is one JSON object with exactly the keys `commit`, `passed` and `files` (a list of `{name, sha256}`). The smoke test of the exact wheels writes it with `pipelines-hook release-candidate record`. The rule is held by the provider and is not copied.

## Refusal codes

`NOT_TESTED_BYTES` (a staged file is not listed with its digest), `WRONG_COMMIT` (the evidence names another commit), `EVIDENCE_FAILED` (the pass flag is false) and `EVIDENCE_UNUSABLE` (the evidence is absent, unparseable or breaks the shape), each with exit 1. An absent, empty or nested staging directory and a missing argument exit 2 with a message and no code. A host without the checker is refused by the caller, which never skips the check.

## Authoritative types

The evidence shape and the check are owned by `pipelines_hooks/release/release_candidate.py` (planned). The caller reads only the exit code and the printed lines.

## Test vectors

`tests/hooks/test_release_candidate.py` (planned) records evidence for one listed and one unlisted file and asserts the refusal of the second. The caller's tests stage the same two files.
