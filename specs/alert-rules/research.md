# PIPE-ALERT-RULES — Research

## Grounding

- Caller: `.pre-commit-hooks.yaml:592` registers the existing `spec-standard` hook; the new hook `alert-rules` follows its entry shape.
- Entry point: `pipelines_hooks/cli.py:253` dispatches the `spec` commands; `alert-rules` gets a sibling entry there.
- Existing gate owner for structural checks: PIPE-GATES-R045 (complete rows) and PIPE-GATES-R005 (third-party names); this spec adds no overlap with them.
- Release row family: PIPE-RELEASE-R001 owns the digest release flow; the release signals here are only names, so no PIPE-RELEASE row changes.
- Row checks this spec follows: PIPE-READINESS-R001.1 for the row shape and PIPE-READINESS-R006.1 for the generator.
- Observed state (row PIPE-ALERT-RULES-R002.3): an earlier alert relay called operations the served door no longer offered, so no triage ran; the severity and page rows therefore require a page route that does not depend on the engine.
- Observed noise (row PIPE-ALERT-RULES-R002.1): many per-connector probe warnings stayed firing together, which the continuous-firing threshold detects.
- Cross-repo rows (row PIPE-ALERT-RULES-R004.1): the signal exporters are rows in repository-manager (`RM-RELEASE`, `RM-GOVERNANCE`) filed on the same branch name; the weekly review is a row in arbora (`ARBORA-MONITORING-R017`).

## Assumptions

- A-1: The rules repository keeps rule files in the metrics store's own syntax. Status: decided D-3. Decision: the rule files stay in the metrics store's own syntax, and this spec adds data fields as labels and annotations and does not invent a second syntax.
- A-2: A log store accepts an instant query with the rule expression. Status: decided D-1. Decision: the syntax check sends only the status read and discards the data.
- A-3: Exporters for the lifecycle signals do not exist yet. Status: decided D-2. Decision: the rules ship first with unit tests on synthetic series; an absent series raises no alert, so shipping early is safe.

## Decisions

- D-1: The log syntax check is a live query, not a local parser, because no local parser matches the log store exactly. Rejected: a vendored parser, which drifts.
- D-2: Signal names are a closed table in `signals.py`, because a typo in a metric name silently disables a rule. Rejected: free names, which fail quietly.

- D-3: The rule files keep their native syntax.

## Gap sweep

- crud: PIPE-ALERT-RULES-R001.1
- consumers: PIPE-ALERT-RULES-R002.1
- config: PIPE-ALERT-RULES-R001.4
- docs: n/a: the standard text in `reference/` gains one link line in the delivery step, not a row
- observability: PIPE-ALERT-RULES-R002.2
- security-privacy: n/a: the gate reads rule text and names credentials only, never values
- performance: n/a: file reads and one bounded query
- deploy: PIPE-ALERT-RULES-R005.2
- non-goals: n/a: this spec does not run triage; arbora owns that

## Contradictions

- same-repo: none found
- cross-repo-index: none found; `PIPE-ALERT-RULES-` is a new prefix
- constitution: none found
- ecosystem-boundaries: none found; pipelines owns gates and the standards, exporters stay with repository-manager

## Alternatives

- Run the noise and drift jobs from pipelines. Rejected: arbora owns the weekly review and the case records, so one owner runs it.
- Put the rule schema in the rules repository only. Rejected: a gate that lives with the files cannot protect other rule sets.
- Mute noisy rules by hand. Rejected: a muted alert hides the next real fault, so the arbora review proposes a rule change instead.
- A baseline of rules without tests. Rejected: the owner rule is no ratchets.

## Review

- Author: spec author lane
- Reviewer: independent spec red-team, 2026-12-18
- R-1: A rule may pass the gate yet use a label the exporter never sets. Closed by: PIPE-ALERT-RULES-R004.1
- R-2: A noise job in a gates repository could edit a rule. Closed by: PIPE-ALERT-RULES-R002.1
