# Contract — sdk-extras-table

Provider: scion-sdk SCION-CENTRALIZED-CAPABILITIES-R059.1
Provider: scion-sdk SCION-CENTRALIZED-CAPABILITIES-R059
Consumer: pipelines PIPE-GATES-R109.1
Consumer: pipelines PIPE-GATES-R109.6

## Wire shape

The table is the `[project.optional-dependencies]` and `[project].dependencies` tables of the `pyproject.toml` of `scion-sdk`. A package name is normalized (lowercase, runs of `-`, `_` and `.` become `-`); each shared package sits in the base install or in exactly one extra, and a requirement that names `scion-sdk` itself (an extra that includes another extra) is not a package. The pipelines copy is `SDK_EXTRAS` (package to extra) and `SDK_BASE` (the base packages) in `pipelines_hooks/core/sdk_extras.py`.

## Refusal codes

`DEP_EXTRAS_STALE`, one line per package whose extra differs between the published `pyproject.toml` and the pipelines table, per package the table names that `scion-sdk` no longer carries, and per base dependency the table lacks.

## Authoritative types

The extras and their packages are defined by `SCION-CENTRALIZED-CAPABILITIES-R059.1` in `scion-sdk`. The pipelines table is a copy that the scheduled audit compares with the default branch of `scion-sdk`; the change that adds or moves an extra updates both.

## Test vectors

`tests/test_dependency_audit.py::test_a_difference_between_the_gate_table_and_the_published_sdk_is_reported` holds a published `pyproject.toml` that moves one package to another extra and drops the rest.
