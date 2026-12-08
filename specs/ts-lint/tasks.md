# PIPE-TS-LINT — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. The task number and the row ID are required.
`[P]` marks a task that may run in parallel. `[US1]` names the user story. Order tasks producer first.

- [ ] T001 [US1] PIPE-TS-LINT-R001 Write the "Baseline" section of `reference/ts-lint-preset.md`: the strict type-checked rulesets, the named rules and the test-file relaxation policy.
- [ ] T002 [US1] PIPE-TS-LINT-R002 Write the "Accessibility" section: the recommended set, the severity policy and the reviewed-ledger shape for existing debt.
- [ ] T003 [US1] PIPE-TS-LINT-R003 Write the "Boundaries" section: the restricted-import pattern shape and the message convention.
- [ ] T004 [US1] PIPE-TS-LINT-R004 Write the "HTML rendering safety" section: `react/no-danger` at error and the sanitization requirement.
- [ ] T005 [US1] PIPE-TS-LINT-R005 Write the "Effect cleanup" section: the cleanup convention and the runtime leak-test companion.
- [ ] T006 [US1] PIPE-TS-LINT-R006 Write the "Named exports" section: the default-export refusal and the ledger-shaped debt transition.
- [ ] T007 [US1] PIPE-TS-LINT-R007 Write the "Proof rules" section: known-bad proof, universe statement and empty-universe failure.
- [ ] T008 [P] [US2] PIPE-TS-LINT-R007 Add `tests/test_ts_lint_preset_reference.py` with one test per section, a positive case on the real contract and an adversarial case on a truncated contract.
- [ ] T009 [US2] PIPE-TS-LINT-R001 Run the reference test, `pipelines-hook spec-standard` and the repository pre-commit on the changed files; record the evidence in the pull request.
