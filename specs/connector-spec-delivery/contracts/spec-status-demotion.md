# Seam: the demotion report read by the spec status generator

Provider: medulla MEDULLA-CONTRACT-R096
Consumer: pipelines PIPE-CONNSPEC-R203

## Wire shape

After one full green-tree test run the engine repository's `scripts/spec_status_demotion.py` reads the JUnit result files and writes `demotion-report.json`, the JSON object `{"demoted": ["<row id>", ...]}` with the ids sorted and unique. It lists each row that computes VERIFIED and has at least one bound test that failed or was skipped. `pipelines-hook spec-status --demotion-report <file>` reads the report and reports each listed VERIFIED row as LANDED, with the reason `bound_test_not_passing`; with `--refuse-demoted` it exits 1 with `RELEASE_WITH_DEMOTED_ROW: <sorted ids>` when any row was demoted. The demotion is never stored and never tracked.

## Refusal codes

`RELEASE_WITH_DEMOTED_ROW` (exit 1), `DEMOTION_REPORT_INVALID` and `DEMOTION_ROW_UNKNOWN` (exit 2).

## Authoritative types

The report shape is owned by the producer: `{"demoted": [str]}`. The reader and the apply step are `pipelines_hooks/specs/demotion.py` (planned).

## Test vectors

The producer's `tests/test_spec_status_demotion.py` holds the report vectors; the consumer's `tests/hooks/test_spec_status_demotion.py` (planned) reads the same report shape.
