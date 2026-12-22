# Seam: lifecycle signal names exported by repository-manager

Provider: repository-manager RM-RELEASE-R033.1
Consumer: pipelines PIPE-ALERT-RULES-R004.1

The provider rows are RM-RELEASE-R033.1, RM-RELEASE-R033.2, RM-RELEASE-R033.3 and RM-RELEASE-R033.4. The consumer rows are PIPE-ALERT-RULES-R004.1, PIPE-ALERT-RULES-R004.2, PIPE-ALERT-RULES-R004.3 and PIPE-ALERT-RULES-R004.4.

## Wire shape

The provider writes gauges with fixed names and labels into the node exporter textfile directory. The consumer table `SIGNALS` in `pipelines_hooks/alerts/signals.py` (planned) is generated from the provider rows and lists each name with its label set.

## Refusal codes

`SIGNAL_NAME_UNKNOWN` is the consumer finding for a rule that names a metric or label outside the table.

## Authoritative types

The metric names and labels: the provider rows. The table: `pipelines_hooks/alerts/signals.py` (planned).

## Test vectors

`tests/test_alert_signals.py::test_rule_using_unlisted_signal_is_refused` (planned) and `tests/test_alert_signals.py::test_release_train_signal_names_are_listed` (planned).
