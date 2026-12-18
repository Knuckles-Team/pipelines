# Seam: noise thresholds and rule digest read by the arbora weekly review

Provider: pipelines PIPE-ALERT-RULES-R002.1
Consumer: arbora ARBORA-MONITORING-R017

The provider rows are PIPE-ALERT-RULES-R002, PIPE-ALERT-RULES-R002.1, PIPE-ALERT-RULES-R002.2, PIPE-ALERT-RULES-R005 and PIPE-ALERT-RULES-R005.2. The consumer rows are ARBORA-MONITORING-R017, ARBORA-MONITORING-R011 for the loop routing the gate does not repeat, and ARBORA-MONITORING-R014 for the coverage load that cross-checks playbook ids.

## Wire shape

Arbora imports the module `pipelines_hooks.alerts.noise` for the constants `NOISE_CONTINUOUS_HOURS` (24), `NOISE_STORM_COUNT` (30) and `NOISE_WINDOW_HOURS` (24), and the function `canonical_digest` of `pipelines_hooks.alerts.drift`, which takes a parsed rule set and returns a hex digest. The module makes no network call and reads no case.

## Refusal codes

`ALERT_NOISE_CONTINUOUS`, `ALERT_NOISE_STORM` and `ALERT_RULE_LIVE_EDIT` are finding codes the arbora review prints; the pipelines modules raise none.

## Authoritative types

The constants and the digest form: `pipelines_hooks/alerts/noise.py` and `pipelines_hooks/alerts/drift.py` (planned). The review job and the case records: the arbora native-monitoring spec.

## Test vectors

`tests/test_alert_noise.py::test_noise_standard_holds_the_continuous_threshold` (planned) and `tests/test_alert_drift.py::test_canonical_digest_ignores_order_and_spacing_and_detects_a_change` (planned).
