# Shared TypeScript lint preset contract

This contract is the shared lint baseline that every frontend repository composes into its
own ESLint flat config. It is a standard, not a package: pipelines publishes the text, and
each consumer owns the enforcement wiring in its `eslint.config.ts`. The contract adds no
published hook id; enforcement runs inside each consumer's own lint toolchain (pre-commit
hook, CI lint step).

## How a consumer composes this contract

1. Keep one flat config per repository. Order the blocks from general to specific: core
   recommended rules, the type-checked baseline, the stylistic baseline, the repository
   style guide, the accessibility set, the boundary blocks, the rule-family blocks, the
   test-file relaxation blocks, and formatting-compatibility blocks last.
2. A later block replaces an earlier one for the same files and the same rule. Repeat every
   pattern a file scope needs; a block that silently drops an earlier pattern is a defect.
3. Every clause below is binding. A consumer that cannot meet a clause today records a
   transitional severity with a measured finding count and a reviewed ledger (see
   "Accessibility" and "Named exports"). A consumer never invents a private severity, a
   suppression list or a baseline file.

## Baseline

The consumer applies the strict type-checked ruleset of `typescript-eslint` (with its
stylistic counterpart) at `error` on production files. Type-aware analysis is mandatory:
the baseline's value is in the rules that need type information. The rules that name this
baseline, by capability:

| Capability | Rule as enforced | Requirement |
|---|---|---|
| Floating promises | `@typescript-eslint/no-floating-promises` | Every promise path is awaited, explicitly voided or handled. |
| Explicit `any` | `@typescript-eslint/no-explicit-any` | Production code declares types; `any` is refused. |
| Type-comment suppression | `@typescript-eslint/ban-ts-comment` | `@ts-ignore`, `@ts-expect-error` and `@ts-nocheck` are refused without an approved, reasoned justification. |
| Unsafe boundaries | `@typescript-eslint/no-unsafe-assignment`, `no-unsafe-member-access`, `no-unsafe-argument`, `no-unsafe-call`, `no-unsafe-return` | Values crossing an untyped boundary are narrowed before use. |

Test and end-to-end files may relax the baseline only by declaring the relaxation and its
reason inside the config, scoped to the test files. Production files keep the baseline
unchanged. A relaxation block whose `files` scope names production files fails this clause.

Proof: a fixture carrying a floating promise, an explicit `any` and a `@ts-ignore` fails the
consumer's lint; the clean fixture passes. The consumer's lint test carries the pair.

## Accessibility

The consumer enables the recommended accessibility rule set (`eslint-plugin-jsx-a11y`) with
every rule the set enables. No rule is disabled to quiet a count, and no baseline file is
kept.

- New code is held at `error`.
- Existing debt is measured: the consumer records the finding count per rule. While debt
  remains, a downgraded rule stays enabled and visible on every run; its warnings are
  reported, never suppressed.
- The debt moves through a reviewed ledger: one entry per rule, each naming an owner and a
  review-by date. The ledger fails when debt joins it and when listed debt starts passing.
- The flip from `warn` to `error` is a burn-down lane that lands when the measured debt
  reaches zero. A self-updating baseline that shrinks with the debt is refused
  (constitution Article XII: no ratchets and no suppressions).

## Boundaries

Every frontend repository declares its boundary classes: the import paths, globals,
properties and syntax the repository refuses. Each class is enforced with
`no-restricted-imports`, `no-restricted-globals`, `no-restricted-properties` or
`no-restricted-syntax`, and each refusal message names the owning layer and the spec row
that owns the boundary. A message never names an external project.

The pattern shape is a group plus a message, for example:

```ts
{ group: ['<forbidden-module-glob>', '<forbidden-module-glob>/*'], message: '<owning layer> owns <capability>; this layer imports nothing from it.' }
```

Typical boundary classes, non-exhaustive: data-layer modules reachable only through the
served door; engine or scene internals of a package the host embeds; DOM globals in headless
code; Node built-ins in browser code. The city frontend's boundary blocks
(`eslint.config.ts` of the `arbora-city` repository) are the pattern's worked shape in this
fleet.

Proof: a fixture importing a forbidden class fails the lint with the owning-layer message;
the clean fixture passes.

## HTML rendering safety

`react/no-danger` is enabled at `error` on every component file: the raw HTML injection
point (`dangerouslySetInnerHTML`) is refused.

- Markdown and HTML strings render only through an approved renderer component that
  sanitizes. A component never takes a raw HTML string from a served response, storage or a
  URL and injects it.
- Where a sanitizer is required by the product, the consumer proves the sanitized path with
  a render test: a known-bad raw string never reaches the DOM.

Proof: a fixture JSX carrying `dangerouslySetInnerHTML` fails the lint; the approved
renderer fixture passes.

## Effect cleanup

An effect (`useEffect` or `useLayoutEffect`) that registers an event listener, a
subscription or a timer returns a cleanup that removes the registration: the timer is
cleared, the listener removed, the subscription unsubscribed or closed.

- Enforcement: the consumer enables a cleanup rule at the agreed severity — a plugin rule or
  a repository ESLint rule keyed on behaviour. An effect callback that registers without
  returning a cleanup is reported at the registration.
- Runtime companion: static analysis cannot see through a custom hook, a re-export or a
  type-level indirection. Every consumer documents and runs a leak test for its
  listener-owning hooks: mount the component, unmount it, assert the registration is gone.
  The runtime check accompanies the rule; the rule alone does not close the gap.

Proof: a fixture effect that registers without a cleanup fails the rule; a fixture that
registers and returns a cleanup passes.

## Named exports

A module exports named symbols. A default export is refused, in the declaration form
(`export default ...`) and in its re-export forms.

- Enforcement: the consumer restricts the default-export syntax at the agreed severity.
- Existing debt: where default exports exist, the clause starts at `warn` with a measured
  finding count, and a burn-down lane flips it to `error` through the same reviewed ledger
  as accessibility. A suppression list of exempt files is refused.

Proof: a fixture carrying `export default` is reported; a fixture with named exports passes.

## Proof rules

These rules bind every clause above, in this repository and in every consumer.

1. **Known-bad proof.** Before a consumer trusts a green run, it proves the clause fails on
   a known-bad input: construct the violation, watch the lint report fire, then remove it.
   The consumer's lint test carries the fixture pair — the bad fixture fails, the clean
   fixture passes.
2. **Universe statement.** Every run states the files it scanned (the globs and the count).
   A run that scans an empty universe fails; it never passes silently.
3. **Behaviour keys.** Rules key on behaviour, not on byte offsets, line numbers or symbol
   names. A rule fires because the code does the violating thing, wherever it lives.
4. **No suppressions.** No self-updating baselines, no exemption lists, and no rule-disable
   comments without a reviewed, reasoned, per-line justification (constitution Article XII).

## Rollout and deferrals

- Enforcement point until a shared preset package exists: each consumer's ESLint config. A
  shared package or a config-conformance hook is a future lane; this repository owns no
  package lane, and the blocking-check budget stays eight.
- Deferred by design, as follow-up lanes: design-token enforcement for the styling clause
  family; the accessibility `warn`-to-`error` burn-down in the first consumer; wiring a
  second consumer; deprecated-API and function-style rules, which stay per-repository.
- Amendment: this document is extended in place. A consumer keeps no private copy and no
  divergent severity without a ledger entry that names an owner and a review-by date.
