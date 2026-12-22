# Contract — connector-effect-declarations

Provider: scion-sdk SCION-CONNECTOR-CONTROL-R930
Consumer: pipelines PIPE-GATES-R133.1
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R943
Consumer: pipelines PIPE-GATES-R133.8
Provider: scion-sdk SCION-SCM-R003.3
Consumer: pipelines PIPE-GATES-R133.4
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960
Consumer: pipelines PIPE-GATES-R135
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960.1
Consumer: pipelines PIPE-GATES-R135
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960.2
Consumer: pipelines PIPE-GATES-R135

The served surface of a connector carries one effect machine: the SDK's destructive declaration becomes the served `destructiveHint`, and the SDK's explicit effect annotation beats the HTTP verb. The gate reads both from the served tools and never derives an effect from a tool name.

## Wire shape

A client method served as one tool declares itself with `scion_sdk.mcp.destructive.destructive_operation` (SCION-CONNECTOR-CONTROL-R930); a hand-written connector registers its tools by hand and carries the same declaration on the served tool function. `scion_sdk.mcp.destructive.is_declared_destructive` reads the declaration from either; the name-token rule never counts as a declaration.

A connector states the effect of a tool through `<package>.connector_contracts.EFFECTS`, a mapping of served tool name to `read`, `write` or `destructive`. The table is plain data and imports nothing from the SDK. scion-sdk with the reader `scion_sdk.mcp.declared_effects` serves the declaration as the tool's annotations and as the explicit `effect` in its metadata: `read` is served `read_only_hint` True, `destructive` is served `destructive_hint` True, `write` is served as neither hint. On an earlier SDK the connector writes the same table and sets the same hints on the tool itself; a later SDK pin changes neither the table nor the verdict.

The gate reads the table itself, on every SDK version. `read` beats a write word in the tool name and covers a search call that sends POST. The tool's own method must not send PUT, PATCH or DELETE and must not be declared destructive. The closed-schema, hollow-model and secret-value rules still apply. `write` is admitted without confirmation only for a tool that writes our own state, the ecosystem's graph or the connector's own store, and calls no outside system: its code must send no request, GET included, must call no client method that writes, and must not be declared destructive. The gate reads the verb of every served tool from the `Method: <VERB>` line of its description, else from the SDK's verb read of its Api method. A verb is not an effect: a GET without a declaration is still judged by its name.

An operation tool takes its effect from its HTTP verb (SCION-CONNECTOR-CONTROL-R960.1) and states it in the metadata key `effect`. `declared_effects` also names each operation that the connector's declaration file admits as a read (SCION-CONNECTOR-CONTROL-R960.2).

## Refusal codes

The gate reports one line per violation and exits 1. It lists each admitted declaration on its own line: `declared read`, `declared read, sends POST`, `declared read, not verified` when the own method or its verb is unknown, and `declared write to our own state`. Codes: `WRITE_NOT_SERVED_DESTRUCTIVE`, `WRITE_UNDECLARED`, `READ_NOT_SERVED_READONLY`, `EFFECT_UNKNOWN` (nothing shows the effect of the tool, so it must be read and declared), `SURFACES_DIFFER` (the start command and the declared connector serve different tools), `START_COMMAND_NOT_READABLE` (a start command does not start offline without settings), `NO_EFFECT_ANNOTATIONS`, `CONTRADICTORY_EFFECT_HINTS`, `OPEN_OUTPUT_SCHEMA`, `HOLLOW_READ_MODEL`, `POST_READ_UNDECLARED`, `DECLARED_READ_WRITES` ("declared read, but writes"), `DECLARED_WRITE_LEAVES` ("declared write, but not only to our own state"), `WRITE_NOT_SERVED_AS_DECLARED`, `EFFECT_DECLARATION_INVALID` (the connector's `EFFECTS` table itself fails to read). A server that does not build refuses `SERVER_UNBUILDABLE` through `Unavailable`: the CI exit is 2 and a local run skips the member with the reason.

## Authoritative types

The declaration readers live in scion-sdk: `scion_sdk/mcp/destructive.py` (`is_declared_destructive`) and `scion_sdk/mcp/declared_effects.py` (`EFFECT_VALUES`, the three values of the table). The probe is the child-process script of `pipelines_hooks/connector/effects.py`; the gate imports no ecosystem package.

## Test vectors

`tests/hooks/test_connector_effects.py` holds the served-surface vectors of this repository: a declared write passes, an undeclared write is refused, a declared destructive GET is served destructive, a declared read with a write word passes, a declared read that sends POST is admitted and listed, one that sends PUT, PATCH or DELETE is refused, and a declared write to our own state passes as neither hint. The SDK tests of SCION-CONNECTOR-CONTROL-R930 and SCION-SCM-R003.3 serve the same declarations.
