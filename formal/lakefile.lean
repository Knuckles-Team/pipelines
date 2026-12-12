import Lake
open Lake DSL

-- The spec-status models of the shared formal mechanism (PIPE-CONNSPEC-R191).
-- Core-only: the models and theorems need no library cache; the pin file
-- formal/toolchain.toml declares the toolchain and the (empty) library cache,
-- and the setup script refuses an unpinned or drifted toolchain before any build.
package «spec-formal» where
  leanOptions := #[⟨`autoImplicit, false⟩]

lean_lib SpecFormal
