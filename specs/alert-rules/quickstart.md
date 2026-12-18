# PIPE-ALERT-RULES — Quickstart

Run `pipelines-hook alert-rules` in the rules repository. Each finding names the rule, the code and the missing element. Run `python -m pytest -q tests/test_alert_rules.py` for the served proof of the checks.

A fixture rule with no playbook prints `ALERT_RULE_NO_PLAYBOOK: <rule id>` and exits 1. A clean fixture prints no finding and exits 0.
