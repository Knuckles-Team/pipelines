# PIPE-TS-LINT — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Level | Setup and input | Expected observation | Evidence |
|---|---|---|---|---|---|
| T-001 | `PIPE-TS-LINT-R001` | Contract | Read `reference/ts-lint-preset.md`; check the "Baseline" section | The section names the strict type-checked rulesets, the floating-promise, explicit-`any`, type-comment and unsafe-assertion rules, and the declared test-file relaxation policy | |
| T-002 | `PIPE-TS-LINT-R002` | Contract | Read the contract; check the "Accessibility" section | The section keeps the recommended set enabled, holds new code at error and requires a reviewed ledger with an owner and a review date per entry | |
| T-003 | `PIPE-TS-LINT-R003` | Contract | Read the contract; check the "Boundaries" section | The section defines the group-plus-message pattern and requires each message to name the owning layer and the spec row | |
| T-004 | `PIPE-TS-LINT-R004` | Contract | Read the contract; check the "HTML rendering safety" section | The section requires `react/no-danger` at error and sanitization of rendered markup | |
| T-005 | `PIPE-TS-LINT-R005` | Contract | Read the contract; check the "Effect cleanup" section | The section requires a cleanup return and a documented runtime leak-test companion | |
| T-006 | `PIPE-TS-LINT-R006` | Contract | Read the contract; check the "Named exports" section | The section requires named exports and a ledger-shaped transition for existing default exports | |
| T-007 | `PIPE-TS-LINT-R007` | Contract | Read the contract; check the "Proof rules" section | The section requires a known-bad proof, a universe statement and an empty-universe failure | |
| T-008 | `PIPE-TS-LINT-R007` | Adversarial | Feed the checker a contract with one section removed | The checker reports a finding naming the missing section | |

## Negative and boundary cases

- A truncated contract (one section removed) produces a finding; the checker never passes an incomplete contract silently.
- A contract with an empty section produces a finding; a heading alone does not satisfy a clause.
- The checker reads the tracked contract only; it never reads a generated or temporary copy.

## Quality and release proof

- `uv run --frozen python -m pytest tests/test_ts_lint_preset_reference.py -q` passes on the tracked contract.
- `uv run --frozen pipelines-hook spec-standard` passes for `specs/ts-lint`.
- `uvx pre-commit run --config .config/pre-commit.yaml --files reference/ts-lint-preset.md specs/ts-lint/spec.md ...` passes for the changed files.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `PIPE-TS-LINT-R001` | `PIPE-TS-LINT-R007` | n/a: the section has no dependency on another section | n/a: a static document read | n/a: the checker is read-only | n/a: reading is idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
| `PIPE-TS-LINT-R002` | `PIPE-TS-LINT-R007` | n/a: no dependency | n/a: static read | n/a: read-only | n/a: idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
| `PIPE-TS-LINT-R003` | `PIPE-TS-LINT-R007` | n/a: no dependency | n/a: static read | n/a: read-only | n/a: idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
| `PIPE-TS-LINT-R004` | `PIPE-TS-LINT-R007` | n/a: no dependency | n/a: static read | n/a: read-only | n/a: idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
| `PIPE-TS-LINT-R005` | `PIPE-TS-LINT-R007` | n/a: no dependency | n/a: static read | n/a: read-only | n/a: idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
| `PIPE-TS-LINT-R006` | `PIPE-TS-LINT-R007` | n/a: no dependency | n/a: static read | n/a: read-only | n/a: idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
| `PIPE-TS-LINT-R007` | PIPE-TS-LINT-R007 | n/a: the proof rules reference the clause sections by name inside the one document | n/a: static read | n/a: read-only | n/a: idempotent | n/a: no timed path | n/a: no served surface | n/a: text-only contract |
