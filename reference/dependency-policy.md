# Dependency policy: one version, always the newest, declared once

Every package the ecosystem uses has one version across all repositories, that version is the newest
release, and a package two or more repositories use is declared once, in `scion-sdk`. The gates are
`PIPE-GATES-R109` (`DEP_NOT_CENTRALIZED` at commit time, `DEP_VERSION_DIVERGED`, `DEP_NOT_NEWEST` and
`DEP_EXTRAS_STALE` in the scheduled audit).

## The three rules

**(a) One version per dependency.** No two repositories resolve or pin different versions of the same
package. The resolved version is the one in the lock: `uv.lock` for Python, `pnpm-lock.yaml` for
JavaScript. A package that two locks resolve at different versions is `DEP_VERSION_DIVERGED`.

**(b) The newest release, never pinned back.** A shared package takes the highest version that every
consumer accepts, and that is the newest release. When a consumer cannot take it, the consumer is
fixed (ported) to the new release. A cap, an exact pin or an override that holds a package below its
newest release is not a fix. A package resolved below the newest PyPI or npm release is
`DEP_NOT_NEWEST`.

**(c) Declared once, in scion-sdk.** `scion-sdk` declares the shared packages as extras grouped by
capability and carries its base dependencies. A consumer takes them through `scion-sdk[<extra>]` and
does not declare them.

## What is shared and what stays local

- **Shared:** a package declared by two or more ecosystem repositories, in `[project].dependencies`,
  an optional extra, a dependency group or a uv `override-dependencies`, `constraint-dependencies` or
  `dev-dependencies` list. A shared package has one home, either the `scion-sdk` base install or exactly
  one extra, and the home is in `scion-sdk`'s `[project]` tables.
- **Local:** a package only one repository declares. It stays in that repository's `pyproject.toml`
  (or `package.json`) with the newest release as its floor. When a second repository starts using it,
  it becomes shared: the second change moves it into the right `scion-sdk` extra and both repositories
  drop it.
- **Ecosystem packages** (`scion-sdk`, `medulla`, `meristem`, `arbora`, `universal-skills`, the
  connectors) are versioned by their own releases and are not extras. Rule (a) still applies to the
  version they resolve at.
- **Exempt from rule (c):** `scion-sdk` itself; `medulla`, which `scion-sdk` depends on and so cannot
  depend on it; and `pipelines-hooks`, which installs into the environment of every repository.

## How a consumer opts into an extra

1. Find the package in `pipelines_hooks/core/sdk_extras.py` (`SDK_EXTRAS` maps a package to its extra,
   `SDK_BASE` lists the base install). The gate finding names it as well: `depend on scion-sdk[testing]`.
2. Add the extra to the consumer's `scion-sdk` requirement, for example
   `"scion-sdk[mcp,server]>=0.15"` in `[project].dependencies`, or `"scion-sdk[testing]"` in a
   dependency group. The floor of `scion-sdk` is the release that first declares the extra.
3. Delete the consumer's own requirement for the package, and any `override-dependencies` entry for it.
4. Relock. The lock then resolves the package at the version the extra declares.

A package that no extra carries yet is added to the right extra in `scion-sdk` first, with its
`SCION-CENTRALIZED-CAPABILITIES` row, and to `sdk_extras.py` in the same train.

## The gate

`sdk-conformance` (the commit-time hook, rule R040) and `supply-chain` (the blocking post-land gate)
run one rule over a repository's `pyproject.toml`, covering dependencies, extras, dependency groups and the uv override, constraint and dev lists. The table comes from the installed `scion-sdk` when there is one, else from the committed copy. A package that `SDK_EXTRAS` or `SDK_BASE` names and
that the file declares directly is `DEP_NOT_CENTRALIZED`, with the extra to use. One finding is printed
per package.

The rule is staged. Until `CENTRALIZED_BLOCKING_FROM` (2026-12-18) a finding is a warning and the gate
passes. From that date, or earlier with `PIPELINES_DEPS_BLOCKING=1`, a finding fails the gate. Python is
covered. A `package.json` check waits for a JavaScript counterpart of `scion-sdk`; there is none, so
JavaScript repositories are covered by the scheduled audit only.

## The audit

`.github/workflows/dependency_audit.yml` runs `scripts/dependency_audit.py` weekly. It reads `uv.lock` and
`pnpm-lock.yaml` from the default branch of every non-archived repository in the organization registry,
batching repository metadata into GraphQL requests and reading each lock with one contents request
(about 100 requests for 90 repositories; the run refuses to exceed a fixed ceiling and never polls). It
compares each package with the newest PyPI or npm release and keeps one open issue (label
`dependency-audit`) up to date with the tables `DEP_VERSION_DIVERGED` and `DEP_NOT_NEWEST`, plus
`DEP_EXTRAS_STALE` when `sdk_extras.py` and the published `scion-sdk` disagree.

## The exception path

Only a hard incompatibility is an exception: an upstream release that cannot be satisfied together with
the newest version of a shared package (for example an exact pin or an upper cap in a third-party
package). Record it in the consumer's `research.md` under `## Dependency exceptions`, one line per
package, the package in backticks and the upstream issue link on the same line:

```
## Dependency exceptions

- `cryptography`: capped below 51 by an upstream release, https://github.com/example/project/issues/123
```

The gate honors exactly those lines. A package named without a link, a link outside the section, a
comment in `pyproject.toml`, a changelog note or a silent pin is not an exception, and the finding stays.
Remove the line when the upstream issue closes.
