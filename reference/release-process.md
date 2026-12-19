# Release process

This is the one statement of how an ecosystem release is built, tested, signed off and published. The constitution
(article XXXV) states the rule; every repository, skill and page links here and records only what differs for it.

## The rule in six lines

1. **Build on our own hosts.** Hosted runners are build-only, and only for the platforms our own hosts cannot
   build: macOS, Windows (for now) and aarch64. A hosted runner never tests, signs off or publishes.
2. **The candidate is sealed with fingerprints.** The candidate set lists every file with its sha256 and its exact
   platform tag (a wheel's last tag field, or `sdist`). A tag that differs in any character is a different platform.
3. **A prerelease smoke runs on those exact bytes.** The smoke installs the sealed files into a Kubernetes cluster
   and runs the checks. It writes one evidence file with one leg per required platform.
4. **The owner signs off the evidence.** The sign-off names the digest of that evidence. New evidence makes an old
   sign-off stale.
5. **Publication matches fingerprints only.** Every file uploaded has a sha256 that is a row of the signed-off
   evidence, on the released commit. A file the evidence does not list refuses the whole publication before any
   credential is read.
6. **Credentials live in the secret store.** PyPI publishes from a short-lived in-cluster job that reads the token
   from the secret store, holds it in memory and drops it. npm publishes through trusted publishing with provenance.
   No release step runs from a developer host with a long-lived token.

## The candidate state machine

A candidate is one JSON record (`PIPE-RELEASE-R035.2`) and one transition function; no tool infers the state from
which files exist.

| State | Meaning | Leaves by |
|---|---|---|
| BUILT | Sealed; nothing has run | start_smoke, withdraw, supersede |
| SMOKING | The cluster smoke is running | record_evidence_pass, record_evidence_fail |
| EVIDENCED | Passing evidence recorded for every required platform | sign_off, withdraw, supersede |
| SIGNED_OFF | The accountable signer approved that evidence | begin_publish, withdraw, supersede |
| PUBLISHING | An upload is in progress; it is never abandoned half done | confirm_published, interrupt |
| PUBLISHED | Every file uploaded; terminal | none |
| FAILED, WITHDRAWN, SUPERSEDED | Terminal exits | none |

`interrupt` returns PUBLISHING to SIGNED_OFF, so an upload re-runs with the same bytes. The rows are
`PIPE-RELEASE-R035.1` to `R035.6`; the commands are `pipelines-hook release-candidate`, `release-state` and
`release-publish`.

## The release train

Packages release in the order of their declared dependencies, computed from the `Depends:` rows and never listed by
hand (`PIPE-RELEASE-R025.2`). A producer tags only after each consumer passes against its release candidate. The
machine that runs the train is specified in repository-manager.

## What differs per repository

A repository's constitution or release page records only what differs: its required platforms, its extra smoke
checks and its package index. It does not restate the six lines above.
