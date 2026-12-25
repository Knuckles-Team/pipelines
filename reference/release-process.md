# Release process

This is the one statement of how an ecosystem release is built, tested, signed off and published. The constitution
(article XXXV) states the rule; every repository, skill and page links here and records only what differs for it.

## The rule in six lines

1. **Build on our own hosts.** Hosted runners are build-only, and only for the platforms our own hosts cannot
   build: macOS, Windows (for now) and aarch64. A hosted runner proves only that what it built starts; it never
   signs off or publishes.
2. **The candidate is sealed with fingerprints.** The candidate set lists every file with its sha256 and its exact
   platform tag (a wheel's last tag field, or `sdist`). A tag that differs in any character is a different platform.
3. **A prerelease smoke runs on those exact bytes.** The smoke installs the sealed files into a Kubernetes cluster
   and runs the checks. The one evidence file names the digest of the candidate set and every file the smoke ran.
   A wheel or image that the cluster cannot run is started by its native build job: start, write, kill, start again,
   read. A program that nothing started is not published.
4. **The owner signs off the evidence.** The signer sees how each file was proven. New evidence makes an old
   sign-off stale.
5. **Publication matches fingerprints only.** Every file uploaded is listed in the signed-off candidate set with its
   sha256. Another set, a failed smoke or a missing sign-off refuses the whole publication before any service is
   contacted.
6. **Credentials live in the secret store.** The publishing step receives them through its environment, for that one
   run. They appear in no command line, file or log. npm publishes through trusted publishing with provenance.

## From candidate set to publication

One command does it, with one candidate set and one evidence file. `PIPE-RELEASE-R029.7` states the rule and
[the contract](../specs/ordered-digest-release/contracts/release-publish.md) states both file formats.

| Step | Command | Result |
|---|---|---|
| Check the requirements | `pipelines-hook spec-release --version X.Y.Z` | Each requirement of this version has a bound test; every other open one names a later version |
| Record the smoke | `pipelines-hook release-publish record --set DIR --smoke smoke.json --out evidence.json` | The evidence names the set and what was tested |
| Sign off | `pipelines-hook release-publish sign-off --set DIR --evidence evidence.json --by NAME` | The evidence names who approved it and when |
| Look | `pipelines-hook release-publish run --set DIR --evidence evidence.json` | Prints each step as "already done" or "would do" and changes nothing |
| Publish | the same command with `--execute` | The package index, then the images and their tags, then the GitHub release |

Images and the GitHub release are optional parts of the candidate set. The images lie in the set as one archive, and no
registry has them before the sign-off. A set may announce files that follow later for
the same version. `record` then needs `--follows FILE=DATE` for each of them, and every later step prints them. Every
step reads its result back. A run that stopped is repeated with the same command: finished steps are left as they are,
and other bytes under a name of the set stop everything. The credentials are `PYPI_API_TOKEN`, `DOCKER_USERNAME`,
`DOCKER_PASSWORD` and `GH_TOKEN`.

## The release train

Packages release in the order of their declared dependencies, computed from the `Depends:` rows and never listed by
hand (`PIPE-RELEASE-R025.2`). A producer tags only after each consumer passes against its release candidate. The
machine that runs the train is specified in repository-manager.

## What differs per repository

A repository's constitution or release page records only what differs: its required platforms, its extra smoke
checks and its package index. It does not restate the six lines above.
