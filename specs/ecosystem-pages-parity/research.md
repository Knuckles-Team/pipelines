# PIPE-PAGES — Research

## Grounding

- `PIPE-PAGES-R073` (every page states its reader): the publish workflow deploys through the artifact upload at `.github/workflows/pages_pipeline.yml:439` and the pre-publish gate sits before it; the tracked-file listing reuses `tracked_paths` at `pipelines_hooks/core/tracked.py:19`; the name check reuses PIPE-GATES-R120; the rendered-content gate it generalises org-wide is ORG-CATALOGUE-R015 and the seam is `specs/ecosystem-pages-parity/contracts/catalog-pre-publish-gate.md`; the glossary provider is MEDULLA-TYPED-PACKS-R801.8 and the seam is `specs/ecosystem-pages-parity/contracts/ontology-glossary.md`.

## Resolved unknowns

- **Script policy.** The Canopy page needs scripts for its canvas map. PIPE-PAGES-R013.4 covers only the package diagrams of the spec-delivery pages and stays true. The page degrades to a `<noscript>` part list and static export files (PIPE-PAGES-R057.7).
- **Phase declaration.** PIPE-PAGES-R051.3 reads a `## Delivery phase` heading, which the plan template forbids. One line `Delivery phase: P<n>` in `plan.md` replaces it (PIPE-PAGES-R056.1).
- **Empty releases.** The published page lists no bundles because the site workflow does not check out `releases/`. The fix is a workflow row in the organization repository.
- **Priority edges.** `aggregate` in `scripts/architecture_explorer/delivery.py` keeps counts only. It returns a `dependents` map (PIPE-PAGES-R053.1).
- **Plan check on fetched text.** `check_plan` needs a checkout. A public text wrapper follows the plan-conformance gate (PIPE-PAGES-R054.2).

## Video hosting decision (PIPE-PAGES-R071)

- **Unknown:** where a repository's explainer video lives so that a Pages
  deploy costs nothing per video, and when the video re-renders.
- **Measured cost of the Pages artifact path:** one gated video is about
  45 MB. A fleet Pages deploy would carry about 6.8 GB of video. GitHub Pages
  re-uploads the whole artifact on every deploy, so every deploy pays the
  full video weight. A hosted render also costs 35–50 runner-minutes per
  repository per video change and 405 MB of cold cache.
- **Decision (D-video-hosting):** each repository's video is a release asset
  of a dedicated, immutable `video-<version>` release. README and Pages embed
  it by release asset URL. Pages artifacts carry zero video bytes, so a Pages
  deploy costs nothing per video. A video re-renders only when the scene
  content digest changes; the digest is recorded in the repository and a
  release cut refuses a stale record. The render stays offline and gated by
  the explainer-video skill. The decision and its costs are flagged for owner
  review before the fleet adopts them.
- **Rejected alternative — video inside the Pages artifact (the PIPE-PAGES-
  R068.3 path):** rejected because every Pages deploy re-uploads the whole
  artifact; the fleet cost grows with every deploy and with the fleet size.
- **Rejected alternative — an orphan video branch:** rejected because it
  commits video bytes into git history, against the hosting rule, and every
  re-render appends about 45 MB per repository to the branch history.
- **Rejected alternative — external object storage with a CDN:** rejected
  because it adds a dependency outside the forge, a storage and egress cost
  per view, and a credential surface the fleet does not own.
- **Rejected alternative — a third-party video host:** rejected because the
  embed would depend on a third party outside the platform's control.
- **Adopted path costs:** one release cut per repository per video change,
  about 45 MB of release assets per repository (free for public repositories),
  and an embed edit when the release tag changes. A Pages deploy pays nothing.

## Open questions

none
