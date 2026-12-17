---
name: pipelines-development
description: >-
  Guide changes to the pipelines repository itself: a shared gate, the
  pipelines-hook package, a reusable workflow, a template, the spec standard or
  a reference page. Use when you change that repository. Not for calling a gate
  from another repository, and not for any other repository.
license: MIT
metadata:
  author: Knuckles-Team
  version: '0.1.0'
---

# pipelines development

## Owns and does not own

pipelines owns the shared gates (`pipelines_hooks/`), the reusable workflows, their templates, the spec standard, the routing standard and the release rules for other repositories. Spec prefix: `PIPE-`.

Gate code stays generic. A product repository supplies its own policy through the documented TOML configuration. A gate that names one product belongs in that product. The skills that explain gate caps and shared-repository git practice live in universal-skills, not here.

pipelines is never released. Consumers reference it at `main`, so a merge is the delivery. Make no version bump and no tag.

## Setup

```bash
scripts/bootstrap.sh
```

It is idempotent. It needs uv 0.9 or newer, runs `uv sync --frozen` and installs the pre-commit and pre-push hooks from `.config/pre-commit.yaml`. Add `--scanners` to build the pinned native scanners. Without them the affected gates print `SKIPPED (<gate>)` locally and fail closed in CI.

## Run and test

```bash
uv run --frozen python -m pytest -q -n 4 tests/hooks/test_agent_contract.py
uv run --frozen pipelines-hook   # lists the gate IDs
uv run --frozen pipelines-hook spec
```

Run the tests of the module you changed. The full suite is large; leave it to CI.

## Gates

```bash
uvx pre-commit run --config .config/pre-commit.yaml --files $(git diff --name-only origin/main...HEAD)
uvx pre-commit run --config .config/pre-commit.yaml --all-files --hook-stage pre-push
```

Every gate exits 0 clean, 1 on findings and 2 when it cannot give a trustworthy verdict. Never bypass one with `--no-verify`, `SKIP=` or a suppression.

## Delivery contract

A row is delivered when it is fully implemented, wired to its production caller, every test level its test-spec names passes, the tests are bound to the row and the gates verify it. Full flow: `AGENTS.md`.

## Where things go

- A gate is a module under `pipelines_hooks/<area>/` with `main(argv) -> int`. Register it in `pipelines_hooks/cli.py` and the `.pre-commit-hooks.yaml` catalogue. Add it to the self-run config when pipelines should run it.
- Tests in `tests/` and `tests/hooks/`, each with a positive and an adversarial case, bound with `@pytest.mark.spec("PIPE-...")`.
- A workflow change in `.github/workflows/` needs its contract test.
- Requirements in `specs/`. Extend first: `git grep -n "<term>" -- specs`.
- Reference pages in `reference/`. `pages/` is generated; do not hand-edit it.
- A new root entry needs a line in `.config/repo-layout.toml`. This skill lives in `skills/pipelines-development`.

## Usual mistakes

- Running `uvx pre-commit run --all-files`. pipelines has no root `.pre-commit-config.yaml`; pass `--config .config/pre-commit.yaml`.
- Changing a hook but not its registry entry, catalogue line, self-run config and README example. The catalogue test holds them in lockstep.
- Making an ordinary gate depend on the network. Only release-only wheel readiness may reach the package index.
- Writing a version, a tag or a release note. pipelines has none.
- Writing rows by hand. Use `pipelines-hook spec add-row <family> <parent>` and replace every clarification marker.
- Staging with `git add -A`, using `git stash`, or editing a shared checkout. Use `git worktree add` from `origin/main` and stage explicit paths.
