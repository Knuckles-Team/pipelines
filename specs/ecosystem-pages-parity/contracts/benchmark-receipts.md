# Seam: benchmark receipts

Provider: medulla MEDULLA-DURABLE-KERNEL-R042.9
Consumer: pipelines PIPE-PAGES-R105.1

## Wire shape

A receipt is one JSON file at `benches/receipts/<release>/<case>.json` of the engine release with the keys `case`, `release`, `metric`, `value`, `unit`, `dataset`, `hardware_class`, `date` (an ISO date), `comparison_arm`, `passes` (a boolean) and `numbers` (an object of named numbers). The `hardware_class` matches `^[0-9]+-core [a-z0-9]+ host$` and never names a host. The Pages workflow downloads the release's receipts into one directory laid out as `<release>/<case>.json` and passes it to `scripts/benchmarks_page.py`. The case stems are the ones the engine row lists; `reference/benchmark-cases.json` carries the same stems with their titles.

## Refusal codes

- `RECEIPT_INVALID`: a file is not valid JSON, lacks a key or has a malformed `hardware_class` or `date`.
- `RECEIPT_UNKNOWN_CASE`: a receipt names a case that the case list does not declare.

The provider publishes no number without a receipt; the consumer renders no number without one.

## Authoritative types

`Receipt` in `scripts/benchmarks_page.py` on the consumer side; the receipt writer of the engine release on the provider side.

## Test vectors

`tests/fixtures/benchmarks_12_receipts.json` holds the consumer vectors; the engine row holds the provider vectors.
