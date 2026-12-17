# The README front-door header

Every repository README opens with one header line: the three pointers that take a reader or an agent from the repository to the ecosystem around it. The standard is owned by this repository (`Spec: PIPE-PAGES-R070`); the check gate is `pipelines-hook front-door-header`, published as the `front-door-header` pre-commit hook.

## The header line

The first content block after the title carries three pointers, each as a badge or a link:

1. **Pages** — the repository's own Pages site: `https://knuckles-team.github.io/<slug>/`.
2. **Canopy** — the repository's view of the ecosystem map, at its deep link: `https://knuckles-team.github.io/architecture/#repo=<slug>`.
3. **Org** — the organization front door: `https://knuckles-team.github.io/`.

`<slug>` is the repository's GitHub slug. The old organization site under `/.github/` is retired; a header that still links it fails with `retired-address`. The order is Pages, Canopy, Org. The gate reads the identity from the local git configuration (origin, else the sole remote); an unknown or ambiguous identity fails closed with exit 2, and no caller flag selects an exception. A missing README is exit 2 (`no-readme`); a header without a pointer is exit 1 and names it (`missing-pages`, `missing-canopy`, `missing-org`).

## Example

```markdown
# Example Repository

[![Pages](https://img.shields.io/badge/pages-knuckles--team.github.io/example--repository-blue)](https://knuckles-team.github.io/example-repository/) [![Canopy](https://img.shields.io/badge/canopy-example--repository-green)](https://knuckles-team.github.io/architecture/#repo=example-repository) [![Org](https://img.shields.io/badge/org-knuckles--team-lightgrey)](https://knuckles-team.github.io/)
```

Plain links count the same as badges:

```markdown
# Example Repository

[Pages](https://knuckles-team.github.io/example-repository/) · [Canopy](https://knuckles-team.github.io/architecture/#repo=example-repository) · [Organization](https://knuckles-team.github.io/)
```

## Regeneration across a fleet

The header is mechanical: one line per repository, derived from the repository slug. To regenerate the header of every repository in a workspace, rewrite the first content block after the title with the three pointers above. The organization catalogue lists every repository with its Pages and GitHub links, and Canopy opens each repository at its part through the same `#repo=<slug>` deep link.
