# Overlap search seam

Provider: universal-skills US-CONNECTOR-BUILDER-R020.9
Consumer: pipelines PIPE-CONNSPEC-R193

## Wire shape

- The connector-builder scaffold reads the workspace manifest its `--workspace` path names: a YAML tree holding `connectors.repositories` lists of repository entries with a url and a description.
- The search matches the brief's record classes against the class-like tokens of the connector descriptions, and the brief's creative name against the words of the repository names.
- The standard names the rule the search enforces: fewest connectors wins — overlapping sources share one connector.

## Refusal codes

- OVERLAP_COVERED: an existing connector already covers the brief's domain or record classes; the refusal names the covering connector and offers the extension path (owner rule: fewest connectors).
- OVERLAP_UNAVAILABLE: the workspace path is missing or the manifest does not load; the search refuses instead of guessing.
- A refused brief writes nothing.

## Owner rows

- Consumer side: `PIPE-CONNSPEC-R193` — the standard's overlap search section.
- Provider side: `US-CONNECTOR-BUILDER-R020.9` — the scaffold's overlap search.

## Authoritative types

The refusal codes OVERLAP_COVERED and OVERLAP_UNAVAILABLE are owned by `US-CONNECTOR-BUILDER-R020.9`; the standard row `PIPE-CONNSPEC-R193` names them and the extension path but keeps no second code list.

## Test vectors

`tests/test_connector_standard_reference.py::test_the_standard_names_the_fewest_connectors_rule` holds the pipelines side: the standard names the rule, the refusal and the enforcing rows. The provider side is held by the tests bound to `US-CONNECTOR-BUILDER-R020.9` in universal-skills.
