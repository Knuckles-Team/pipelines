# PIPE-ALERT-RULES — Alert rules as data and lifecycle monitoring signals

Owner: pipelines. Cross-repo IDs: none.

## Delivery mapping

Component: Alert rules
Part: pipelines.alertrules — Alert rules and lifecycle signals

## User Scenarios & Testing

### User Story 1 - Alert rules as data and lifecycle monitoring signals (Priority: P1)

An operator of the ecosystem wants every alert rule held as reviewed data with a test and a playbook. The operator also wants the lifecycle of development, compile and release to emit named signals. Then a firing alert always reaches a triage agent that knows what to do, and a noisy rule is found and fixed instead of muted.

**Acceptance Scenarios**:

1. **Given** a rules repository where one rule has no playbook id, **When** `pipelines-hook alert-rules` runs, **Then** it prints `ALERT_RULE_NO_PLAYBOOK` naming that rule and exits non-zero.
2. **Given** a rule that has fired for 24 hours with no case, **When** the weekly noise report runs, **Then** it files one proposal and edits no rule.

### Edge Cases

- A log store address is not set: the log syntax check is a named skip, and the gate says so.
- A rule uses a metric that no exporter serves yet: the rule passes the gate, because a missing series raises no alert, and the signal table names the owner row.
- A rule file carries a secret value: the gate refuses the file through the existing secret scan, and this spec adds no second scan.

## Requirements

- **FR-001**: Every rule is a record with a playbook, a unit test and a checked expression. Rows: `PIPE-ALERT-RULES-R001`.
- **FR-002**: Noise is measured and routed to the evolution agent. Rows: `PIPE-ALERT-RULES-R002`.
- **FR-003**: Severity and pages are bounded. Rows: `PIPE-ALERT-RULES-R003`.
- **FR-004**: Lifecycle signals have fixed names and labels. Rows: `PIPE-ALERT-RULES-R004`.
- **FR-005**: A rule change is a change-set with its test and the deployed set matches it. Rows: `PIPE-ALERT-RULES-R005`.

## Success Criteria

- **SC-001**: Each single defect in a rule fixture yields exactly one named finding. Rows: `PIPE-ALERT-RULES-R001`.
- **SC-002**: The noise report finds a rule that fires for 24 hours with no case in one run. Rows: `PIPE-ALERT-RULES-R002`.

## Assumptions

- The rules repository is private and holds the rule files; this spec owns the standard and the gate, not the files.
- The built-in evolution agent and the served proposal operation belong to arbora; this spec only hands them a finding.
- The signal exporters belong to repository-manager (`RM-RELEASE` and `RM-GOVERNANCE`); this spec fixes the names and labels they must serve.
