# Seam: the geospatial rollup — a connector stream hint resolves against the medulla geospatial-v1 module

Provider: medulla MEDULLA-GEOSPATIAL-R001
Consumer: pipelines PIPE-GATES-R014.16

A geospatial connector maps every ingest stream onto medulla's geospatial-v1 module through the
stream's `ontology_class` hint and never re-declares a domain class; its own ontology file holds
only its lifecycle bookkeeping. Medulla declares the classes the rollup targets; the pipelines
audit reads the class terms the geospatial ontology declares and checks every stream's hint
against them, so a hint the ontology does not declare is a gap instead of a second copy of a
domain class.

## Wire shape

The wire is the ontology file. Medulla declares the geospatial-v1 module
(`crates/medulla-core/ontology/geospatial-v1.ttl`, loaded through the catalog); the directory that
holds it is what `connector-surface-audit --geospatial-ontology <dir>` reads — every class term of
every `*.ttl` file of the directory (`_geospatial_gaps` in
`pipelines_hooks/hygiene/connector_surface.py`). The audited connector side states each stream's
hint as the `ontology_class` keyword of a `source_meta(...)` call in `<package>/connector_sources.py`
(a static AST read, literal keywords only). A stream with no hint, or a hint the ontology does not
declare, is a `geospatial` gap naming the stream and the hint; without the option the part never
fires and the audit's shape is unchanged.

## Authoritative types

The classes are medulla's: the geospatial-v1 module declares the assets of movement and
observation, the places of movement, the WGS84 motion record and the geospatial events, each
placed under a core or BFO parent (MEDULLA-GEOSPATIAL-R001,
`crates/medulla-core/ontology/geospatial-v1.ttl`). The pipelines side reads them as the set of
class terms `audit_connector` checks the hints against (local names of the declared terms); the
audit record key `geospatial` holds the stream count and the unresolved hints
(`pipelines_hooks/hygiene/connector_surface.py`).

## Test vectors

`tests/hooks/test_connector_surface.py::test_geospatial_hints_resolve_against_the_geospatial_ontology`
and `tests/hooks/test_connector_surface.py::test_an_unresolved_or_missing_geospatial_hint_is_a_gap`
on the pipelines side; `tests/test_geospatial_ontology.py` on the medulla side proves the module
the hints resolve against.

## Refusal codes

`geospatial: stream <name> declares no ontology_class hint (the mapping contract maps every stream)`
and `geospatial: stream <name> maps onto <hint>, which the geospatial ontology does not declare`.

## Owner rows

- medulla: MEDULLA-GEOSPATIAL-R001.
- pipelines: PIPE-GATES-R014.16.
