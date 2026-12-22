# Seam: alert history read for the noise window

Provider: lgtm-mcp CONN-LGTM-MCP-TELEMETRY-R017
Consumer: pipelines PIPE-ALERT-RULES-R002.2

The provider row is CONN-LGTM-MCP-TELEMETRY-R017. The consumer row is PIPE-ALERT-RULES-R002.2, which fixes the window and the count that the arbora review applies to the answer.

## Wire shape

The caller sends the method `alert_history` of the metrics tool with a window of 24 hours. The answer lists firing intervals with fingerprint, alert name and the first firing time. One read covers the whole window.

## Refusal codes

The provider refusals of `CONN-LGTM-MCP-TELEMETRY-R017` apply; the consumer adds none.

## Authoritative types

The answer shape: `CONN-LGTM-MCP-TELEMETRY-R017`. The threshold constants: `pipelines_hooks/alerts/noise.py` (planned).

## Test vectors

`tests/test_alert_noise.py::test_noise_standard_holds_the_storm_threshold_and_window` (planned).
