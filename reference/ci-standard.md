# CI standard (shared pieces)

Pipelines owns the reusable parts of the fleet CI standard; each repository calls them at `@main`. The checks they run are the [gate standard](gate-standard.md).

- `gates_pipeline.yml`: one `gates` job. Pull requests run the caller's pre-commit file at the commit stage and the pre-push stage over `--from-ref/--to-ref`; a main push sets `all-files: true`. Then the affected-test subset from `pr-test-scope`. Inputs: `config`, `ci-config`, `test-scope`, `src-root`, `runner`, `rust`, `all-files`, `extra-manual-hooks`, `skip-hooks`, `setup-command`, `uv-cache-local-path`, `spec-hooks`, `timeout-minutes`. The optional `uv-cache-local-path` selects the setup action cache directory; an empty value preserves its default. Every input has a default. On `push` events the workflow adds `spec-trailers` to `SKIP`: trailers are a property of pull request commits and a squash merge does not carry them; pull request runs always enforce the hook.
- `gates_pipeline.yml` skips the pre-push `tests-fast` hook (and the deprecated `fast-tests` id) when `test-scope` is set, because its affected-test step runs the same subset without the local cap.
- `connector_pr_pipeline.yml` (PIPE-RELEASE-R011): the connector pull request workflow. It wraps `gates_pipeline.yml` with `config: .pre-commit-config.yaml`, `stages: pre-commit` and a 10-minute cap, then runs the affected unit tests. It never publishes. Input `sync-args` (default `--all-extras --all-groups`) sets the `uv sync --frozen` arguments for a connector whose extras cannot all build on a CPU runner. It is called through `connector_pipeline.yml` (below), not by a connector directly.
- `container_pipeline.yml` runs the published-wheel preflight (PIPE-RELEASE-R012.1) on each main-branch connector target before the builder, registry login or image build. It derives a sole connector distribution/module and the target package extra from reviewed HEAD, including a bare exact pin when MCP is supplied by a base dependency, includes the deterministic ontology files generated into release wheels, and refuses ambiguous identities, unavailable public evidence or untracked selected custom Dockerfiles. It then ends with a verification step (PIPE-RELEASE-R012). A connector release publishes the PyPI version and the `<version>-mcp` image, and the run fails when either is missing. The `release-standard` hook (PIPE-RELEASE-R013) warns when a connector lacks a tracked `docker/Dockerfile` or a central container job that can render the canonical file, or lacks an enabled `container_pipeline.yml` job; a selected custom Dockerfile remains tracked and caller-owned.
- Release speed (PIPE-RELEASE-R014 to R016). `container_pipeline.yml` reuses one named BuildKit builder (`ci-shared`) per runner pod instead of creating and removing one per job, replaces it when it will not boot, and prunes its local cache to 30 GB; the per-target registry `buildcache-*` tags stay. Wheel readiness proves the runtime profiles concurrently (at most four, declared order kept) and installs with `--no-compile`; the public-index, wheel-only and no-cache rules are unchanged. `publish-python-package` keeps uv downloads and managed interpreters in the runner tool cache.
- `main_pipeline.yml`: the main and release-tag workflow. Job `tests` runs the full suite; job `supply-chain` runs one dependency audit (`pip-audit` over the runtime lock, or `cargo deny check advisories` with `rust: true`); job `privacy` checks the tree against the caller's name list. Inputs: `test-scope`, `runner`, `rust`, `rust-manifest-path` (Cargo.toml directory layout other than the root), `backward-module` (`none` skips the import for a native-only wheel), `setup-command`, `timeout-minutes`. It never publishes; release workflows stay with each repository.
- `privacy_pipeline.yml` (PIPE-GATES-R016.42): one job that checks the tree against the caller's `PROHIBITED_IDENTITY_CATALOG` secret and runs nothing of that tree. `gates_pipeline.yml` and `main_pipeline.yml` call it, so a pull request, a push to main and a release tag are checked the same way. A caller passes the secret; without it the job says so and passes.
- `advisory_pipeline.yml`: the weekly advisory workflow. It runs the advisory `pipelines-hook` gates, codespell, vulture, bandit and any `extra-commands`, writes one Markdown report to the job summary and the `advisory-report` artifact, and never fails. Inputs: `gates`, `python-tools`, `extra-commands`, `scanners`, `runner`.
- Every workflow that also runs on a push to main uses `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`, never a bare `true`: a burst of pushes to main must not leave the commit without a completed run. This holds for check and smoke workflows as well as for build and publish workflows.
- Concurrency belongs to the caller: PR group `pr-<workflow>-<number>` cancels superseded runs (`cancel-in-progress: ${{ github.event_name == 'pull_request' }}`); main group `main-<workflow>` never cancels a running build, so only a queued main run is replaced by a newer push and every running main build reaches a verdict; release and pages groups never cancel. The workflow header carries the copyable block.
- Change scope (PIPE-RELEASE-R007.8 to R007.12): `gates_pipeline.yml` classifies every pull request with `pipelines-hook change-scope` and runs only the gates of the touched classes. The table below is the gate-to-class map. Main pushes, nightly runs and `all-files` runs are always `full`. A caller drops `paths-ignore`, so exactly one `gates / gates` check exists.
- `change_scope.yml` is the reusable classification job. A caller gates its own builds, journeys and container jobs on `needs.scope.outputs.scope != 'spec'`.
- `templates/workflows/gates-skip.yml` and every `*-skip.yml` companion are retired: the change scope replaces them, and a repository deletes its companion when it adopts the templates below. `gates-skip.yml` stays only as a template for a repository that has not migrated.
- `python_pipeline.yml` input `require-tag` (default `false`): when `true` the job fails before building unless the ref is a `v*` tag. A release workflow triggered by `push: tags: ['v*']` sets it.
- Hook `fast-tests` (pre-push): affected tests only, 120 s cap for the whole process group, workers by free cores, base where the own commits of the push start (after a rebase the fork point from `origin/main`).
- Local hooks follow the [pre-commit standard](precommit-standard.md): only fast checks at pre-commit and pre-push. The CI-only gates are in `.config/ci-gates.yaml`, and the `ci-config` input of `gates_pipeline.yml` runs them.

## Change classes and their gates

Each changed path falls in one class; the first matching row wins.

| Class | Paths | Gates on a pull request |
|---|---|---|
| `spec` | `specs/**` and `.specify/**`: requirements, spec, plan, tasks, test-spec, checklists, contracts, research, data-model, quickstart | Spec gate set only (below), on the touched files. |
| `ci` | `.github/**`, `.config/pre-commit*`, `.pre-commit-config.yaml` | Full pull request gate set. |
| `deps` | `uv.lock`, `pyproject.toml`, `Cargo.toml`, `Cargo.lock`, `package.json` and other lockfiles | Full pull request gate set. |
| `docs` | `docs/**`, `plans/**`, `**/*.md`, `LICENSE`, `mkdocs.yml` | Spec gate set only, on the touched files. |
| `python` | `*.py`, `*.pyi` | Every hook over the diff, then the `pr-test-scope` subset. |
| `rust` | `*.rs` | Every hook over the diff, the Rust toolchain and the crate subset. |
| `frontend` | `*.ts`, `*.tsx`, `*.js`, `*.css`, `*.vue`, `*.svelte`, `*.html` | Every hook over the diff and the caller's frontend jobs. |
| `other` | Any other path | Treated as code: every hook over the diff. |

The scope is `spec` when only `spec` and `docs` paths changed. It is `full` for a `ci` or `deps` path, a non-pull-request event, or an empty diff. Otherwise it is `code`.

The spec gate set is `spec` (spec standard, decomposition, status, trailers), `spec-analyze`, `spec-checklists`, `spec-contracts`, `constitution`, `ste-staged`, `public-surface`, `tracked-privacy`, `no-legacy-concepts`, `mermaid`, the whitespace, end-of-file, merge-conflict, large-file, YAML and JSON hooks, and link checks. A caller adds its own ids with input `spec-hooks`. On a `spec` scope every other hook id goes to `SKIP`. Build, tests, scanners, caller setup and manual hooks skip and log `not applicable: spec/docs-only change`.

## Required status check

The one required status check is the caller aggregate job `CI required` (job `ci-required`, `name: CI required`). It lives in the caller, because a check produced inside a reusable workflow is named `<caller> / <job>`. It runs `if: always()`, needs every PR job, fails when any needed job ended `failure` or `cancelled`, and passes when jobs were skipped by the change scope. A repository's ruleset requires only `CI required`; `gates / gates` is the older name and is replaced once a repository's first green `CI required` exists.

- `templates/workflows/ci.yml` is the standard caller: `pull_request` (main), `push` (main), nightly `schedule` and `workflow_dispatch`; caller-side concurrency as above; job `gates` (`gates_pipeline.yml`, no `with:` block), job `full` (`main_pipeline.yml` with `backward-python: "3.12"`, never on pull requests), a commented slot for repository-specific jobs gated on `change_scope.yml`, and `ci-required`. Pull requests run Python 3.14 only; 3.12 runs on main and nightly through `backward-python`.
- `release.yml` never runs on `pull_request`: tags (`v*`) and `workflow_dispatch` only. Anything a PR needs belongs in `ci.yml`.
- Prose lint (`ste-staged`, `ste-advisory`) is advisory everywhere and never part of `CI required`.
- `scripts/apply_repo_ci_settings.sh [--dry-run] <owner/repo>` sets `allow_auto_merge`, `delete_branch_on_merge` and the "Main integrity" ruleset (deletion, non-fast-forward, required check `CI required` only). It first admits the repository to the self-hosted runner group (`PIPE-GATES-R116`; the ruleset audit lists any connector repository outside it), then, idempotently, refuses to touch the settings until the default branch has a completed successful `CI required` check run. The orchestrator runs it per repository after that first green run, never before.

## Connector pipeline

A connector carries ONE workflow, `.github/workflows/connector.yml`, copied from `templates/workflows/connector.yml`. It replaces the old per-repository `connector-pr.yml`, `pipeline.yml`, `pages.yml`, `org-site.yml` and `sdk-rebuild.yml` (PIPE-RELEASE-R018). Every connector pipeline change is a change to `.github/workflows/connector_pipeline.yml` in pipelines.

| Event | Jobs |
|---|---|
| `pull_request` (main) | `pr` (`connector_pr_pipeline.yml`: gates, affected tests, image check), Python 3.14 only |
| `push` to main | `org-site` (`notify_org_site.yml`, so spec updates reach the architecture page) and `main` (`main_pipeline.yml`, backward Python 3.12). For a new version also `release-plan`, `release-judge`, `release-gates` when needed, `release-answers` (the checks of the connector SDK, 0.18.0 or newer) and the publish jobs |
| `push` of a `v*` tag | `publish-pypi` (`python_pipeline.yml`, `require-tag`), then `publish-docker` (`container_pipeline.yml`), and `publish-pages` (`pages_pipeline.yml`) |
| `schedule`, `repository_dispatch` (`sdk-release`), `workflow_dispatch` | `sdk-rebuild` (`connector_sdk_rebuild_pipeline.yml`) |

- A `v*` tag publishes: a pushed one, or the one the green main run of a new version creates (PIPE-RELEASE-R018.3).
- Bring a new version through a pull request. A version pushed straight to main, or a tag pushed on a commit that no pull request with a version change brought, meets the full gates on every file before it is built (PIPE-RELEASE-R018.4). A finding then stops the release.
- The caller declares `permissions: {}` and grants `contents: write`, `pages: write` and `id-token: write` to the one `pipeline` job (no `pull-requests` or `checks`); the central workflow is `contents: read` at the top and grants write only to `publish-pypi` (`contents`) and `publish-pages` (`pages`, `id-token`). Secrets are passed by name (`PYPI_API_TOKEN`, `DOCKER_*`, `org_site_app_id`, `org_site_app_private_key`); `secrets: inherit` is refused (SC-GHA-006).
- The required check is the caller job `CI required` (it needs `pipeline`; skipped routes pass). The central workflow carries its own `CI required` aggregate over the routed jobs.
- A connector keeps its documentation under `docs/` and sets no `pages-content-source` override: the workflow default is the convention, and the connector scaffold emits `docs/` (`PIPE-GATES-R117`).
- Per-connector differences are `with:` inputs of the caller job, all defaulted: `runner`, `test-scope`, `sync-args`, `skip-hooks`, `backward-python`, `python-connector`, `render-connector`, `runtime-profiles`, `role-contract`, `web-assets`, `container-enabled`, `pages-enabled`, `pages-content-source` (default `docs`), `pages-spec-dashboard-config` (default `.github/spec-dashboard.json`).
- The `github-pages` environment needs a deployment policy for the tag pattern `v*`: `gh api -X POST repos/Knuckles-Team/<repo>/environments/github-pages/deployment-branch-policies -f name='v*' -f type=tag`.
- A custom `docs.yml` (`mkdocs gh-deploy`) is deleted with the old callers; Pages comes from `pages_pipeline.yml`.

## Agent contract

Every repository gives a cold agent the same setup and the same orientation (PIPE-CONNSPEC-R175 to R177):

- `scripts/bootstrap.sh` is idempotent and non-interactive. It installs a current uv (via `pip install --user`, never a piped network installer: SC-INSTALL-001), the Python pinned in `.python-version` (default 3.14), runs `uv sync --locked` (plain `uv sync` until the repository has a `uv.lock`), installs the pre-commit and pre-push hooks, and prints the gate command. A repository with extra setup (sibling pins, native builds) extends the script and keeps these steps.
- `AGENTS.md` carries the block between `<!-- agent-contract:start -->` and `<!-- agent-contract:end -->`. The block states the **Owner boundary** (with a link to [ecosystem boundaries](ecosystem-boundaries.md)), **Setup** (`scripts/bootstrap.sh`), **Gates** (`uvx pre-commit run --all-files`), **Commits** (Spec trailer, assisting-agent `Co-Authored-By:` trailer, explicit staging, own Git identity) and a link to the [organization AGENTS.md](https://github.com/Knuckles-Team/.github/blob/main/AGENTS.md). The text is tool-neutral. Content outside the markers belongs to the repository. `CLAUDE.md`, where present, only imports `@AGENTS.md`.
- The pre-push hook `agent-contract` flags a missing `scripts/bootstrap.sh` or one that trips SC-INSTALL-001/002, a missing `AGENTS.md`, or a missing or incomplete block. It warns (exit 0) until the fleet has converged; `--strict` blocks.

## Pre-commit hook environments

- A job that saves the hook cache runs `pre-commit gc` before the save, so environments of an older shared-gate commit are dropped and the cache holds only the current set. A pull request runs the hooks and the tests as parallel jobs, so neither carries the other's time; the audit lists any workflow that runs a hook id its repository's config does not select (`scripts/audit_hook_refs.py`).
- Every CI job that runs `pre-commit run` restores, installs and saves the hook environments in `~/.cache/pre-commit` the way `gates_pipeline.yml` does: resolve the shared hook revision (pipelines `main` sha, `git ls-remote`), `actions/cache/restore` with key `pre-commit-<os>-<arch>-<hash of the configs>-<pipelines main sha>` and restore-keys `<key>-partial-` then `pre-commit-<os>-<arch>-<hash of the configs>-`, drop the stale shared-hook rows from `db.db` when the matched key is from an older sha, then `pre-commit install-hooks` per config as its own step (`id: hook-install`), then `actions/cache/save` on success when `cache-hit != 'true'` and a `-partial-<run_id>-<run_attempt>` save when the install failed or was cancelled.
- A repository whose shared hooks are pinned by SHA in CI omits the revision and stale-drop steps.
- The job that runs on `main` must save the cache, so pull requests restore it; two jobs that run the same config use the identical key.
- No job sets a per-run `PRE_COMMIT_HOME`: a unique store is never reused.
- A self-hosted runner may mount a persistent host directory and name it in `CI_CACHE_ROOT`. `gates_pipeline.yml` then keeps the hook store and the uv cache there and skips the cache actions (PIPE-RELEASE-R007.15). The runner deployment owns the mount.
- `tests/test_precommit_cache_contract.py` fails a workflow job that runs `pre-commit run` without a `~/.cache/pre-commit` restore and an `install-hooks` step. Reusable-workflow callers are exempt.

## Attested local gate

The owner may validate a pull request on its own build hosts instead of waiting for hosted runners (PIPE-RELEASE-R029.1).

- The local run reads the repository's own CI shape and runs all of it on the exact commit: the pre-commit configs and stages, the CI-only config, the full test suite, the type checks and the Cargo checks.
- A pull request run tests the merge of the head with the base, as a hosted pull request run does.
- A failing test counts as environment noise only when the same test also fails on the base commit. Any other failure is red.
- A green run posts the commit status `CI required` with state `success` on the head commit. Its description summarises the evidence.
- The run comments the full evidence on the pull request: each check, its result, its time and every noise failure.
- The owner account then merges with `gh pr merge <n> --squash --admin --match-head-commit <head>` and cancels the hosted runs of that pull request.
- The owner account holds a pull-request bypass on each repository's main integrity ruleset. So the merge lands even when a hosted `CI required` check has already failed: a success status does not override a failed check run. A direct push to main still needs the status. Deletion and non-fast-forward stay blocked.
- Cancel the hosted runs only after the merge. A cancelled run makes the aggregate `CI required` job conclude failure.
- Status and comment text name no host, private domain or local path. The host map stays in the private operations overlay.
- Main still runs the full hosted CI after the merge. A red main is fixed forward.

## Auto-merge and releases (keep it simple)

- Each repository allows auto-merge, and its main ruleset requires a pull request plus the single check `CI required`, and blocks force-push and deletion.
- The PR author enables auto-merge (`gh pr merge <n> --auto --merge`). GitHub merges once `CI required` is green. No workflow merges, and no workflow holds a merge or push token.
- A pull request that the platform opens for a delivery follows the same rule. No workflow, template or platform principal holds a merge or push token, and none calls `gh pr merge`, the `enablePullRequestAutoMerge` mutation or the merge-when-pipeline-succeeds request. Only the owner arms auto-merge on a platform pull request: the platform arms it under an owner approval receipt bound to the head commit (ARBORA-OPS-R896.10), and the engine decides the arm or disarm verdict (MEDULLA-SDLC-R019.10). Every gate job runs unchanged for it: no gate job is conditioned on the actor or the author, a head commit with a CI-skip marker leaves `CI required` absent so the ruleset blocks the merge, and the main ruleset holds no `bypass_actors` entry (PIPE-GATES-R016.116.2).
- A pull request title or body never holds a CI-skip marker (`[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]`, `[actions skip]`). The shared `gates_pipeline.yml` job `ci-skip-marker` fails the pull request, so `CI required` fails. A squash merge takes its subject from the title, and a marker commit runs no workflow: no Pages deploy and no release.
- `scripts/audit_ruleset_conformance.py` (workflow `ruleset_audit.yml`, daily) lists every registered, non-archived repository whose main does not require exactly `CI required` or whose auto-merge is off. It fails the run with the list and never changes a repository. `EXCLUDE` holds a skipped repository and its reason.
- A release is a `v*` tag pushed by a maintainer. The tag runs the publish jobs (PyPI, Docker, Pages). Main pushes run CI and the org-site notify only.
- Nothing publishes on red CI. An attested local gate on the exact commit, with its evidence recorded, counts as that commit's green CI. A maintainer may then publish it from a local build ([local release](python-release-readiness.md#local-release), PIPE-RELEASE-R029.2).

### The release train (PIPE-RELEASE-R034)

Small frequent releases replace the big gated cut. A release never batches more than one week of main: the weekly cadence keeps every cut inside one week, and the lane refuses an unreleased window older than `max-unreleased-days` (default 8) instead of silently batching it. A recorded decision can widen the limit explicitly.

- **Pre-release on every fully-green main run.** A distribution whose CI is fully green on a main push flows a deterministic PEP 440 dev pre-release `X.Y.Z.devN` — N the commits since the last tag, the base the next stable cut would compute from the same conventional-commit kinds — built from that run's artifacts. A publisher uploads exactly the artifacts the green run built, without rebuilding: a second build is a second verdict. Consumers opt in explicitly (an exact pin or `--pre`); nothing resolves to a dev release by accident. A red, partial or skipped run publishes nothing. The computation lives in `scripts/release_train_version.py` (`kind`, `next`, `dev`); the consumer's dev stamp passes the printed version to `autoversioner set` without `--commit` or `--tag`; it writes the semver spelling where a manifest requires it.
- **A stable release promotes a validated SHA.** The stable workflow takes a SHA whose full CI is green and publishes that SHA's release. The version is a single source read at build time. Where the version is provably absent from compiled bits, promotion re-stamps only package metadata, verified by hashing the compiled extension or binary before and after. Where the version is baked into compiled bits, the distribution says so and rebuilds that one distribution from the same SHA, proving byte-equivalence of everything else — the stable artifact's delta against the validated dev artifact is limited to the version-bearing members, and every other member is byte- or substitution-equal.
- **The weekly cut.** A scheduled weekly workflow cuts a stable release from the newest fully-green tip of the branch with unreleased changes: it bumps the kind from the conventional commits with `autoversioner`, generates release notes, pushes the bump commit, waits for its CI green, pushes the `v<version>` tag only after that verdict, and opens nothing for the owner to do. A cut is refused if the SHA's CI was not fully green, if the branch moved after selection, or if the window is older than the batch limit. The lane is one reusable workflow, `.github/workflows/release_train.yml` (`on: workflow_call`), that consumers call at `@main`; arbora, scion-sdk and meristem adopt it by reference.
- **Publishing rides on the workflow identity.** Publishes go through trusted publishing — the index verifies the workflow's OIDC identity — never a stored long-lived token. A re-run skips what the index already serves, so a retry is safe. The lane declares no secret and never bypasses main integrity: a bump push the branch ruleset refuses stops the cut with a report.
