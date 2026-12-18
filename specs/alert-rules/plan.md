# PIPE-ALERT-RULES — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

One new package, `pipelines_hooks/alerts/`, checks rule files as data. The hook `alert-rules` runs the schema, playbook, test, log syntax, severity, page cap and change-set checks. Two report functions, `noise_report` and `rules_drift`, run in a weekly standing job and file proposals.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: standard library only; the rule unit-test tool is optional and found on the path
- **Storage**: none
- **Testing**: pytest, `tests/test_alert_rules.py`, `tests/test_alert_noise.py`, `tests/test_alert_signals.py`, `tests/test_alert_drift.py`
- **Target Platform**: the pre-commit and pre-push hook runners and one weekly job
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
pipelines_hooks/alerts/noise.py     new: noise report and proposal hand-off
pipelines_hooks/alerts/drift.py     new: deployed set against repository digest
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
- **State.** None stored; the noise ring is read from the served door on each run.
- **Environment.** `ALERT_RULES_LOG_URL` only; no other variable is read.

## Phase 2: Task approach

Tasks follow the rows, producer first.

## Complexity Tracking

none

## Build contract

`uv run --frozen python -m pytest -q tests/test_alert_rules.py tests/test_alert_noise.py tests/test_alert_signals.py tests/test_alert_drift.py` and the pre-commit and pre-push hook stages.

## Production caller chain

The hook `alert-rules` runs `pipelines-hook alert-rules`; `main` in `pipelines_hooks/alerts/rules.py` calls the checks. The effect boundary is the exit code and printed findings. The reports end at the served proposal operation.

## Cross-repo seams

none
