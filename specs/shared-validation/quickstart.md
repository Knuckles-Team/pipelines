# Quickstart — PIPE-VALIDATION

Run the served-surface proof from a checkout of this repository.

## Scenario: api parity counts the tools the built server registers

1. Run `uv run --frozen python -m pytest -q tests/hooks/test_connector_security_scaffold.py`.
2. Expect the parity member to count the served tools through the fake probe, to map client
   methods through a served census when the built server carries one, and to refuse a census
   that violates the wire contract instead of falling back on it.
