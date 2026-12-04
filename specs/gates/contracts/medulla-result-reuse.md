# Seam: medulla declares check inputs and pipelines reuses green results

Provider: pipelines PIPE-GATES-R110
Provider: pipelines PIPE-GATES-R110.1
Provider: pipelines PIPE-GATES-R110.4
Provider: pipelines PIPE-GATES-R110.6
Provider: pipelines PIPE-GATES-R110.7
Consumer: medulla MEDULLA-CONTRACT-R075
Consumer: medulla MEDULLA-CONTRACT-R075.1
Consumer: medulla MEDULLA-CONTRACT-R075.3
Consumer: medulla MEDULLA-CONTRACT-R075.7
Consumer: medulla MEDULLA-CONTRACT-R075.8

A repository declares, per check, the inputs that decide its result in `.config/check-inputs.toml`. The hook
runner of this package computes a key from them, looks it up in a result store and runs the check only when no
trusted green result exists for the key.

## Wire shape

The declaration is `.config/check-inputs.toml`: one table `[checks."<id>"]` per check with `files`, `config`,
`tools`, `commands`, `env`, `volatile` and `max_age_days`; an id with `*` is a template filled by
`--param name=value`. The commands are `pipelines-hook run-check <id> -- <command>`, `result-lookup`,
`result-record`, `result-prune`, `stage-time` and `stage-budget` (the last two read `.config/stage-budgets.toml`).

## Authoritative types

`CheckDeclaration`, `CheckKey` and `CheckResult` of `pipelines_hooks/results/model.py` (PIPE-GATES-R110.1).

## Test vectors

`tests/hooks/test_result_key.py` holds fixed declarations and their expected keys.

## Refusal codes

`RESULT_KEY_UNDECLARED`, `RESULT_UNTRUSTED`, `RESULT_TOOL_UNAVAILABLE`, `DECLARATION_UNKNOWN_KEY`,
`STAGE_OVER_BUDGET`, `STAGE_BUDGET_RAISED`.

## Owner rows

- pipelines: PIPE-GATES-R110, PIPE-GATES-R110.1, PIPE-GATES-R110.4, PIPE-GATES-R110.6, PIPE-GATES-R110.7.
- medulla: MEDULLA-CONTRACT-R075, MEDULLA-CONTRACT-R075.1, MEDULLA-CONTRACT-R075.3, MEDULLA-CONTRACT-R075.7,
  MEDULLA-CONTRACT-R075.8.
