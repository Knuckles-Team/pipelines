# Ontology glossary seam

Provider: medulla MEDULLA-TYPED-PACKS-R801.8
Consumer: pipelines PIPE-PAGES-R072

## Wire shape

A page that carries a glossary generates it from the ontology, never by hand. The served Glossary read of medulla returns, per term of the requested scheme, the preferred label, the definition, the superclass and the source ontology IRI. A term with no definition is reported as undefined; the engine invents no text. PIPE-PAGES-R072 renders exactly that read into the page glossary block and the pre-publish gate fails the page when the glossary it carries does not match the read term for term.

## Refusal codes

- `PUBLISH_GATE_FAILED`: the page glossary does not match the served ontology read, or the read cannot answer. The publish run exits 1.

## Authoritative types

The per-term view of the served Glossary read: label, definition, superclass, source ontology IRI and a defined flag. The page renders it; the page holds no second definition text.

## Test vectors

`tests/hooks/test_page_reader.py::test_the_glossary_is_generated_from_the_ontology_terms` (planned) in pipelines. The medulla side proves the read with the bound tests of MEDULLA-TYPED-PACKS-R801.8.
