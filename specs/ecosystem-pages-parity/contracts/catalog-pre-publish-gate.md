# Catalog pre-publish gate seam

Provider: .github ORG-CATALOGUE-R015
Consumer: pipelines PIPE-PAGES-R072

## Wire shape

The organization catalogue guards its publication with a rendered-content gate: before the explorer publishes, the gate renders the page and checks that every name resolves, no banned phrasing holds, every link resolves and the viewport checks pass (ORG-CATALOGUE-R015). PIPE-PAGES-R072 generalises that gate to every repository: the `page-reader` gate renders each page of the Pages build before the deploy and checks the reader declaration, the plain-language purpose opening, the generated glossary, that every name resolves through the `name-resolution` gate of PIPE-GATES-R120 and that every link resolves. The deploy runs only when every page passes; the gate reads the built site and writes nothing.

## Refusal codes

- `PUBLISH_GATE_FAILED`: a page fails any check of the gate. The publish run exits 1 and deploys nothing.

## Authoritative types

The rendered page, the reader declaration and purpose opening of the page source, the glossary block the ontology read supplies (the `ontology-glossary` seam) and the link set of the rendered page. The catalogue keeps no second copy of the gate.

## Test vectors

`tests/hooks/test_page_reader.py::test_a_page_without_its_reader_declaration_is_refused` (planned) in pipelines. The organization catalogue proves its own gate with the tests of ORG-CATALOGUE-R015.
