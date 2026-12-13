# Contract — eval-gate

Provider: medulla MEDULLA-DECISION-ENGINE-R904.2
Provider: meristem MERISTEM-RUN-R021.6
Provider: arbora ARBORA-FLEET-R094.4
Consumer: pipelines PIPE-GATES-R120.1
Consumer: pipelines PIPE-GATES-R120.2

## Wire shape

The gate consumes three received sources and computes nothing of their own. The engine's stored
sample facts (`MEDULLA-DECISION-ENGINE-R904.2`) answer the per-sample verdicts and the pass@k
reads over the frozen case sets; the harness suite reports (`MERISTEM-RUN-R021.6` grade events
assembled by the host) answer the per-run grades of the in-run eval modes; the first-try reports
(`ARBORA-FLEET-R094.4`, the `report.json` shape already bound by
`contracts/mcp-first-try-report.md`) answer the release-side first-try rates. The gate reads the
sources by digest, scores them against the committed configuration and writes only its verdict —
the run, the reused result key or the blocking refusal — into the CI result. The gate never runs
an agent, never stores an eval fact and never re-scores a source.

## Refusal codes

The gate refuses with `EVAL_GATE_CONFIG_INVALID`, `EVAL_GATE_REGRESSION`,
`EVAL_GATE_UNDECIDABLE` and `EVAL_GATE_COVERAGE_INCOMPLETE`, each naming the area or field that
failed. The reuse path passes the result-reuse codes of `PIPE-GATES-R110` through unchanged
(`RESULT_UNTRUSTED`, `RESULT_KEY_UNDECLARED`). The sources refuse with their own codes: the
engine's eval-fact codes, the harness's mode refusals and the report codes of
`mcp-first-try-report.md` (`EVAL_REPORT_MISSING`, `EVAL_COVERAGE_INCOMPLETE` and the rest) pass
through without re-mapping.

## Authoritative types

Sample facts, pass@k reads and the disagreement records are medulla types; the grade events and
the suite reports are meristem shapes; `report.json` and its published schema are arbora's
(`arbora/evals/report.py`, defined by `ARBORA-FLEET-R094.4`). The gate's own types are the
committed configuration model, the verdict record and the result-key declaration; it holds no
copy of any source type.

## Test vectors

- `MEDULLA-DECISION-ENGINE-R904.2` <-> `PIPE-GATES-R120.2`: fixture sample facts below the floor
  with significance block the merge; `tests/test_eval_gate.py::test_a_significant_regression_blocks_the_merge`
  (planned).
- `MERISTEM-RUN-R021.6` <-> `PIPE-GATES-R120.1`: a fixture suite report resolves as a case-set
  reference of the configuration; the loader digests it into the verdict.
- `ARBORA-FLEET-R094.4` <-> `PIPE-GATES-R120.1`: the `report.json` of a fixture first-try run
  resolves through the existing report contract; a missing report passes its own code through.
