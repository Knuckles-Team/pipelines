# Shared validation test contract

`tests/hooks/test_validation.py` exercises real subprocesses and disposable Git
repositories. Fixtures cover clean and bad input, unavailable prerequisites,
advisory findings, duplicate declarations, passive Git events, and bounded
execution. `tests/hooks/test_validation_acceptance.py` preserves the old Meristem
gitignore acceptance against the existing shared checker.

Tests use local source and installed dependencies. They do not install tools,
contact a remote, or claim that the historical Meristem pull trigger was reproduced.
Report executed tests separately from ordinary hooks and CI.

`tests/hooks/test_validation_lifecycle.py` runs both hook registrations through
installed pre-commit without provisioning an environment. It checks advisory
fail, unavailable, and timeout output, and sends real signals to a runner with
a worker and child to verify cleanup and negative signal return codes.

R002 uses `tests/hooks/test_privacy_provenance.py` for CLI and classifier regressions.
Product references pass only for Git-display-name-only candidates.
Attribution, independent strict sources, same-line leaks and prohibited catalog matches fail.
Existing privacy tests retain missing and malformed catalog refusal coverage.

R001.10 to R001.12.1 use `tests/hooks/test_connector_security_scaffold.py` with disposable Git
repositories: the fuzz and workflow checks write evidence that meets the contract thresholds,
each risky workflow pattern is a finding, the contract takes license additions from `pyproject.toml`
and refuses unknown keys, committed legacy files are findings, and API-to-MCP parity covers
decorated tools, prefixed tools, catalog dispatch, the baseline and the skip case.

| ID | Requirement | Test and expected result |
|---|---|---|
| T-001 | FR-001 | PIPE-VALIDATION-R001.1 to R001.5: a strict policy loads, a passive event does nothing, required failures block, deadlines end the process group and the report matches the summary. |
| T-002 | FR-002 | PIPE-VALIDATION-R001.6: all 16 Meristem ignore patterns stay required in disposable repositories. |
| T-003 | FR-003 | PIPE-VALIDATION-R001.7 to R001.12: a committed copy of a central file is a finding, and the shared checks run as members of the connector standard. |
| T-004 | FR-004 | PIPE-VALIDATION-R002: a display-name-only candidate passes outside attribution and fails inside it. |
| T-005 | FR-005 | PIPE-VALIDATION-R003: the CI standard states the three modes, the tree-SHA-keyed store, the never-under-select escalation and the measured, shardable full suite. |

## Row test entries

- `PIPE-VALIDATION-R003`: `tests/test_validation_cycle_standard.py::test_ci_standard_states_the_validation_cycle_rule` reads the "Validation cycle" section of `reference/ci-standard.md` and asserts it states the three modes (`targeted`, `affected`, `full`), the tree-SHA-keyed results store, the archived-per-SHA test build, the reverse-dependency and recorded-map selection, the escalation of every unmappable change to full, and the measured, memory-sized, deterministically sharded full suite. `tests/test_validation_cycle_standard.py::test_the_row_binds_this_test` asserts the row's acceptance names that test.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-VALIDATION-R003` | n/a: the row states a written rule; its bound test reads one committed file and asserts its text, and a malformed or missing section fails the assertion. | n/a: the bound test reads one tracked reference file; it installs nothing and contacts no remote. | n/a: the bound test reads a static file in one process; no store, worker or process group is involved. | n/a: the assertion is one pass/fail verdict over the whole section; no partial state exists. | n/a: reading a file is repeatable; a rerun returns the same verdict. | n/a: no command is spawned; the read is bounded by the repository's own file size. | n/a: no principal, token or write path; the test reads a public reference file. | n/a: the row is text; reverting the commit reverts the rule and the test with it. |
