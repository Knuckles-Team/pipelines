# Seam: the dead-man notifier and the Watchdog route

Provider: pipelines PIPE-ALERT-RULES-R003.3
Consumer: arbora ARBORA-MONITORING-R020
Consumer: arbora ARBORA-MONITORING-R041

The provider rows are PIPE-ALERT-RULES-R003.3, PIPE-ALERT-RULES-R003.4, PIPE-ALERT-RULES-R003.5, PIPE-ALERT-RULES-R003.6, PIPE-ALERT-RULES-R003.7 and PIPE-ALERT-RULES-R003.8. The alert manager configuration in the rules repository is the artifact the rows check; arbora lists the prerequisite signals (ARBORA-MONITORING-R020) and must not appear in the receiver.

## Wire shape

Role `dead-man-notifier`: a small service outside the platform that receives the `Watchdog` alert every 5 minutes and the triage heartbeat of arbora every minute, and sends the one direct dead-man notice of `ARBORA-MONITORING-R041` to the owner through its own channel. It accepts a posted synthetic alert for the end-to-end test and returns a delivery receipt (status accepted, an id and a time). Its credential is a reference to a store that is not the engine. The concrete products and addresses live in the services configuration, never in a public file.

## Refusal codes

`ALERT_DEADMAN_NOT_INDEPENDENT`, `ALERT_DEADMAN_NO_RECEIPT`, `ALERT_DIRECT_OWNER_ROUTE`, `ALERT_DEADLINE_LABEL`, `ALERT_PREREQUISITE_NOT_CRITICAL`, `ALERT_NO_EXTERNAL_DEADMAN` and `ALERT_SYNTHETIC_ROUTE_NOT_TERMINAL`.

## Authoritative types

The allowlist `NOTIFIER_TRANSPORTS`, the targets `PREREQUISITE_TARGETS` and the heartbeat constants: `pipelines_hooks/alerts/rules.py` (planned). The receiver definition: the rules repository.

## Test vectors

`tests/test_alert_deadman.py::test_synthetic_critical_alert_yields_a_delivery_receipt` (planned): a synthetic critical alert yields a receipt in 120 seconds. `tests/test_alert_rules.py::test_notifier_that_targets_the_platform_is_refused` (planned): a receiver that names the arbora door is refused.

## Build contract

`uv run --frozen python -m pytest -q tests/test_alert_rules.py tests/test_alert_deadman.py` and the pre-commit and pre-push hook stages.

## Production caller chain

The hook `alert-rules` runs `pipelines-hook alert-rules`; the scheduled job of the rules repository runs it with `--synthetic-deadman`. The effect boundary is the exit code, the printed findings and the delivery receipt.

## Cross-repo seams

- arbora R020 lists the prerequisite signals whose rules R003.5 requires to be critical.
- The synthetic route of R003.7 must come before every route that names the arbora receiver.
- The services configuration holds the concrete receiver and heartbeat service.
