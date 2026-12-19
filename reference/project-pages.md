# Project pages standard (project-pages)

The connector page in the front site, `https://knuckles-team.github.io/connectors/<connector>/`, is the connector's documentation page. It renders the `docs/` tree and the README of the released tree, in the one ecosystem style, with in-page navigation. The connector's own Pages site holds redirects only. This standard fixes what the hub page renders, where the old addresses forward and what a connector repository may and may not carry. Rows: `PIPE-PAGES-R097`, `PIPE-PAGES-R102`, `PIPE-PAGES-R104`, `PIPE-PAGES-R120`, `PIPE-PAGES-R121`, `PIPE-PAGES-R123` and `PIPE-PAGES-R124`.

## The hub renders the documentation

The front site build reads each connector's released tree and renders its `README.md` and every Markdown page under `docs/` on `/connectors/<id>/`, in the page order of `mkdocs.yml` `nav` when it has one and alphabetical order otherwise. Each page is a section with the id `doc-<slug>`. The slug is the page path without `.md` and without a trailing `index`, joined by hyphens: `index.md` is `home`, `usage/install.md` is `usage-install`. A contents list in the page, and a list of the headings of the section in view, give in-page navigation for long documentation. The build never reads the default branch: a connector with no release shows no documentation section.

## Every repository, by default

The shared Pages workflow (`pages_pipeline.yml`) builds redirects only, for every repository that calls it, with no caller input. The front site registry says where a repository lives: `/connectors/<id>/` for a connector and `/projects/<id>/` for a project. `scripts/front_site_kind.py` reads the registry and prints the group, and a repository in neither group stops the build with `REPOSITORY_NOT_LISTED`. A project page renders the README and the `docs/` or `pages/` tree of the release tag, then the newest tag, then the default branch. A project with nothing to render stops the front site build with `PROJECT_DOCS_MISSING`. The workflow declares one input, `content_source`; a caller that passes any other input fails validation.

Every repository's Pages site also forwards `/spec-delivery/` and `/architecture/` to `/architecture/#repo=<repository>`, the repository's view in Canopy. Pipelines generates no delivery pages. A repository that does not call the shared workflow (its own Pages workflow) is listed in the rollout notes and changes its own workflow.

## The repository Pages site is a redirect

The connector's Pages build runs `scripts/connector_pages_redirects.py`. It writes one page for each old address (`usage/install/` forwards to `/connectors/<id>/#doc-usage-install`) and a 404 page that forwards to the hub page. It builds no documentation site and ships no stylesheet or script of its own. The hub rows that supply the design assets and the detail pages are `SITE-FRONT-R022` to `SITE-FRONT-R031` in the front site repository.

## The given name

A connector's name is the name it was given: its package name, which is also its repository name and its tool prefix (`demo-mcp`, `demo-connector`). The site never replaces it with the name of the system it connects. The system is named once, as a subtitle ("Connects <system>"), from the `system` field of the connector texts file. The package name in `pyproject.toml`, the `site_name` of the documentation configuration, the page heading and the registry `name` are the same string.

## The category

Each connector belongs to exactly one category, the domain the architecture explorer model places it in (`scripts/architecture_explorer/model.json`, node `conn.<key>`). There are nine: `media`, `infra`, `data`, `security`, `business`, `knowledge`, `home`, `finance`, `world`. The category sets the colour band of the page (`--cat-<key>` in the design tokens) and the breadcrumb. A connector the model does not place fails the build; there is no fallback category.

## What the hub publishes

The front site publishes one versioned asset set at `/assets/hub/v<major>/`: `tokens.css`, `shell.css`, `connector.css`, `shell.js`, `categories.json` and `manifest.json` (major, file list, sha256 of each file). Changes inside a major are compatible: they add or adjust tokens and rules and never rename a class or a token. A breaking change publishes `v<major+1>/` beside the old set.

## What a connector repository carries

| Item | Rule |
|---|---|
| `docs/` | The content directory (`docs`). It holds `index.md` and the pages named in `nav`. |
| `mkdocs.yml` | Only the manifest keys above. `site_name` equals the package name. `site_url` is `https://knuckles-team.github.io/<connector>/`. |
| `docs/index.md` | Is the designed home. No raw `<header>`, `<style>`, `<link>` or `<script>` element, no inline colour, no hex colour, no image or font from another origin. |
| `docs/stylesheets/extra.css` | The synced shared copy, byte-identical, or absent. No other stylesheet. |
| `.github/workflows/connector.yml` | The one caller of the connector pipeline, with the Pages inputs left at their defaults (`pages-enabled` true, content source `docs`). |
| `README.md` | Opens with the front-door header line. |
| `pyproject.toml` | `[tool.pipelines.connector]` carries `pages = "hub"` once the hub page renders the documentation; the connector-standard hook then runs the hub checks (`pages` member). `legacy` is transitional only: it is the default until the fleet has moved, and it ends with a hard cutover. |
| Repository settings | Pages enabled, source Actions, and the `github-pages` environment allows `v*` tags and `main`. An agent cannot change settings; the owner is given the list. |

## Checks

`python scripts/connector_pages_check.py <repository path>` (the logic is `pipelines_hooks/connector/pages.py`, which the `pages` member of the connector-standard hook also runs; the command adds CP006's comparison with the shared stylesheet and CP009's model lookup) returns one line per problem and exits 1 on any. Codes: `CP001` a presentation key in `mkdocs.yml`; `CP002` `site_name` differs from the package name; `CP003` `site_url` is not the connector's address; `CP004` no `docs/index.md`; `CP005` forbidden element, colour or foreign address in a page; `CP006` a stylesheet other than the synced one; `CP007` the caller workflow disables Pages or changes the content source; `CP008` the README does not open with the front-door header line; `CP009` the connector is not placed in a category by the explorer model.

`python scripts/connector_pages_check.py <repository path> --project` checks a project that is not a connector: `CP010` its `.github/workflows/pages.yml` is missing, does not call the shared `pages_pipeline.yml` or pins it to a ref other than `main`; `CP011` a stylesheet in `docs/` or `pages/`.

## Adoption steps for one connector

1. Branch `docs/connector-page-standard` from main. Read the repository's constitution and `AGENTS.md`.
2. Reduce `mkdocs.yml` to the manifest keys. Delete the theme, palette, favicon, social and stylesheet keys.
3. Make `docs/index.md` the designed home; remove raw HTML and colour from every page under `docs/`.
4. Add `pages = "hub"` to `[tool.pipelines.connector]`. Remove `mkdocs.yml` presentation keys and every stylesheet under `docs/`. Run `connector_pages_check.py` until it prints nothing.
5. Open the connector's hub page and read it at 1280 by 800 and 390 by 844, light and dark.
6. Run both hook stages. Commit with a `Spec:` trailer paragraph. Do not push.
7. Report: the branch head, the check output, the link check result, the repository settings the owner must change.

## The cutover

The `legacy` mode and the `connector_standard_enabled` input exist only for the transition. Every connector moves by step 4 above. `scripts/connector_pages_cutover.py <directory of connector checkouts>` prints each connector that still does not declare `pages = "hub"` and exits 1 while any does. When it exits 0, one change ends the transition: the `legacy` value, the `pages` key, the workflow inputs and the opt-in test in the `pages` member are removed, and the hub checks run for every connector. A connector without the standard then fails the hook and the preview. No legacy path is kept.
