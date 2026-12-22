# Contract: canopy-records

Provider: medulla MEDULLA-CQ-XSRC-R060
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R954
Consumer: pipelines PIPE-PAGES-R118.1
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.2
Consumer: pipelines PIPE-PAGES-R118.1
Provider: repository-manager RM-RELEASE-R040
Consumer: pipelines PIPE-PAGES-R118
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R961.9
Consumer: pipelines PIPE-PAGES-R118.1

## Wire shape

Each provider writes one JSON record that the Canopy build reads from its records directory. Medulla writes `competency-runs.json`. The connector SDK writes `connector-coverage.json` (schema `connector-coverage-v1`). Repository management writes `release-ledger.json`. Each record carries `schema_version`, `as_of` and the figures its metric needs.

## Refusal codes

A record that is absent leaves its metric as not measured. A record that is present and unreadable fails the Canopy build with the name of the file.

## Authoritative types

The record shapes are defined by the provider rows in their owning repositories. This repository holds no copy.

## Test vectors

`tests/test_canopy_data.py::test_a_metric_with_no_record_is_not_measured_and_a_record_makes_it_measured` builds the metrics document with and without records.
