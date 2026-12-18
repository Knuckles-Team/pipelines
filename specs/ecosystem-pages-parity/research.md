# PIPE-PAGES — Research

## Grounding

- `PIPE-PAGES-R073` (every page states its reader): the publish workflow deploys through the artifact upload at `.github/workflows/pages_pipeline.yml:439` and the pre-publish gate sits before it; the tracked-file listing reuses `tracked_paths` at `pipelines_hooks/core/tracked.py:19`; the name check reuses PIPE-GATES-R120; the rendered-content gate it generalises org-wide is ORG-CATALOGUE-R015 and the seam is `specs/ecosystem-pages-parity/contracts/catalog-pre-publish-gate.md`; the glossary provider is MEDULLA-TYPED-PACKS-R801.8 and the seam is `specs/ecosystem-pages-parity/contracts/ontology-glossary.md`.
- `PIPE-PAGES-R105.1`: the page build reuses `check_tree` in `scripts/site_links.py:1` for its link check and follows the nav layout of `mkdocs.yml:1`.
- `PIPE-PAGES-R106`: the gate follows the standard-library script pattern of `scripts/site_links.py:1` and adds no hook package dependency.
- `PIPE-PAGES-R107`: the weekly job follows the schedule pattern of `.github/workflows/nightly_health.yml:1`.

## Competitive techniques for evidence pages

A specialist engine publishes benchmark tables whose numbers come from a harness run on a stated machine, and its case studies quote scale numbers a reader cannot re-run. Our pages had bench prose with no link from a number to a run, no case-study page and no measure of how long a new agent takes to become useful.

The rows go further in three ways. A number reaches a page only through a receipt file with its dataset, hardware class, date and comparison arm, so a figure with no receipt cannot render and a missing receipt reads `not run`. A case study is gated against its own receipt as decimals, so a quoted number cannot drift from the run that produced it, and an empty limits section fails the build. The time to the first useful agent is a weekly receipt with a regression bound, so the front door's quality is a number that can fall.

Target derivation, stated as starting defaults. The 30-second page build is the 12-receipt script run (under 2 seconds) plus a strict site build of about 20 seconds and a link check of about 5 seconds. The 600-second first-agent median is a small local model reading 15 pages at about 20 seconds per step plus 300 seconds of answer generation. The 15-step bound is the 12 pages of the front door route plus 3 spare. The 25 percent regression bound is above the run-to-run spread of five runs at about 10 percent. A measurement on this platform replaces each number.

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

## Assumptions

- A-1: Benchmark receipts exist as files before the page builds. Status: decided D-1. Decision: the build takes a receipt directory as input and treats an empty directory as all cases `not run`.
- A-2: A timing target depends on the machine. Status: decided D-2. Decision: each target is a starting default, each receipt records the hardware class, and a measurement on this platform replaces the number.
- A-3: The cold-start eval writes a transcript. Status: decided D-3. Decision: the transcript format is stated in PIPE-PAGES-R107 and the flag that writes it is a row of the front door site's repository.

## Gap sweep

- crud: PIPE-PAGES-R106
- consumers: PIPE-PAGES-R105.2
- config: PIPE-PAGES-R105.1
- docs: PIPE-PAGES-R106
- observability: PIPE-PAGES-R107
- security-privacy: PIPE-PAGES-R105.1
- performance: PIPE-PAGES-R105.1
- deploy: PIPE-PAGES-R107
- non-goals: PIPE-PAGES-R106

## Contradictions

- same-repo: none found against the PIPE-PAGES rows that render generated pages.
- cross-repo-index: none found against the receipt rows of the engine and the coverage row of the SDK.
- constitution: none found.
- ecosystem-boundaries: none found. Pipelines owns pages and gates; receipts and reports come from their owners.

## Decisions

- D-1: A missing receipt is `not run` and never an estimate.
- D-2: Targets are starting defaults with a recorded receipt.
- D-3: The first-agent job reads a transcript file and does not drive the eval itself.

## Alternatives

- Commit the generated benchmarks page. Rejected: a committed copy can drift from its receipts.
- Compare case-study numbers as free text. Rejected: text matching cannot prove numeric equality.
- Smooth the regression check with a rolling mean. Rejected: five weekly runs are too few to smooth.
