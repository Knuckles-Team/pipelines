# Contract — connector-declaration

Provider: scion-sdk SCION-CONNECTOR-CONTROL-R963.1
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R963.18
Consumer: pipelines PIPE-GATES-R014.19

## Wire shape

The gate calls the loader of the SDK in the interpreter of the connector and gets the declaration or the list of faults, each with file, line and key. It reads the names of the systems, the operations and the `code` entries. It holds no second schema.

## Refusal codes

The faults of the loader are passed on unchanged (`DECLARATION_*`, `CODE_*`). The gate adds `REQUEST_IN_CODE` for a fixed request in a code module.

## Authoritative types

`scion_sdk/connector/declaration_file.py` (new, scion-sdk) holds the models and the loader.

## Test vectors

`tests/hooks/test_connector_declaration.py` (new) holds one fixture package for each gap.
