# Shared validation test contract

`tests/hooks/test_validation.py` exercises real subprocesses and disposable Git
repositories. Fixtures cover clean and bad input, unavailable prerequisites,
advisory findings, duplicate declarations, passive Git events, and bounded
execution. `tests/hooks/test_validation_acceptance.py` preserves the old Meristem
gitignore acceptance against the existing shared checker.

Tests use local source and installed dependencies. They do not install tools,
contact a remote, or claim that the historical Meristem pull trigger was reproduced.
Report executed tests separately from ordinary hooks and CI.

`tests/hooks/test_validation_lifecycle.py` proves both hook registrations are wired to the validation entry, then renders the advisory
fail, unavailable and timeout outcomes at that entry — exit zero, the grouped advisory line, the remedy and the report — without a
pre-commit subprocess: pre-commit is not what the advisory contract turns on, and its environment setup is what made the old
subprocess form flaky under load. It also sends real signals to a runner with a worker and child to verify cleanup and negative
signal return codes.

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

## Row test entries

- `PIPE-VALIDATION-R001.10`: `tests/hooks/test_connector_security_scaffold.py::test_fuzz_and_negative_checks_write_the_evidence_the_contract_expects` observes the written evidence.
- `PIPE-VALIDATION-R001.5`: `tests/hooks/test_validation_lifecycle.py::test_advisory_report_is_visible_through_registration_and_cli`: both hook registrations are wired to the validation entry, and advisory fail, unavailable and timeout outcomes each render at that entry — exit zero, the grouped advisory line, the remedy and the versioned report.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-VALIDATION-R001.5` | n/a: the summary is a function of the recorded outcomes; malformed policy is refused by the strict policy row | n/a: the entry needs no external prerequisite beyond the checks it declares | n/a: the summary prints after the run completes | n/a: a failed advisory check never blocks the run; nothing partial lands | n/a: the rendering is deterministic over the report | n/a: the run budget is set by the declared checks | n/a: a repository-local report with no tenant scope | PIPE-VALIDATION-R001.5 (a behaviour change re-renders the summary from the report) |
| `PIPE-VALIDATION-R001.10` | PIPE-VALIDATION-R001.10 | n/a: the contract defaults ship inside the package | n/a: one command writes one evidence file; no shared state | n/a: a failed command exits non-zero, so its evidence is not used | n/a: the same tree gives the same evidence | n/a: a bounded run over the files of the tree; no network | n/a: it reads the checkout and writes the named output only | n/a: no stored data; rollback is reverting the change |
