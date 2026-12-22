# Seam: connector coverage report

Provider: scion-sdk SCION-CONNECTOR-CONTROL-R954
Consumer: pipelines PIPE-PAGES-R105.2

## Wire shape

The SDK release workflow uploads `connector-coverage.json` as the artifact `connector-coverage`: `{schema: "connector-coverage-v1", generated_at, counts: {source_sync, tool_only, below_bar}, connectors: [{name, class, complete, failing_elements, last_release, last_release_date, hand_lines: {api, product}}]}` with connectors sorted by name. The Pages workflow downloads the file and passes it to `scripts/connector_coverage_page.py`.

## Refusal codes

- `COVERAGE_REPORT_INVALID`: the file is not valid JSON, its `schema` is not `connector-coverage-v1`, a connector name appears twice or `counts` differ from the entries.

## Authoritative types

`CoverageReport` in the SDK testing package on the provider side; `load_report` in `scripts/connector_coverage_page.py` on the consumer side.

## Test vectors

`tests/fixtures/connector_coverage_report_40.json` holds the consumer vectors; the SDK row holds the provider vectors.
