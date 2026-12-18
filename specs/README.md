# Pipelines specifications

These specs follow the ecosystem [spec standard](https://github.com/Knuckles-Team/pipelines/blob/main/reference/spec-standard.md): one owning spec per capability, extend an existing spec before creating one, audits and reviews land in the owning spec, one ID and title form, one file set. The `spec-standard` gate enforces it.

This directory is the public build contract for pipeline-owned Arbora ecosystem work. Each feature has `spec.md` (outcome), `plan.md` (architecture), `test-spec.md` (proof), and `tasks.md` (work order). `requirements.md` defines every requirement ID the spec owns. `status.json` is generated and records the state. It carries a `requirements` array, one entry per requirement ID, with its own `delivery_state` and evidence. Start from the templates in `.specify/templates/`. A proposed spec does not claim its behavior has landed.

| Spec | Requirement | Owner boundary |
|---|---|---|
| [design-language](design-language/spec.md) | PIPE-DESIGN-R001 | One glass design language across six surfaces |
| [ecosystem-pages-parity](ecosystem-pages-parity/spec.md) | PIPE-PAGES-R001 | Shared Pages parity and release receipt |
| [ordered-digest-release](ordered-digest-release/spec.md) | PIPE-RELEASE-R001 | Shared CI/release orchestration |
| [commit-identity-governance](commit-identity-governance/spec.md) | PIPE-IDENTITY-R001 | Commit author/committer identity allowlist enforcement |
| [connector-spec-delivery](connector-spec-delivery/spec.md) | PIPE-CONNSPEC-R001 | Spec-delivery standard and per-connector rollout |
| [shared-validation](shared-validation/spec.md) | PIPE-VALIDATION-R001 | Bounded offline repository validation |
| [ts-lint](ts-lint/spec.md) | PIPE-TS-LINT-R001 | Shared TypeScript lint preset contract for frontend repositories |
| [spec-readiness](spec-readiness/spec.md) | PIPE-READINESS-R001 | The thick-spec readiness gate of the spec standard |
| [gates](gates/spec.md) | PIPE-GATES-R001 | Pre-land versus post-land split of the blocking gates, the auto-revert and fix-forward policy, and gate runs against the engine tree |
| [alert-rules](alert-rules/spec.md) | PIPE-ALERT-RULES-R001 | Alert rules as data and lifecycle monitoring signals |

States are `SPECIFIED`, `LANDED`, and `VERIFIED`; see the [spec standard](../reference/spec-standard.md#states).

These specs follow a specify, plan, and tasks lifecycle and add explicit test and status artifacts. The [constitution](../.specify/memory/constitution.md) governs contributions. Each cross-repository owner retains a self-contained local spec. Contributors can use [speckit-specify](https://github.com/Knuckles-Team/universal-skills/tree/main/universal_skills/skills/speckit-specify), [speckit-analyze](https://github.com/Knuckles-Team/universal-skills/tree/main/universal_skills/skills/speckit-analyze), and [arbora-development](https://github.com/Knuckles-Team/arbora/blob/main/arbora/skills/arbora-development/SKILL.md).

Run `python scripts/check_public_specs.py` to validate local structure, status, ownership, links, and private-reference exclusions without network or a live environment.

- [`PIPE-DESIGN`](design-language/spec.md) — One glass design language across six surfaces
- [`PIPE-IDENTITY`](commit-identity-governance/spec.md) — Commit author identity governance
- [`PIPE-CONNSPEC`](connector-spec-delivery/spec.md) — Connector spec-delivery rollout
- [`PIPE-PAGES`](ecosystem-pages-parity/spec.md) — Ecosystem Pages parity and release receipt
- [`PIPE-READINESS`](spec-readiness/spec.md) — Spec readiness
- [`PIPE-RELEASE`](ordered-digest-release/spec.md) — Dependency-ordered digest release orchestration
- [PIPE-VIDEO — Repo onboarding video](repo-onboarding-video/spec.md)
- [`PIPE-TS-LINT`](ts-lint/spec.md) — Shared TypeScript lint preset contract for frontend repositories
