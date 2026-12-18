# PIPE-ALERT-RULES — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

One new package, `pipelines_hooks/alerts/`, checks rule files as data. The hook `alert-rules` runs the schema, playbook, test, log syntax, severity, page cap and change-set checks. Two small modules hold the noise thresholds (`noise.py`) and the canonical digest (`drift.py`); arbora imports them in its weekly review. This spec runs no job.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: standard library only; the rule unit-test tool is optional and found on the path
- **Storage**: none
- **Testing**: pytest, `tests/test_alert_rules.py`, `tests/test_alert_noise.py`, `tests/test_alert_signals.py`, `tests/test_alert_drift.py`
- **Target Platform**: the pre-commit and pre-push hook runners
- **Project Type**: library (hook)
- **Performance Goals**: under 1 second per rule file without network
- **Constraints**: no network except the one bounded syntax query; no rule edit by the report functions
- **Scale/Scope**: one rules repository, about 100 rules

## Constitution Check

- Gates are deterministic and structural: pass, the checks match fields and counts.
- No ratchet: pass, the noise report names debt and does not baseline it.
- One owner per capability: pass, see Why a new spec.

## Project Structure

```text
pipelines_hooks/alerts/rules.py     new: schema, playbook, test, log syntax, severity, page cap, change-set checks
pipelines_hooks/alerts/signals.py   new: the signal table and its check
pipelines_hooks/alerts/noise.py     new: noise threshold constants
pipelines_hooks/alerts/drift.py     new: canonical digest of a rule set
pipelines_hooks/cli.py              existing: dispatches `alert-rules`
.pre-commit-hooks.yaml              existing: registers the hook
tests/test_alert_*.py               new: bound tests
```

## Phase 0: Research

The unknowns and their resolutions are in [research.md](research.md).

## Phase 1: Design

- **Owner.** `pipelines_hooks/alerts/rules.py` owns the checks; `noise.py` and `drift.py` own the reports.
- **Cohesion.** Each check reads one field family and returns findings of one code; none writes.
- **Dependency direction.** `cli.py` depends on `alerts`; `alerts` depends on the standard library and the staged-files helper only.
- **Interface depth.** One public function per check, each returning a list of strings.
- **Special cases.** A skipped log syntax check is reported as a skip, never as a pass.
- **State.** None stored.
- **Environment.** `ALERT_RULES_LOG_URL` and `CI`; no other variable is read.

## Phase 2: Task approach

Tasks follow the rows, producer first.

## Complexity Tracking

none

## Build contract

`uv run --frozen python -m pytest -q tests/test_alert_rules.py tests/test_alert_noise.py tests/test_alert_signals.py tests/test_alert_drift.py` and the pre-commit and pre-push hook stages.

## Production caller chain

The hook `alert-rules` runs `pipelines-hook alert-rules`; `main` in `pipelines_hooks/alerts/rules.py` calls the checks. The effect boundary is the exit code and printed findings. The two modules are imported by the arbora weekly review and have no entry point of their own.

## Cross-repo seams

- arbora imports `noise.py` and `drift.py` in its weekly review (`ARBORA-MONITORING-R017`).
- repository-manager exports the lifecycle signals that `signals.py` lists (`RM-RELEASE-R033.1` to `RM-RELEASE-R033.4`).
- The lgtm connector serves the alert history that the storm window reads (`CONN-LGTM-MCP-TELEMETRY-R017`).
- The services configuration holds the concrete `owner-pager` and `external-heartbeat` services; the rows fix only the roles (`PIPE-ALERT-RULES-R003.3`, `contracts/owner-pager.md`).
