# PIPE-CONNSPEC — Research

Fill every section before the spec is READY. A section holds at least one real line; a bracketed placeholder or TBD counts as empty. `pipelines-hook spec-standard` checks the structure (PIPE-READINESS).

## Grounding

Every caller, entry point, data store, contract, existing row and cross-repo row the change touches, each with a `file:line` or a row ID.

- Caller: the touched-proof gate calls `ensure_pin` before any build (`pipelines_hooks/formal/gate.py:123`); provisioning lives in `pipelines_hooks/formal/provision.py`, which today downloads the launcher's shell installer from its canonical URL (`pipelines_hooks/formal/provision.py:27`) and runs it under a shell interpreter.
- Entry point: the pre-push hook `formal-proofs`, the reusable workflow `.github/workflows/formal_proofs.yml`, and `scripts/formal_setup.py:42` (the same establish-or-verify path as a command line).
- Data store: the pin `formal/toolchain.toml:19` (release string plus a sha256 of the release-name string, `formal/toolchain.toml:20`) and the verdict registry `formal/proof-registry.json`, whose staleness is `is_current` (`pipelines_hooks/formal/registry.py:67`).
- Existing rows: `PIPE-CONNSPEC-R191.1` (the typed formal field and the pin schema every formal check reads) and `PIPE-CONNSPEC-R191.2` (proof-bound VERIFIED and the provisioning mechanism); the refusal taxonomy (`FORMAL_TOOLCHAIN_MISMATCH`, `FORMAL_TOOLCHAIN_MISSING`, `FORMAL_PROVISION_FAILED`, `FORMAL_CHECK_FAILED`) is one taxonomy named in `pipelines_hooks/formal/toolchain.py` and `pipelines_hooks/formal/gate.py`.
- Bound tests: `tests/hooks/test_formal_proofs.py:138` and `:159` plant the provision and refusal decision tree against fake homes and fake executables without a real toolchain; `tests/formal/support.py` provisions the real toolchain for the model tests through the same mechanism.
- Upstream release shape: the launcher project (elan) publishes one self-contained installer binary per platform — a tar.gz on the three unix platforms, a zip on Windows — and the prover project (lean4) publishes one archive per platform, a zip on every platform, carrying a wrapped `bin/` tree with the prover and its build tool. Neither release publishes checksums: the release asset lists of both projects (retrieved 2026-12-12) hold no checksum asset. The rows that own these archives as pinned data are `PIPE-CONNSPEC-R191.1` and `PIPE-CONNSPEC-R191.2`.

### Digest provenance

Each digest in `formal/toolchain.toml` is the sha256 of the asset bytes listed here. Neither release publishes checksums (A-1), so every value was computed from the downloaded asset itself; the assets come from the launcher release `v4.5.0` (`https://github.com/leanprover/elan/releases/download/v4.5.0/<asset>`) and the prover release `v4.37.0-rc2` (`https://github.com/leanprover/lean4/releases/download/v4.37.0-rc2/<asset>`), all retrieved 2026-12-12.

| Platform key | Role | Asset name | Bytes |
|---|---|---|---|
| `linux-x86_64` | bootstrap | `elan-x86_64-unknown-linux-gnu.tar.gz` | 5350019 |
| `linux-aarch64` | bootstrap | `elan-aarch64-unknown-linux-gnu.tar.gz` | 5465029 |
| `macos-arm64` | bootstrap | `elan-aarch64-apple-darwin.tar.gz` | 2228884 |
| `windows-x86_64` | bootstrap | `elan-x86_64-pc-windows-msvc.zip` | 2606792 |
| `linux-x86_64` | toolchain | `lean-4.37.0-rc2-linux.zip` | 1017690180 |
| `linux-aarch64` | toolchain | `lean-4.37.0-rc2-linux_aarch64.zip` | 1021800837 |
| `macos-arm64` | toolchain | `lean-4.37.0-rc2-darwin_aarch64.zip` | 973655868 |
| `windows-x86_64` | toolchain | `lean-4.37.0-rc2-windows.zip` | 991785494 |

## Assumptions

One entry per assumption: `A-n`, the statement, `Status:` and `Decision:`. Status is `open`, `resolved-by-fact <citation>` or `decided D-n`. A spec is not READY with any `open` entry.

- A-1: Every digest the pin declares is computed from the archive bytes as published by the release it names; neither release publishes checksums, so no published value cross-checks the computation. Status: resolved-by-fact `formal/toolchain.toml:19` — the releases this pin names publish no checksum asset (their release asset lists, retrieved 2026-12-12, hold none). Decision: provenance is recorded below (release tag, asset name, URL, retrieval date, size) and the digests themselves live in `formal/toolchain.toml`, their one consumer; the spec standard keeps source records with digests outside the `specs/` tree.
- A-2: The supported platforms are linux x86_64, linux aarch64, macOS arm64 and Windows x86_64. Status: decided D-1. Decision: the pin declares exactly these four platform keys, each naming the bootstrap and toolchain archives the mechanism downloads for that platform; a host outside the set refuses provisioning with a named reason.
- A-3: The verdict registry binds a verdict to the toolchain release, not to the per-platform archive bytes. Status: decided D-2. Decision: the gate reads and verifies the whole pin — the release string, every platform archive digest, the library cache — before any build, so a drifted archive digest refuses the run with `FORMAL_TOOLCHAIN_MISMATCH` on every run regardless of the registry; the release identity the registry records is unchanged by this amendment and no unit stales.
- A-4: The mechanism installs the launcher by running the bootstrap archive's installer binary directly, never a shell interpreter over downloaded script text. Status: decided D-3. Decision: the archive holds a single installer binary that materialises the launcher and its shims under the elan home without further downloads (verified on this host, 2026-12-12), so the bytes the mechanism execute are the pinned ones.

## Gap sweep

Answer each item with a row ID or `n/a: <reason>`.

- crud: n/a: the pin and the registry are declared data; the mechanism adds no store and no data lifecycle
- consumers: `PIPE-CONNSPEC-R191.2` (the gate, the reusable workflow and the setup script consume the provisioning contract)
- config: `PIPE-CONNSPEC-R191.1` (the pin schema in `formal/toolchain.toml` is the configuration every formal check reads)
- docs: `PIPE-CONNSPEC-R191.2` (the gate standard, the README and the workflow comment carry the contract)
- observability: n/a: the gate prints its refusal codes; provisioning adds no telemetry
- security-privacy: `PIPE-CONNSPEC-R191.1` (the byte-level pins are the security boundary: verify before execute)
- performance: n/a: provisioning runs once per host; each archive's digest is checked once per download
- deploy: `PIPE-CONNSPEC-R191.2` (the reusable workflow provisions on the runner)
- non-goals: n/a: the amendment adds no release rule, no package publication and no new hook id

## Contradictions

Check each scope. A finding is `C-n` with `Resolution: resolved <row or citation>` or `Resolution: decided D-n`.

- same-repo: none found against the rows of this repository; the amended rows keep the one refusal taxonomy and the gate's never-pass-by-absence contract
- cross-repo-index: none found; no row of this repository names a row ID of another repository
- constitution: none found; the amendment adds no suppression and no ratchet, and every refusal names its code
- ecosystem-boundaries: none found; pipelines owns the gate and the provisioning surface, and every repository reuses the mechanism through the same pin schema

## Alternatives

- Keep the shell installer and run it under a shell interpreter. Rejected: the bytes that run would not be pinned; the supply-chain contract requires the executed binary's own digest.
- Let the launcher resolve and download the toolchain release itself. Rejected: the downloaded bytes would not be pinned by this repository; the pin must cover every archive the mechanism downloads.
- Record the digest values in this research note beside the pin. Rejected: the spec standard keeps source records with digests outside the `specs/` tree; the pin is the digests' one consumer.
- Copy the extracted toolchain into the elan home toolchains directory directly, without the launcher's link command. Rejected: the launcher's link command validates the extracted layout and creates the toolchain registration; the mechanism reuses it instead of reimplementing it.

## Review

An independent reviewer, not the author, runs `spec-red-team`. Each finding is `R-n` and is closed by a row or a decision.

- Author: the authoring agent (lean-impl-1c lane)
- Reviewer: pending
