# Contract — sdk-rebuild

Provider: pipelines PIPE-RELEASE-R001.18
Consumer: scion-sdk SCION-CONNECTOR-CONTROL-R960.5
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960.4
Consumer: pipelines PIPE-RELEASE-R001.18
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.6
Consumer: pipelines PIPE-RELEASE-R001.18

## Wire shape

The rebuild starts the built image with `--transport stdio` and no network. It reads `tools/list` and `connector://resources`. `surfaces.effects` is `{count, sha256}` with 64 lower-case hexadecimal characters. `surfaces.agents` has the same shape and may be absent on an older wheel.

## Refusal codes

`REBUILD_SERVED_CHECK_FAILED`: the server did not answer, served no tool or served no effects digest. The job log then holds the SDK's own code. No tag is pushed.

## Authoritative types

`SurfaceDigest` in `scion_sdk/manifest/sources.py`. The step belongs to `.github/workflows/container_pipeline.yml`.

## Test vectors

`tests/test_check_rebuilt_connector.py` (planned) holds a server that starts, one that refuses its table and one with a stale agents digest.
