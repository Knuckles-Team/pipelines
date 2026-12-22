# Seam: the server build inside a connector image

Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960.7
Consumer: pipelines PIPE-RELEASE-R001.19

## Wire shape

The template calls `scion_sdk.connector.build_server(<package>)` in the interpreter of the image, without a network and without settings. The call returns a server or raises. The step does not read the result.

## Refusal codes

- `IMAGE_SERVER_UNBUILDABLE`: the call raised or took longer than 120 s. The text of the SDK error follows, for example `EFFECT_VERB_UNRESOLVED` with the list of tools.

## Authoritative types

- `pipelines_hooks/connector/templates/Dockerfile.tmpl` holds the step.
- scion-sdk `scion_sdk/connector/_serve.py` (`build_server`).

## Test vectors

- `tests/hooks/test_connector_central.py` renders the template and reads the last step of each server stage.
