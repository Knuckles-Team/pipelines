# Seam: the critical receiver and the external heartbeat

Provider: pipelines PIPE-ALERT-RULES-R003.3
Consumer: arbora ARBORA-MONITORING-R020

The provider rows are PIPE-ALERT-RULES-R003.3, PIPE-ALERT-RULES-R003.4, PIPE-ALERT-RULES-R003.5, PIPE-ALERT-RULES-R003.6 and PIPE-ALERT-RULES-R003.7. The alert manager configuration in the rules repository is the artifact the rows check; arbora lists the prerequisite signals (ARBORA-MONITORING-R020) and must not appear in the receiver.

## Wire shape

Role `owner-pager`: an off-cluster messaging, mail or phone delivery service. It accepts a posted alert and returns a delivery receipt (status accepted, an id and a time). Its credential is a reference to a store that is not the engine. Role `external-heartbeat`: an outside check that expects a ping every 5 minutes and pages the owner through its own channel after 15 minutes of silence. The concrete products and addresses live in the services configuration, never in a public file.

## Refusal codes

`ALERT_PAGER_NOT_INDEPENDENT`, `ALERT_PAGER_NO_RECEIPT`, `ALERT_PREREQUISITE_NOT_CRITICAL`, `ALERT_NO_EXTERNAL_DEADMAN` and `ALERT_SYNTHETIC_ROUTE_NOT_TERMINAL`.

## Authoritative types

The allowlist `PAGER_TRANSPORTS`, the targets `PREREQUISITE_TARGETS` and the heartbeat constants: `pipelines_hooks/alerts/rules.py` (planned). The receiver definition: the rules repository.

## Test vectors

`tests/test_alert_pager.py::test_synthetic_critical_alert_yields_a_delivery_receipt` (planned): a synthetic critical alert yields a receipt in 120 seconds. `tests/test_alert_rules.py::test_pager_receiver_that_targets_the_platform_is_refused` (planned): a receiver that names the arbora door is refused.

## Build contract

`uv run --frozen python -m pytest -q tests/test_alert_rules.py tests/test_alert_pager.py` and the pre-commit and pre-push hook stages.

## Production caller chain

The hook `alert-rules` runs `pipelines-hook alert-rules`; the scheduled job of the rules repository runs it with `--synthetic-page`. The effect boundary is the exit code, the printed findings and the delivery receipt.

## Cross-repo seams

- arbora R020 lists the prerequisite signals whose rules R003.5 requires to be critical.
- The synthetic route of R003.7 must come before every route that names the arbora receiver.
- The services configuration holds the concrete receiver and heartbeat service.
