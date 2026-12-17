# Published name resolution seam

Provider: pipelines PIPE-GATES-R120
Consumer: .github ORG-CATALOGUE-R009

## Wire shape

The `name-resolution` gate reads the published surfaces of the consumer repository: Pages pages, prompts, catalogues, READMEs and generated reports. Each named entity must resolve to one referent: a repository the workspace manifest names, a crate or package, a served method, a served prompt agent or an ontology IRI. A name the surface marks planned with its proposed row is not a finding. The verdict is one finding per unresolved name, each `NAME_UNRESOLVED <path>:<line> <name>`, and the gate exits 1 when any finding stands. The organization catalogue rule ORG-CATALOGUE-R009 is the same rule for the catalogue surface alone; this gate is its generalisation to every repository and every published surface.

## Refusal codes

- `NAME_UNRESOLVED`: a named entity resolves to no referent and the surface does not mark it planned. The gate records the surface path, the line and the name, and exits 1.

## Authoritative types

The referent union of the workspace manifest, the crate and package registries, the served method and prompt-agent lists and the ontology store. The finding shape `<path>:<line> <name>`. The consumer keeps no second list of names.

## Test vectors

`tests/hooks/test_name_resolution.py::test_a_named_entity_that_resolves_to_nothing_is_refused` (planned) and `::test_a_planned_name_with_its_proposed_row_passes` (planned) in pipelines. The organization catalogue proves the rule at its own publish gate with the tests of ORG-CATALOGUE-R015.
