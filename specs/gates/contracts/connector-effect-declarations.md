# Contract — connector-effect-declarations

Provider: scion-sdk SCION-CONNECTOR-CONTROL-R930
Consumer: pipelines PIPE-GATES-R133.1
Provider: scion-sdk SCION-SCM-R003.3
Consumer: pipelines PIPE-GATES-R133.4

The served surface of a connector carries one effect machine: the SDK's destructive declaration becomes the served `destructiveHint`, and the SDK's explicit effect annotation beats the HTTP verb. The gate reads both from the served tools and never derives an effect from a tool name.

## Wire shape

A client method served as one tool declares itself with `scion_sdk.mcp.destructive.destructive_operation` (SCION-CONNECTOR-CONTROL-R930); a hand-written connector registers its tools by hand and carries the same declaration on the served tool function. `scion_sdk.mcp.destructive.is_declared_destructive` reads the declaration from either; the name-token rule never counts as a declaration.

A hand-written tool states its effect through `<package>.connector_contracts.EFFECTS`, a mapping of served tool name to `read`, `write` or `destructive`. The SDK serves the declaration as the tool's annotations and as the explicit `effect` in its metadata (SCION-SCM-R003.3, the explicit operation annotation that beats the verb): `read` is served `read_only_hint` True, `destructive` is served `destructive_hint` True, `write` is served as neither hint. The gate reads the declared verb of every served tool from the `Method: <VERB>` line of its description, else from the SDK's verb read of its Api method, and reads the `EFFECTS` table through `scion_sdk.mcp.declared_effects`.

## Refusal codes

The gate reports one line per violation and exits 1. Codes: `WRITE_NOT_SERVED_DESTRUCTIVE`, `WRITE_UNDECLARED`, `READ_NOT_SERVED_READONLY`, `NO_EFFECT_ANNOTATIONS`, `CONTRADICTORY_EFFECT_HINTS`, `OPEN_OUTPUT_SCHEMA`, `HOLLOW_READ_MODEL`, `POST_READ_UNDECLARED`, `EFFECT_DECLARATION_INVALID` (the connector's `EFFECTS` table itself fails to read). A connector whose pinned SDK serves no `scion_sdk.mcp.declared_effects` reader has no `EFFECTS` table: it cannot declare a POST read, so a POST served as a read is refused `POST_READ_UNDECLARED` — the declaration mechanism arrives with the SDK, and the gate reads what it serves. A server that does not build refuses `SERVER_UNBUILDABLE` through `Unavailable`: the CI exit is 2 and a local run skips the member with the reason.

## Authoritative types

The declaration readers live in scion-sdk: `scion_sdk/mcp/destructive.py` (`is_declared_destructive`) and `scion_sdk/mcp/declared_effects.py` (`declared_effects`, `EFFECT_VALUES`). The probe is the child-process script of `pipelines_hooks/connector/effects.py`; the gate imports no ecosystem package.

## Test vectors

`tests/hooks/test_connector_effects.py` holds the served-surface vectors of this repository: a declared write passes, an undeclared write is refused, a declared destructive GET is served destructive, and a POST read passes only with its `EFFECTS` entry. The SDK tests of SCION-CONNECTOR-CONTROL-R930 and SCION-SCM-R003.3 serve the same declarations.
