# PIPE-ALERT-RULES — Alert rules as data and lifecycle monitoring signals

Owner: pipelines. Cross-repo IDs: `ARBORA-MONITORING-R017` (weekly review that applies the noise standard and the digest), `ARBORA-MONITORING-R011` (loop routing), `RM-RELEASE-R033.1` to `RM-RELEASE-R033.4` (signal exporters), `CONN-LGTM-MCP-TELEMETRY-R017` (alert history).

## Delivery mapping

Component: Alert rules
Part: pipelines.alertrules — Alert rules and lifecycle signals

## User Scenarios & Testing

### User Story 1 - Alert rules as data and lifecycle monitoring signals (Priority: P1)

An operator of the ecosystem wants every alert rule held as reviewed data with a test and a playbook. The operator also wants the lifecycle of development, compile and release to emit named signals. Then a firing alert always reaches a triage agent that knows what to do, and a noisy rule is found and fixed instead of muted.

**Acceptance Scenarios**:

1. **Given** a rules repository where one rule has no playbook id, **When** `pipelines-hook alert-rules` runs, **Then** it prints `ALERT_RULE_NO_PLAYBOOK` naming that rule and exits non-zero.
2. **Given** a rules repository whose alert manager configuration has no route from severity critical to the arbora receiver, **When** `pipelines-hook alert-rules` runs, **Then** it prints `ALERT_CRITICAL_NO_INTAKE_ROUTE` and exits non-zero.

### Edge Cases

- A log store address is not set: outside CI the log syntax check is a named skip, and in CI it is the finding `ALERT_RULE_LOG_URL_UNSET`.
- A rule uses a metric that no exporter serves yet: the rule passes the gate, because a missing series raises no alert, and the signal table names the owner row.
- A rule file carries a secret value: the gate refuses the file through the existing secret scan, and this spec adds no second scan.

## Requirements

- **FR-001**: Every rule is a record with a playbook, a unit test and a checked expression. Rows: `PIPE-ALERT-RULES-R001`.
- **FR-002**: Noise has one standard threshold that the arbora review applies. Rows: `PIPE-ALERT-RULES-R002`.
- **FR-003**: Severity is a closed vocabulary, every alert goes to arbora for an agent to filter, and one dead-man notice covers a down triage path. Rows: `PIPE-ALERT-RULES-R003`.
- **FR-004**: Lifecycle signals have fixed names and labels. Rows: `PIPE-ALERT-RULES-R004`.
- **FR-005**: A rule change is a change-set with its test and the deployed set matches it. Rows: `PIPE-ALERT-RULES-R005`.

## Success Criteria

- **SC-001**: Each single defect in a rule fixture yields exactly one named finding. Rows: `PIPE-ALERT-RULES-R001`.
- **SC-002**: A critical alert is decided or escalated to the owner through arbora's messaging within 5 minutes and a warning within 15 minutes. The gate checks that the alert manager has no direct owner route, the critical intake route, the independent dead-man notifier and the Watchdog route, and a scheduled synthetic dead-man notice proves delivery. Rows: `PIPE-ALERT-RULES-R003.1`, `PIPE-ALERT-RULES-R003.3`, `PIPE-ALERT-RULES-R003.4`, `PIPE-ALERT-RULES-R003.6`, `PIPE-ALERT-RULES-R003.8`.

## Assumptions

- A separate rules repository holds the rule files; this spec owns the standard and the gate, not the files.
- The weekly review, the case records and the proposal operation belong to arbora (`ARBORA-MONITORING-R017`); this spec fixes the thresholds and the digest form and runs no job.
- The signal exporters belong to repository-manager (`RM-RELEASE` and `RM-GOVERNANCE`); this spec fixes the names and labels they must serve.
