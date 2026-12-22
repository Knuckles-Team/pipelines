# Contract — agent-coverage

Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961
Consumer: pipelines PIPE-GATES-R134.4
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.5
Consumer: pipelines PIPE-GATES-R134.5
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.1
Consumer: pipelines PIPE-GATES-R134
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.2
Consumer: pipelines PIPE-GATES-R134.1
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.4
Consumer: pipelines PIPE-GATES-R134.1
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.5
Consumer: pipelines PIPE-GATES-R134.2
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.8
Consumer: pipelines PIPE-GATES-R134.4
Provider: scion-sdk SCION-CONNECTOR-BUILDER-R048.6
Consumer: pipelines PIPE-GATES-R134.2
Provider: scion-sdk SCION-CONNECTOR-BUILDER-R048.3
Consumer: pipelines PIPE-GATES-R134.6
Provider: scion-sdk SCION-CONNECTOR-BUILDER-R048.3
Consumer: pipelines PIPE-GATES-R134.7
Provider: repository-manager RM-RELEASE-R014
Consumer: pipelines PIPE-GATES-R134.4

## Wire shape

The probe runs in the connector's own interpreter and prints one JSON object: `{sdk_version, tools, agents, digest, shipped_digest, drafts_digest, differing_tools, differing_prompts, findings}`. `findings` is a list of `{subject, code, detail}` taken unchanged from `surface_check`. `shipped_digest` is null when the installed package has no `<package>/prompts/derived/_coverage.json`, as in a checkout. `drafts_digest` is the `coverage_sha256` of `_use_cases.json` in the same directory, or null. The release step runs `scion-connector agents --pack <tree>` and reads its exit code.

## Refusal codes

The SDK codes pass through unchanged. The gate adds `DERIVED_PROMPT_TRACKED`, `DERIVE_ENVIRONMENT`, `AGENT_COVERAGE_MISSING`, `AGENT_COVERAGE_STALE`, `USE_CASE_DRAFTS_STALE`, `AGENT_COVERAGE_READER_MISSING` and `SERVER_UNBUILDABLE`.

## Authoritative types

`AgentCoverage` and the finding codes belong to `scion_sdk/surface_contracts/coverage.py` (new) and `scion_sdk/surface_contracts/_agents.py`. The gate imports no ecosystem package in its own process.

## Test vectors

`tests/hooks/test_connector_agent_coverage.py` (planned) holds one probe result per code and one real server.
