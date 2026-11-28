# Contract — mcp-first-try-report

Provider: arbora ARBORA-FLEET-R094.4
Provider: arbora ARBORA-FLEET-R094.3
Provider: arbora ARBORA-FLEET-R094.5
Provider: arbora ARBORA-FLEET-R094
Provider: arbora ARBORA-FLEET-R093
Consumer: pipelines PIPE-GATES-R107.1
Consumer: pipelines PIPE-GATES-R107
Consumer: pipelines PIPE-GATES-R107.4
Consumer: pipelines PIPE-GATES-R107.5

## Wire shape

The report is one JSON document, `report.json`, with sorted keys: `schema` (integer), `profile` (name), `suite_digest`, `engine_version`, `state` (one of `queued`, `running`, `scored`, `failed`), `overall` (`{tasks, first_try, rate}`), `families` and `areas` (maps of the same triple), `failures` (counts for each of `wrong_op`, `bad_params_shape`, `missing_param`, `skipped_preview`, `wrong_plan_ref`, `hallucinated_capability`, `refusal_misread`, `budget_exceeded`), `dedicated_tool_candidates` and `regressions`. The gate also reads the recorded transcript directory that the report names by digest.

## Refusal codes

`EVAL_REPORT_MISSING`, `EVAL_PROFILE_MISMATCH`, `EVAL_COVERAGE_INCOMPLETE`, `EVAL_BELOW_THRESHOLD`, `EVAL_REGRESSION` and `EVAL_REPORT_UNREPRODUCIBLE`, each naming the field or family that failed.

## Authoritative types

The report model and its published JSON schema live in the owning repository under `arbora/evals/report.py`, defined by `ARBORA-FLEET-R094.4`.

## Test vectors

`tests/hooks/test_mcp_first_try_gate.py` in this repository holds a passing report, a below-threshold report, a regressed report and a report whose replay differs.
