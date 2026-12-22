# PIPE-ALERT-RULES — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

- [ ] T001 [US1] PIPE-ALERT-RULES-R001.1 Implement the `Rule` record and `load_rules`; bind the test.
- [ ] T002 [US1] PIPE-ALERT-RULES-R001.2 Implement `check_playbooks` and the policy-field refusal; bind the test.
- [ ] T003 [US1] PIPE-ALERT-RULES-R001.3 Implement `check_rule_tests` with the CI tool requirement; bind the test.
- [ ] T004 [US1] PIPE-ALERT-RULES-R001.4 Implement `check_log_syntax` in CI only; bind the test.
- [ ] T005 [US1] PIPE-ALERT-RULES-R002.1 Add the continuous-firing constant; bind the test.
- [ ] T006 [US1] PIPE-ALERT-RULES-R002.2 Add the storm and window constants; bind the test.
- [ ] T007 [US1] PIPE-ALERT-RULES-R002.3 Implement `check_noise_exempt`; bind the test.
- [ ] T008 [US1] PIPE-ALERT-RULES-R003.1 Implement `check_severity` and `check_intake_route`; bind the test.
- [ ] T009 [US1] PIPE-ALERT-RULES-R003.2 Implement `check_page_caps` as a label refusal; bind the test.
- [ ] T010 [US1] PIPE-ALERT-RULES-R004.1 Add the signal table and the CI row; bind the test.
- [ ] T011 [US1] PIPE-ALERT-RULES-R004.2 Add the release train rows; bind the test.
- [ ] T012 [US1] PIPE-ALERT-RULES-R004.3 Add the smoke row; bind the test.
- [ ] T013 [US1] PIPE-ALERT-RULES-R004.4 Add the expiry rows; bind the test.
- [ ] T014 [US1] PIPE-ALERT-RULES-R005.1 Implement `check_change_set`; bind the test.
- [ ] T015 [US1] PIPE-ALERT-RULES-R005.2 Implement `canonical_digest`; bind the test.
- [ ] T016 [US1] PIPE-ALERT-RULES-R003.3 Implement the check for the row; bind the test.
- [ ] T017 [US1] PIPE-ALERT-RULES-R003.4 Implement the check for the row; bind the test.
- [ ] T018 [US1] PIPE-ALERT-RULES-R003.5 Implement the check for the row; bind the test.
- [ ] T019 [US1] PIPE-ALERT-RULES-R003.6 Implement the check for the row; bind the test.
- [ ] T0191 [US1] PIPE-ALERT-RULES-R003.7 Implement the check for the row; bind the test.
- [ ] T0192 [US1] PIPE-ALERT-RULES-R003.8 Implement `check_deadline_labels` as a label refusal; bind the test.
- [ ] T193 [US1] PIPE-ALERT-RULES-R003.9 Prove the way outside without the control plane.
  - Files: new: `pipelines_hooks/alerts/rules.py`, `pipelines_hooks/alerts/deadman_test.py`, `tests/test_alert_deadman.py`.
  - Outcome: Each inner part is one finding with its name, the old receipt is a finding, and the drill still delivers the notice.
  - Refusal triggers: ALERT_DEADMAN_NOT_INDEPENDENT, ALERT_DEADMAN_DRILL_OVERDUE.
  - Accept: `pytest tests/test_alert_deadman.py::test_the_notice_needs_nothing_of_the_cluster -q`.
