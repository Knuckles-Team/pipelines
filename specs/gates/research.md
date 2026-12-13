# PIPE-GATES — Research

## Where the build cache lives

- Unknown: which storage keeps a warm one-file-change check under 60 seconds.
- Finding: a cargo target directory and a compiler cache on a network filesystem made every build slow, because journaled metadata operations dominated the wall time. The same directories on local solid-state storage removed that cost.
- Finding: the checkout cleans ignored files, so a target directory inside it is lost on every run. The target directory lives outside the checkout, on the slot volume.
- Decision: each slot owns a local persistent volume, never shared across hosts. Priming on the default branch head makes the first pull request build incremental. A size budget prunes the target directory so the volume cannot fill.

## One definition, four runtimes

- Unknown: whether separate definitions per runtime stay in step.
- Finding: separate definitions drift in toolchain pins and cache budgets.
- Decision: one image and one configuration file render to Kubernetes, Docker Compose and rootless Podman, beside the existing SSH host mode.

## State-machine tables as sparse matrices

- Unknown: whether a declared transition table is well formed beyond having a test per edge.
- Finding: a table with states as rows and events as columns is a sparse matrix. Reachability is the closure from the initial state, and a dead end is an empty row.
- Finding: a terminal state is absorbing when its row is empty. A terminal state with an outgoing cell is a lifecycle that can reopen.
- Finding: determinism means each cell holds at most one target. A missing cell is the refusal, so the complement of the table is a finite list of refusals to test.
- Decision: PIPE-GATES-R086.9 runs five static checks, linear in table size, and proves well-formedness only, not semantics.

## Secret-bearing fields in served responses (PIPE-GATES-R097)

- Decision: the gate scans response models, package schemas, served output schemas and recorded outputs, and never calls a live tool. A live call needs a backend and credentials, so the served half reads the output schema that the built server registers; recorded outputs stand in for responses.
- Decision: a secret-named field ends in a credential word. Names that continue past the word (`token_expires_at`, `api_key_env`), flags (`has_password`) and cursor tokens (`continuation_token`) describe a credential or something else and are not reported.
- Limitation: a tool that returns an untyped dictionary straight from the remote API has no output properties to read. Such a tool relies on the SDK's default response redaction, which removes secret-named keys at the connector's model layer before serving.
- First census, 77 connectors at their default branch, 26 findings in 8 connectors:
  - archivebox-api: `ArchiveSession.password`
  - dockerhub-api: `JwtToken.access_token`
  - dockerhub-api: `JwtToken.token`
  - dockerhub-api: `LoginResult.token`
  - dockerhub-api: `LoginResult.refresh_token`
  - dockerhub-api: `LoginResult.login_2fa_token`
  - dockerhub-api: `AccessToken.token`
  - dockerhub-api: `OrgAccessToken.token`
  - gitlab-api: `Project.runners_token`
  - gitlab-api: `Group.runners_token`
  - gitlab-api: `DeployToken.token`
  - gitlab-api: `Token.token`
  - gitlab-api: `GitLabInstance.token`
  - gramps-mcp: `TokenResponse.access_token`
  - gramps-mcp: `TokenResponse.refresh_token`
  - microsoft-agent: `OfficePairingGrant.pairing_token`
  - microsoft-agent: `OfficeSessionGrant.session_token`
  - qbittorrent-agent: `AppPreferences.mail_notification_password`
  - qbittorrent-agent: `AppPreferences.proxy_password`
  - qbittorrent-agent: `AppPreferences.web_ui_password`
  - qbittorrent-agent: `AppPreferences.dyndns_password`
  - servicenow-api: `Authentication.refresh_token`
  - servicenow-api: `Authentication.access_token`
  - servicenow-api: `SdkAuthModel.password`
  - servicenow-api: `SdkAuthModel.list_credentials`
  - vaultwarden-mcp: `ResolvedProviderRuntime.credentials`

## First-try release threshold (PIPE-GATES-R107)

- Unknown: what first-try pass rate on a small local model shows that the door is usable without operator hints.
- Finding: the suite holds one or more tasks for every operation family, and a task that fails on the first try means a person would have to read documentation or retry. A rate of 0.90 allows one failure in ten tasks, which the failure-kind counts can then explain; a lower bar would hide a whole capability area, because areas hold about a tenth of the tasks.
- Decision: the threshold is 0.90 on the `reference` profile, declared in `.config/mcp-first-try.toml` so a repository can raise it but the gate refuses a value outside 0 to 1. The gate also refuses a regression against the last release, so the bar only moves up in practice.
- Decision: CI replays recorded transcripts and never calls a model, so the gate stays deterministic; the model run happens on a dedicated runner before release.

## Dependency policy rollout (PIPE-GATES-R109)

Owner policy: (a) one version per dependency across the ecosystem, (b) the newest release, a consumer that cannot take it is ported and never pinned back, (c) shared dependencies are declared once in `scion-sdk` as extras grouped by capability and consumers take them through it. The statement, the gate and the audit are in `reference/dependency-policy.md` and rows `PIPE-GATES-R109` to `R109.9`. The `scion-sdk` side is `SCION-CENTRALIZED-CAPABILITIES-R059`.

### Method

The shared set was computed from the `pyproject.toml` and `uv.lock` of the default branch of the non-archived repositories under `agent-packages/*/pyproject.toml` (14 repositories: arbora, arbora-city, axil, emerald-exchange, mealie-mcp, medulla, meristem, overstory, pipelines, repository-manager, scion-sdk, skill-graphs, tuig, universal-skills), `agent-utilities` excluded because it is being cut, plus the 80 connector repositories under `agents/` (their working-tree locks). A package is shared when two or more of those repositories declare it in any section. The archived repositories (barchart-api, cockpit-api, confluence-calendar-api, genius-agent, mcp-connector-template, medulla-stem) are ignored. The scheduled audit of `PIPE-GATES-R109.6` reproduces the version columns over every non-archived repository of the organization; its first run read 88 repositories in 94 GitHub requests and found 269 packages at more than one version and 592 below the newest release, transitive packages included.

### Shared packages

"Resolved now" lists the versions that appear in the locks. "Target" is the home in `scion-sdk`: an extra, the base install, or an ecosystem package that its own release cadence versions.

| Package | Consumers (core repos; connector count) | Resolved now (all locks) | Newest | Target |
|---|---|---|---|---|
| `pytest` | arbora, axil, mealie-mcp, medulla, meristem, overstory, pipelines, scion-sdk, skill-graphs, tuig, universal-skills; +80 connectors | 9.1.1, 9.2.0 | 9.2.0 | scion-sdk[testing] |
| `pytest-asyncio` | arbora, axil, mealie-mcp, medulla, meristem, overstory, scion-sdk, skill-graphs, tuig, universal-skills; +79 connectors | 1.4.0, 1.4.1, 1.4.1.post1, 1.5.0 | 1.5.0 | scion-sdk[testing] |
| `scion-sdk` | arbora, mealie-mcp, overstory, scion-sdk, skill-graphs, universal-skills; +80 connectors | 0.11.0, 0.11.1, 0.11.2, 0.11.3, 0.12.1, 0.13.0 (+8) | 0.14.2 | internal package (release rules) |
| `pytest-timeout` | arbora, axil, mealie-mcp, medulla, meristem, overstory, scion-sdk, skill-graphs, tuig, universal-skills; +75 connectors | 2.4.0 | 2.4.0 | scion-sdk[testing] |
| `pytest-xdist` | arbora, mealie-mcp, medulla, meristem, overstory, skill-graphs, tuig, universal-skills; +75 connectors | 3.8.0 | 3.8.0 | scion-sdk[testing] |
| `pytest-cov` | arbora, mealie-mcp, medulla, overstory, tuig, universal-skills; +74 connectors | 7.1.0 | 7.1.0 | scion-sdk[testing] |
| `fastmcp-slim` | mealie-mcp; +72 connectors | 4.1.0, 4.1.3, 4.1.4, 4.1.6, 4.2.0a1, 4.2.6 | 4.2.6 | internal package (release rules) |
| `requests` | mealie-mcp, scion-sdk, universal-skills; +42 connectors | 2.34.2 | 2.34.2 | scion-sdk[requests] |
| `httpx` | arbora, medulla, overstory, scion-sdk, universal-skills; +11 connectors | 0.28.1 | 0.29.0 | scion-sdk (base) |
| `medulla` | arbora, overstory, scion-sdk, universal-skills; +11 connectors | 2.27.10, 3.0.0, 3.1.0, 3.3.4, 3.3.5 | 3.3.5 | internal package (release rules) |
| `python-dotenv` | universal-skills; +13 connectors | 1.2.4 | 1.2.4 | scion-sdk[system] |
| `bump2version` | pipelines, scion-sdk; +9 connectors | 1.0.1 | 1.0.1 | scion-sdk[release] |
| `pydantic` | arbora, medulla, meristem, pipelines, scion-sdk; +5 connectors | 2.14.1, 2.14.2, 2.14.4 | 2.14.4 | scion-sdk (base) |
| `pyyaml` | arbora, medulla, pipelines, scion-sdk, tuig, universal-skills; +4 connectors | 6.0.3, 6.0.4 | 6.0.4 | scion-sdk (base) |
| `rdflib` | pipelines, scion-sdk; +8 connectors | 7.6.0 | 7.6.0 | scion-sdk[integrity] |
| `mypy` | arbora, axil, meristem, pipelines, scion-sdk; +3 connectors | 2.4.0, 2.4.1 | 2.4.1 | scion-sdk[lint] |
| `defusedxml` | scion-sdk, universal-skills; +5 connectors | 0.7.1 | 0.7.1 | scion-sdk (base) |
| `cryptography` | arbora, scion-sdk, universal-skills; +3 connectors | 50.0.2 | 51.0.1 | scion-sdk (base) |
| `ruff` | arbora, axil, meristem; +3 connectors | 0.17.2, 0.17.3, 0.17.5, 0.17.6 | 0.17.6 | scion-sdk[lint] |
| `universal-skills` | arbora, axil, universal-skills; +2 connectors | 1.5.0, 1.5.2, 1.7.0, 1.7.2 | 1.7.0 | internal package (release rules) |
| `fastmcp` | arbora, scion-sdk, universal-skills; +1 connectors | 4.1.3, 4.1.4, 4.2.2 | 4.2.6 | scion-sdk[mcp] |
| `platformdirs` | axil, meristem, pipelines; +1 connectors | 4.14.0, 4.14.9 | 4.14.9 | scion-sdk[system] |
| `pydantic-ai-slim` | arbora, axil, meristem, overstory | 2.63.0, 2.78.0 | 2.78.0 | scion-sdk[agents] |
| `pypdf` | scion-sdk, universal-skills; +2 connectors | 6.21.4, 7.2.0 | 7.2.0 | scion-sdk[workspace] |
| `build` | pipelines, skill-graphs, universal-skills | 1.6.1 | 1.6.1 | scion-sdk[release] |
| `fastapi` | arbora, overstory; +1 connectors | 0.162.0, 0.165.0, 0.165.1 | 0.165.1 | scion-sdk[server] |
| `jsonschema` | universal-skills; +2 connectors | 4.26.0 | 4.26.0 | scion-sdk[validation] |
| `mkdocs-material` | scion-sdk; +2 connectors | 9.7.7, 9.8.0 | 9.8.2 | scion-sdk[docs] |
| `msgpack` | arbora, medulla, overstory | 1.2.3, 1.2.4 | 1.2.4 | scion-sdk[system] |
| `networkx` | overstory, pipelines, universal-skills | 3.7 | 3.7 | scion-sdk[graph] |
| `numpy` | ; +3 connectors | 2.5.4 | 2.5.5 | scion-sdk[dataframes] |
| `pandas` | scion-sdk; +2 connectors | 2.3.3, 3.0.6, 3.1.0 | 3.1.2 | scion-sdk[dataframes] |
| `playwright` | universal-skills; +2 connectors | 1.64.1, 1.65.3 | 1.65.3 | scion-sdk[browser] |
| `psutil` | universal-skills; +2 connectors | 7.2.2 | 7.2.2 | scion-sdk[system] |
| `psycopg` | medulla, scion-sdk; +1 connectors | 3.3.6 | 3.3.9 | scion-sdk[db] |
| `pydantic-ai-harness` | arbora, axil, meristem | 0.63.0, 0.78.0 | 0.78.0 | scion-sdk[agents] |
| `pyjwt` | arbora; +2 connectors | 2.15.1 | 2.15.1 | scion-sdk[auth] |
| `pytest-env` | overstory, tuig; +1 connectors | 1.8.3, 1.8.8 | 1.8.8 | scion-sdk[testing] |
| `regex` | universal-skills; +2 connectors | 2026.9.29 | 2026.12.2 | scion-sdk[validation] |
| `rfc3339-validator` | universal-skills; +2 connectors | 0.1.4 | 0.1.4 | scion-sdk[validation] |
| `rfc3986-validator` | universal-skills; +2 connectors | 0.1.1 | 0.1.1 | scion-sdk[validation] |
| `setuptools` | arbora, pipelines, universal-skills | 82.0.1, 84.0.0, 84.2.1 | 84.2.1 | scion-sdk[release] |
| `starlette` | arbora, overstory, scion-sdk | 1.10.0, 1.8.0 | 1.10.0 | scion-sdk[server] |
| `types-pyyaml` | arbora, pipelines, scion-sdk | 6.0.12.20260906, 6.0.12.20261113, 6.0.12.20261122 | 6.0.12.20261122 | scion-sdk[lint] |
| `uvicorn` | arbora, overstory; +1 connectors | 0.54.0, 0.55.0 | 0.55.0 | scion-sdk[server] |
| `anyio` | arbora, scion-sdk | 4.15.1, 4.16.0 | 4.16.0 | scion-sdk (base) |
| `arbora` | arbora, axil | 0.1.11 | 0.1.11 | internal package (release rules) |
| `ccxt` | scion-sdk; +1 connectors | 4.4.100, 4.5.88 | 4.5.96 | scion-sdk[market] |
| `ebooklib` | universal-skills; +1 connectors | 0.20, 0.21 | 0.21 | scion-sdk[workspace] |
| `faster-whisper` | ; +2 connectors | 1.2.1 | 1.2.1 | scion-sdk[media] |
| `feedparser` | scion-sdk; +1 connectors | 6.0.14 | 6.0.14 | scion-sdk[feeds] |
| `joserfc` | arbora, overstory | 1.8.0 | 1.8.0 | scion-sdk[auth] |
| `keepachangelog` | axil, universal-skills | 2.0.0 | 2.0.0 | scion-sdk[release] |
| `keyring` | universal-skills; +1 connectors | 25.7.0 | 25.7.0 | scion-sdk[system] |
| `langfuse` | overstory; +1 connectors | 4.18.0, 5.0.2 | 5.3.0 | scion-sdk[observability] |
| `lxml` | universal-skills; +1 connectors | 6.1.3, 6.2.1 | 6.2.1 | scion-sdk[workspace] |
| `markdownify` | universal-skills; +1 connectors | 1.2.3, 1.2.4 | 1.2.4 | scion-sdk[workspace] |
| `mcp` | arbora, scion-sdk | 2.3.0 | 2.3.0 | scion-sdk[mcp] |
| `meristem` | arbora, overstory | 6.0.0 | 6.0.2 | internal package (release rules) |
| `mkdocs` | scion-sdk; +1 connectors | 1.6.1 | 1.6.1 | scion-sdk[docs] |
| `oracledb` | scion-sdk; +1 connectors | 26.0.1, 26.1.0 | 26.2.0 | scion-sdk[db] |
| `packaging` | pipelines, universal-skills | 26.3, 26.4 | 26.4 | scion-sdk[release] |
| `polars` | ; +2 connectors | 2.0.0, 2.1.0 | 2.2.0 | scion-sdk[dataframes] |
| `pre-commit` | pipelines; +1 connectors | 4.7.0 | 4.7.0 | scion-sdk[lint] |
| `pyarrow` | scion-sdk; +1 connectors | 26.0.0 | 26.0.1 | scion-sdk[dataprep] |
| `pydantic-graph` | axil, meristem | 2.63.0, 2.78.0 | 2.78.0 | scion-sdk[agents] |
| `pymysql` | scion-sdk; +1 connectors | 1.2.3 | 1.2.4 | scion-sdk[db] |
| `pyodbc` | scion-sdk; +1 connectors | 5.3.0 | 5.5.0 | scion-sdk[mssql] |
| `pyoxigraph` | medulla; +1 connectors | 0.5.11 | 0.5.13 | scion-sdk[graph] |
| `pyte` | arbora, tuig | 0.8.2 | 0.8.2 | scion-sdk[terminal] |
| `pytest-randomly` | meristem, overstory | 5.1.0 | 5.1.0 | scion-sdk[testing-randomized] |
| `pytest-repeat` | meristem, overstory | 0.9.4 | 0.9.4 | scion-sdk[testing-randomized] |
| `python-docx` | universal-skills; +1 connectors | 1.2.0 | 1.2.0 | scion-sdk[workspace] |
| `python-multipart` | arbora, overstory | 0.0.34 | 0.0.34 | scion-sdk[server] |
| `python-pptx` | universal-skills; +1 connectors | 1.0.2 | 1.0.2 | scion-sdk[workspace] |
| `pywin32` | axil; +1 connectors | 312 | 312 | scion-sdk[system] |
| `tree-sitter` | pipelines; +1 connectors | 0.26.0, 0.27.0 | 0.27.0 | scion-sdk[graph] |
| `tunnel-manager` | ; +2 connectors | 2.1.0, 3.5.2 | 3.5.2 | internal package (release rules) |
| `types-requests` | axil, scion-sdk | 2.33.0.20261006, 2.33.0.20261030 | 2.33.0.20261030 | scion-sdk[lint] |
| `websockets` | scion-sdk; +1 connectors | 17.2 | 17.4 | scion-sdk[stream] |
| `yt-dlp` | ; +2 connectors | 2026.10.26 | 2026.11.23 | scion-sdk[media] |

Three notes on the table. (1) `cryptography` stays at its current floor in `scion-sdk` because the upstream cap recorded below holds it under 51. (2) `pypdf` moves from the 6 line to the 7 line in the `workspace` extra, a major bump the consumers on 6 port to. (3) `ccxt`, `uvloop`, `cffi`, `pycparser`, `multidict` and `propcache` are held by the exact pins of one upstream release.

### Migration list: repositories under `agent-packages`

Per repository: which declarations move to which `scion-sdk` extra, and which version bump the move implies (the "Locked now" to "SDK floor" columns). Every repository takes `scion-sdk>=0.15.0`, the first release that declares the extras. The pydantic-ai rows (`agents`, `acp`) belong to the lane that adds those extras and are listed so each repository's list is complete. A repository's own extras that only repeat a shared package (`extra:test`, `group:dev`) become `scion-sdk[testing]` lines in the same groups.

### arbora

Keep `scion-sdk[agents,auth,lint,mcp,release,server,system,terminal,testing]>=0.15.0` (the release that first declares these extras) and drop the declarations below.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `anyio` | dependencies | >=4.16.0 | scion-sdk (base) | 4.16.0 | >=4.16.0 |
| `cryptography` | dependencies | >=50.0.2 | scion-sdk (base) | 50.0.2 | >=50.0.2 |
| `fastapi` | dependencies | >=0.165.0 | scion-sdk[server] | 0.165.0 | >=0.165.1 |
| `fastmcp` | dependencies | >=4.2.2 | scion-sdk[mcp] | 4.2.2 | >=4.2.6,<5 |
| `httpx` | dependencies, 23 optional extras | >=0.28.1 | scion-sdk (base) | 0.28.1 | >=0.29.0 |
| `joserfc` | dependencies | >=1.8.0 | scion-sdk[auth] | 1.8.0 | >=1.8.0 |
| `mcp` | dependencies | >=2.3.0,<3.0.0 | scion-sdk[mcp] | 2.3.0 | >=2.3.0,<3 |
| `msgpack` | dependencies | >=1.2.4 | scion-sdk[system] | 1.2.4 | >=1.2.4 |
| `mypy` | extra:test | >=2.4.1 | scion-sdk[lint] | 2.4.1 | >=2.4.1 |
| `pydantic` | dependencies | >=2.14.4,<3.0.0 | scion-sdk (base) | 2.14.4 | >=2.14.4,<3 |
| `pydantic-ai-harness` | extra:acp | ==0.63.0 | scion-sdk[agents] | 0.63.0 | ==0.78.0 |
| `pydantic-ai-slim` | dependencies | ==2.63.0 | scion-sdk[agents] | 2.63.0 | ==2.78.0 |
| `pyjwt` | dependencies | >=2.15.1 | scion-sdk[auth] | 2.15.1 | >=2.15.1 |
| `pyte` | extra:test | ==0.8.2 | scion-sdk[terminal] | 0.8.2 | >=0.8.2 |
| `pytest` | extra:test | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | extra:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-cov` | extra:test | >=7.1.0 | scion-sdk[testing] | 7.1.0 | >=7.1.0 |
| `pytest-timeout` | extra:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | extra:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `python-multipart` | dependencies | >=0.0.34 | scion-sdk[server] | 0.0.34 | >=0.0.34 |
| `pyyaml` | dependencies | >=6.0.3 | scion-sdk (base) | 6.0.3 | >=6.0.4 |
| `ruff` | extra:test | ==0.17.5 | scion-sdk[lint] | 0.17.5 | >=0.17.6 |
| `setuptools` | extra:test | >=84.2.1 | scion-sdk[release] | 84.2.1 | >=84.2.1 |
| `starlette` | dependencies | >=1.10.0 | scion-sdk[server] | 1.10.0 | >=1.10.0,<2 |
| `types-pyyaml` | extra:test | >=6.0.12.20261113 | scion-sdk[lint] | 6.0.12.20261113 | >=6.0.12.20261122 |
| `uvicorn` | extra:overstory | >=0.54.0 | scion-sdk[server] | 0.54.0 | >=0.55.0 |

### arbora-city

No declaration moves.

### axil

Add `scion-sdk[agents,lint,release,system,testing]>=0.15.0` (the release that first declares these extras) and drop the declarations below. The repository does not depend on scion-sdk today; adding it needs the owner's layering decision (open question 2 below).

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `keepachangelog` | extra:test | >=2.0.0 | scion-sdk[release] | 2.0.0 | >=2.0.0 |
| `mypy` | extra:dev, extra:test, extra:types | >=2.4.1 | scion-sdk[lint] | 2.4.1 | >=2.4.1 |
| `platformdirs` | dependencies | >=4.14.9 | scion-sdk[system] | 4.14.9 | >=4.14.9 |
| `pydantic-ai-harness` | override | >=0.59.0 | scion-sdk[agents] | 0.78.0 | ==0.78.0 |
| `pydantic-ai-slim` | override | >=2.59.0 | scion-sdk[agents] | 2.78.0 | ==2.78.0 |
| `pydantic-graph` | override | >=2.59.0 | scion-sdk[agents] | 2.78.0 | ==2.78.0 |
| `pytest` | extra:dev, extra:test | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | extra:dev, extra:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-timeout` | extra:dev, extra:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pywin32` | dependencies | >=312 | scion-sdk[system] | 312 | >=312 |
| `ruff` | extra:dev, extra:test | >=0.17.6 | scion-sdk[lint] | 0.17.6 | >=0.17.6 |
| `types-requests` | extra:dev, extra:test, extra:types | >=2.33.0.20261030 | scion-sdk[lint] | 2.33.0.20261030 | >=2.33.0.20261030 |

### mealie-mcp

Keep `scion-sdk[requests,testing]>=0.15.0` (the release that first declares these extras) and drop the declarations below.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `pytest` | extra:test | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | extra:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-cov` | extra:test | >=7.1.0 | scion-sdk[testing] | 7.1.0 | >=7.1.0 |
| `pytest-timeout` | group:dev | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | extra:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `requests` | dependencies | >=2.34.2 | scion-sdk[requests] | 2.34.2 | >=2.34.2,<3 |

### medulla

Status: exempt (below the SDK). Rule (c) does not apply; rules (a) and (b) do, so the declarations below keep their place and take the version of the last column on the next lock refresh.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `httpx` | dependencies, extra:lmcache | >=0.28.1 | scion-sdk (base) | 0.28.1 | >=0.29.0 |
| `msgpack` | dependencies | >=1.2.3 | scion-sdk[system] | 1.2.3 | >=1.2.4 |
| `psycopg` | extra:test | >=3.2 | scion-sdk[db] | - | >=3.3.9 |
| `pydantic` | dependencies | >=2.14.1,<3 | scion-sdk (base) | 2.14.1 | >=2.14.4,<3 |
| `pyoxigraph` | dependencies, extra:owl | >=0.5.11 | scion-sdk[graph] | 0.5.11 | >=0.5.13 |
| `pytest` | extra:test | >=9.1.1 | scion-sdk[testing] | 9.1.1 | >=9.2.0 |
| `pytest-asyncio` | extra:test | >=1.4.0 | scion-sdk[testing] | 1.4.0 | >=1.5.0 |
| `pytest-cov` | extra:test | >=7.1.0 | scion-sdk[testing] | 7.1.0 | >=7.1.0 |
| `pytest-timeout` | extra:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | extra:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `pyyaml` | extra:test | >=6.0.3 | scion-sdk (base) | 6.0.3 | >=6.0.4 |

### meristem

Add `scion-sdk[agents,lint,system,testing,testing-randomized]>=0.15.0` (the release that first declares these extras) and drop the declarations below. The repository does not depend on scion-sdk today; adding it needs the owner's layering decision (open question 2 below).

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `mypy` | group:dev | >=2.4.1 | scion-sdk[lint] | 2.4.1 | >=2.4.1 |
| `platformdirs` | dependencies | >=4.14.9 | scion-sdk[system] | 4.14.9 | >=4.14.9 |
| `pydantic` | dependencies | >=2.14.4,<2.15.0.dev0 | scion-sdk (base) | 2.14.4 | >=2.14.4,<3 |
| `pydantic-ai-harness` | dependencies | >=0.63.0,<0.64.0 | scion-sdk[agents] | 0.63.0 | ==0.78.0 |
| `pydantic-ai-slim` | dependencies, extra:openai, group:dev | ==2.63.0 | scion-sdk[agents] | 2.63.0 | ==2.78.0 |
| `pydantic-graph` | dependencies | ==2.63.0 | scion-sdk[agents] | 2.63.0 | ==2.78.0 |
| `pytest` | group:dev | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | group:dev | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-randomly` | group:dev | >=5.1.0 | scion-sdk[testing-randomized] | 5.1.0 | >=5.1.0 |
| `pytest-repeat` | group:dev | >=0.9.4 | scion-sdk[testing-randomized] | 0.9.4 | >=0.9.4 |
| `pytest-timeout` | group:dev | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | group:dev | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `ruff` | group:dev | >=0.17.6 | scion-sdk[lint] | 0.17.6 | >=0.17.6 |

### overstory

Keep `scion-sdk[agents,auth,graph,observability,server,system,testing,testing-randomized]>=0.15.0` (the release that first declares these extras) and drop the declarations below.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `fastapi` | dependencies | >=0.165.1 | scion-sdk[server] | 0.165.1 | >=0.165.1 |
| `httpx` | dependencies | >=0.28.1 | scion-sdk (base) | 0.28.1 | >=0.29.0 |
| `joserfc` | dependencies | >=1.8.0 | scion-sdk[auth] | 1.8.0 | >=1.8.0 |
| `langfuse` | dependencies | >=5.0.2 | scion-sdk[observability] | 5.0.2 | >=5.3.0 |
| `msgpack` | dependencies | >=1.2.4 | scion-sdk[system] | 1.2.4 | >=1.2.4 |
| `networkx` | extra:test | >=3.7 | scion-sdk[graph] | 3.7 | >=3.7 |
| `pydantic-ai-slim` | dependencies | >=2.63.0 | scion-sdk[agents] | 2.63.0 | ==2.78.0 |
| `pytest` | extra:test | >=9.1.1,<9.2.0 | scion-sdk[testing] | 9.1.1 | >=9.2.0 |
| `pytest-asyncio` | extra:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-cov` | extra:test | >=7.1.0 | scion-sdk[testing] | 7.1.0 | >=7.1.0 |
| `pytest-env` | extra:test | >=1.8.8 | scion-sdk[testing] | 1.8.8 | >=1.8.8 |
| `pytest-randomly` | extra:test | >=5.1.0 | scion-sdk[testing-randomized] | 5.1.0 | >=5.1.0 |
| `pytest-repeat` | extra:test | >=0.9.4 | scion-sdk[testing-randomized] | 0.9.4 | >=0.9.4 |
| `pytest-timeout` | extra:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | extra:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `python-multipart` | dependencies | >=0.0.34 | scion-sdk[server] | 0.0.34 | >=0.0.34 |
| `starlette` | dependencies | >=1.10.0 | scion-sdk[server] | 1.10.0 | >=1.10.0,<2 |
| `uvicorn` | dependencies | >=0.55.0 | scion-sdk[server] | 0.55.0 | >=0.55.0 |

### pipelines (project `pipelines-hooks`)

Status: exempt (hook tool). Rule (c) does not apply; rules (a) and (b) do, so the declarations below keep their place and take the version of the last column on the next lock refresh.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `build` | group:dev | >=1.6.1 | scion-sdk[release] | 1.6.1 | >=1.6.1 |
| `bump2version` | group:dev | >=1.0.1 | scion-sdk[release] | 1.0.1 | >=1.0.1 |
| `mypy` | group:dev | ==2.4.0 | scion-sdk[lint] | 2.4.0 | >=2.4.1 (the `lint-type` gate holds exactly 2.4.0 in `DEFAULT_TOOLS`; the change that lifts the pin lifts that constant in the same commit) |
| `networkx` | dependencies | >=3.7 | scion-sdk[graph] | 3.7 | >=3.7 |
| `packaging` | dependencies | >=26.3 | scion-sdk[release] | 26.3 | >=26.4 |
| `platformdirs` | dependencies | >=4.13.3 | scion-sdk[system] | 4.14.9 | >=4.14.9 |
| `pre-commit` | group:dev | >=4.7.0 | scion-sdk[lint] | 4.7.0 | >=4.7.0 |
| `pydantic` | dependencies | >=2.14.1 | scion-sdk (base) | 2.14.1 | >=2.14.4,<3 |
| `pytest` | group:dev | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pyyaml` | dependencies | >=6.0.4 | scion-sdk (base) | 6.0.4 | >=6.0.4 |
| `rdflib` | extra:graph-check, group:dev | >=7.6.0 | scion-sdk[integrity] | 7.6.0 | >=7.6.0 |
| `setuptools` | group:dev | >=84.0.0 | scion-sdk[release] | 84.0.0 | >=84.2.1 |
| `tree-sitter` | dependencies | >=0.26.0 | scion-sdk[graph] | 0.27.0 | >=0.27.0 |
| `types-pyyaml` | group:dev | >=6.0.12.20261122 | scion-sdk[lint] | 6.0.12.20261122 | >=6.0.12.20261122 |

### scion-sdk

Done in this change, on the branch `deps-centralize` (`SCION-CENTRALIZED-CAPABILITIES-R059`): every shared package is declared once in an extra at its newest release, and its groups install through its own extras.

### skill-graphs

Keep `scion-sdk[release,testing]>=0.15.0` (the release that first declares these extras) and drop the declarations below.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `build` | extra:test | >=1.6.1 | scion-sdk[release] | 1.6.1 | >=1.6.1 |
| `pytest` | extra:test | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | extra:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-timeout` | extra:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | extra:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |

### tuig

Add `scion-sdk[terminal,testing]>=0.15.0` (the release that first declares these extras) and drop the declarations below. The repository does not depend on scion-sdk today; adding it needs the owner's layering decision (open question 2 below).

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `pyte` | group:test | >=0.8.2 | scion-sdk[terminal] | 0.8.2 | >=0.8.2 |
| `pytest` | group:test | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | group:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-cov` | group:test | >=7.1.0 | scion-sdk[testing] | 7.1.0 | >=7.1.0 |
| `pytest-env` | group:test | >=1.8.8 | scion-sdk[testing] | 1.8.8 | >=1.8.8 |
| `pytest-timeout` | group:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | group:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `pyyaml` | group:test | >=6.0.4 | scion-sdk (base) | 6.0.4 | >=6.0.4 |

### universal-skills

Keep `scion-sdk[browser,graph,mcp,release,requests,system,testing,validation,workspace]>=0.15.0` (the release that first declares these extras) and drop the declarations below.

| Package | Declared in | Specifier now | Moves to | Locked now | SDK floor (target) |
|---|---|---|---|---|---|
| `build` | extra:test | >=1.6.1 | scion-sdk[release] | 1.6.1 | >=1.6.1 |
| `cryptography` | extra:developer-utilities | >=50.0.2 | scion-sdk (base) | 50.0.2 | >=50.0.2 |
| `defusedxml` | extra:document-tools, extra:connector-builder | >=0.7.1 | scion-sdk (base) | 0.7.1 | >=0.7.1,<1 |
| `ebooklib` | extra:document-tools | >=0.21 | scion-sdk[workspace] | 0.21 | >=0.21 |
| `fastmcp` | extra:connector-builder, extra:mcp-client | >=4.0.10 | scion-sdk[mcp] | 4.1.3 | >=4.2.6,<5 |
| `httpx` | extra:agent-workflows, extra:test | >=0.28.1 | scion-sdk (base) | 0.28.1 | >=0.29.0 |
| `jsonschema` | extra:test | >=4.26.0 | scion-sdk[validation] | 4.26.0 | >=4.26.0 |
| `keepachangelog` | extra:code-enhancer | >=2.0.0 | scion-sdk[release] | 2.0.0 | >=2.0.0 |
| `keyring` | extra:google-workspace | >=25.7.0 | scion-sdk[system] | 25.7.0 | >=25.7.0 |
| `lxml` | extra:document-tools | >=6.2.1 | scion-sdk[workspace] | 6.2.1 | >=6.2.1 |
| `markdownify` | extra:document-converter | >=1.2.4 | scion-sdk[workspace] | 1.2.4 | >=1.2.4 |
| `networkx` | extra:security-tools | >=3.7 | scion-sdk[graph] | 3.7 | >=3.7 |
| `packaging` | extra:code-enhancer | >=26.4 | scion-sdk[release] | 26.4 | >=26.4 |
| `playwright` | extra:browser-tools | >=1.65.3 | scion-sdk[browser] | 1.65.3 | >=1.65.3 |
| `psutil` | extra:code-enhancer, extra:system-tools | >=7.2.2 | scion-sdk[system] | 7.2.2 | >=7.2.2 |
| `pypdf` | extra:document-tools | >=6.21.4 | scion-sdk[workspace] | 7.2.0 | >=7.2.0,<8 |
| `pytest` | extra:test | >=9.2.0 | scion-sdk[testing] | 9.2.0 | >=9.2.0 |
| `pytest-asyncio` | extra:test | >=1.5.0 | scion-sdk[testing] | 1.5.0 | >=1.5.0 |
| `pytest-cov` | extra:test | >=7.1.0 | scion-sdk[testing] | 7.1.0 | >=7.1.0 |
| `pytest-timeout` | extra:test | >=2.4.0 | scion-sdk[testing] | 2.4.0 | >=2.4.0 |
| `pytest-xdist` | extra:test | >=3.8.0 | scion-sdk[testing] | 3.8.0 | >=3.8.0 |
| `python-docx` | extra:document-tools | >=1.2.0 | scion-sdk[workspace] | 1.2.0 | >=1.2.0 |
| `python-dotenv` | extra:cloudflare-deploy, extra:github-tools, extra:mcp-client | >=1.2.4 | scion-sdk[system] | 1.2.4 | >=1.2.4 |
| `python-pptx` | extra:document-tools | >=1.0.2 | scion-sdk[workspace] | 1.0.2 | >=1.0.2 |
| `pyyaml` | 7 optional extras | >=6.0.4 | scion-sdk (base) | 6.0.4 | >=6.0.4 |
| `regex` | extra:test | ==2026.9.29 | scion-sdk[validation] | 2026.9.29 | >=2026.12.2 |
| `requests` | 7 optional extras | >=2.34.2 | scion-sdk[requests] | 2.34.2 | >=2.34.2,<3 |
| `rfc3339-validator` | extra:test | >=0.1.4 | scion-sdk[validation] | 0.1.4 | >=0.1.4 |
| `rfc3986-validator` | extra:test | >=0.1.1 | scion-sdk[validation] | 0.1.1 | >=0.1.1 |
| `setuptools` | extra:test | >=80.9.0,<83.0.0 | scion-sdk[release] | 82.0.1 | >=84.2.1 |

### Migration list: connector repositories

All 80 connector repositories declare `scion-sdk` already. The moves are uniform, so they are listed once with the number of connectors that carry each declaration. A connector keeps only the packages that it alone uses. The 72 `fastmcp-slim` override entries are deleted: the `mcp` extra of `scion-sdk` carries the floor. Moving the `test` extra to `scion-sdk[testing]` is the largest change by count and has no version bump except for the 5 connectors on pytest 9.1.1 and the connectors on older pytest-asyncio.

| Package | Connectors | Moves to | Locked now (distinct) | Newest |
|---|---|---|---|---|
| `pytest` | 80 | scion-sdk[testing] | 9.1.1, 9.2.0 | 9.2.0 |
| `pytest-asyncio` | 79 | scion-sdk[testing] | 1.4.0, 1.4.1, 1.4.1.post1, 1.5.0 | 1.5.0 |
| `pytest-xdist` | 75 | scion-sdk[testing] | 3.8.0 | 3.8.0 |
| `pytest-timeout` | 75 | scion-sdk[testing] | 2.4.0 | 2.4.0 |
| `pytest-cov` | 74 | scion-sdk[testing] | 7.1.0 | 7.1.0 |
| `fastmcp-slim` | 72 | remove (override) | 4.1.0, 4.1.3, 4.1.4, 4.1.6, 4.2.0a1, 4.2.3, 4.2.5 | 4.2.6 |
| `requests` | 42 | scion-sdk[requests] | 2.34.2 | 2.34.2 |
| `python-dotenv` | 13 | scion-sdk[system] | 1.2.4 | 1.2.4 |
| `httpx` | 11 | scion-sdk (base) | 0.28.1 | 0.29.0 |
| `bump2version` | 9 | scion-sdk[release] | 1.0.1 | 1.0.1 |
| `rdflib` | 8 | scion-sdk[integrity] | 7.6.0 | 7.6.0 |
| `pydantic` | 5 | scion-sdk (base) | 2.14.1, 2.14.2, 2.14.3, 2.14.4 | 2.14.4 |
| `defusedxml` | 5 | scion-sdk (base) | 0.7.1 | 0.7.1 |
| `pyyaml` | 4 | scion-sdk (base) | 6.0.3, 6.0.4 | 6.0.4 |
| `ruff` | 3 | scion-sdk[lint] | 0.17.2, 0.17.3 | 0.17.6 |
| `numpy` | 3 | scion-sdk[dataframes] | 2.5.4 | 2.5.5 |
| `mypy` | 3 | scion-sdk[lint] | 2.4.0, 2.4.1 | 2.4.1 |
| `cryptography` | 3 | scion-sdk (base) | 50.0.2 | 51.0.1 |
| `yt-dlp` | 2 | scion-sdk[media] | 2026.10.26 | 2026.11.23 |
| `rfc3986-validator` | 2 | scion-sdk[validation] | 0.1.1 | 0.1.1 |
| `rfc3339-validator` | 2 | scion-sdk[validation] | 0.1.4 | 0.1.4 |
| `regex` | 2 | scion-sdk[validation] | 2026.9.29 | 2026.12.2 |
| `pypdf` | 2 | scion-sdk[workspace] | 6.21.4 | 7.2.0 |
| `pyjwt` | 2 | scion-sdk[auth] | 2.15.1 | 2.15.1 |
| `psutil` | 2 | scion-sdk[system] | 7.2.2 | 7.2.2 |
| `polars` | 2 | scion-sdk[dataframes] | 2.0.0, 2.1.0 | 2.2.0 |
| `playwright` | 2 | scion-sdk[browser] | 1.64.1 | 1.65.3 |
| `pandas` | 2 | scion-sdk[dataframes] | 2.3.3, 3.1.0 | 3.1.2 |
| `mkdocs-material` | 2 | scion-sdk[docs] | 9.8.0 | 9.8.2 |
| `jsonschema` | 2 | scion-sdk[validation] | 4.26.0 | 4.26.0 |
| `faster-whisper` | 2 | scion-sdk[media] | 1.2.1 | 1.2.1 |
| `websockets` | 1 | scion-sdk[stream] | 17.2, 17.3, 17.4 | 17.4 |
| `uvicorn` | 1 | scion-sdk[server] | 0.54.0 | 0.55.0 |
| `tree-sitter` | 1 | scion-sdk[graph] | 0.26.0 | 0.27.0 |
| `pywin32` | 1 | scion-sdk[system] | 312 | 312 |
| `python-pptx` | 1 | scion-sdk[workspace] | 1.0.2 | 1.0.2 |
| `python-docx` | 1 | scion-sdk[workspace] | 1.2.0 | 1.2.0 |
| `pytest-env` | 1 | scion-sdk[testing] | 1.8.3 | 1.8.8 |
| `pyoxigraph` | 1 | scion-sdk[graph] | 0.5.11, 0.5.13 | 0.5.13 |
| `pyodbc` | 1 | scion-sdk[mssql] | 5.3.0 | 5.5.0 |
| `pymysql` | 1 | scion-sdk[db] | 1.2.3 | 1.2.4 |
| `pyarrow` | 1 | scion-sdk[dataprep] | 25.0.1, 26.0.0 | 26.0.1 |
| `psycopg` | 1 | scion-sdk[db] | 3.3.6 | 3.3.9 |
| `pre-commit` | 1 | scion-sdk[lint] | 4.7.0 | 4.7.0 |
| `platformdirs` | 1 | scion-sdk[system] | 4.12.2, 4.13.4, 4.13.5, 4.14.0, 4.14.5, 4.14.8 | 4.14.9 |
| `oracledb` | 1 | scion-sdk[db] | 26.1.0 | 26.2.0 |
| `mkdocs` | 1 | scion-sdk[docs] | 1.6.1 | 1.6.1 |
| `markdownify` | 1 | scion-sdk[workspace] | 1.2.3 | 1.2.4 |
| `lxml` | 1 | scion-sdk[workspace] | 6.1.3 | 6.2.1 |
| `langfuse` | 1 | scion-sdk[observability] | 4.18.0 | 5.3.0 |
| `keyring` | 1 | scion-sdk[system] | 25.7.0 | 25.7.0 |
| `feedparser` | 1 | scion-sdk[feeds] | 6.0.14 | 6.0.14 |
| `fastmcp` | 1 | scion-sdk[mcp] | 4.1.3, 4.1.4, 4.1.6, 4.2.3, 4.2.5 | 4.2.6 |
| `fastapi` | 1 | scion-sdk[server] | 0.162.0 | 0.165.1 |
| `ebooklib` | 1 | scion-sdk[workspace] | 0.20 | 0.21 |
| `ccxt` | 1 | scion-sdk[market] | 4.5.88 | 4.5.96 |

### Order

1. `scion-sdk` 0.15.0 releases with the extras (`SCION-CENTRALIZED-CAPABILITIES-R059`), after the pydantic-ai extras of its other branch.
2. `universal-skills` first: its 1.7.0 caps `scion-sdk[mcp]` below 0.14, which makes `arbora` unresolvable on a newer `scion-sdk`. It raises that floor to the release with the extras and releases before any consumer moves.
3. `pipelines` lands `PIPE-GATES-R109`; the gate warns and the weekly audit opens its tracking issue.
4. Core repositories migrate in dependency order: medulla (local bumps only), meristem, arbora, overstory, universal-skills, then axil, tuig, emerald-exchange, repository-manager, mealie-mcp, skill-graphs, arbora-city (no Python change). Each change relocks, so the audit shows the version columns converge.
5. The connector fleet migrates through the existing connector rollout (`scion-sdk` `connector-rollout`), one batch change that rewrites the `test` extra and removes the override.
6. On 2026-12-18 the gate blocks. Any repository still declaring a shared package either has migrated or records a hard incompatibility under `## Dependency exceptions`.

### Open questions

1. `ccxt` exact pins. The `market` extra takes the newest `ccxt`, whose exact pins hold seven shared packages below their newest release in any environment that installs `market`. Recommended: keep it recorded as an exception; if the pins remain, move the one finance connector that uses `ccxt` to its own declaration with the same pins and drop `ccxt` from the SDK.
2. Repositories that do not depend on `scion-sdk` today (axil, tuig, meristem, emerald-exchange, repository-manager). Taking `scion-sdk` adds the connector contracts and the engine client wheel to a frontend or harness environment. Recommended: yes, through dependency groups only (`testing`, `lint`, `release`, `system`, `terminal`), which install nothing at runtime; a runtime dependency on `scion-sdk` is a separate decision of each repository's owner.
3. `pipelines-hooks` and `medulla` are exempt from rule (c) by name. `medulla` sits below the SDK, so a dependency on `scion-sdk` would be a cycle. `pipelines-hooks` installs into the environment of every repository, so a dependency on `scion-sdk` would put its engine client in every hook environment. Both keep rules (a) and (b). Recommended: keep the exemption.
4. A JavaScript counterpart. No `scion-js` package exists, so the commit-time check is Python only and JavaScript repositories (arbora-city, overstory) are covered by the weekly audit. Recommended: revisit when a shared JavaScript package exists.

## Content-addressed check results (PIPE-GATES-R110)

- Question: how does a check run once per distinct input across commit, push, CI and the validator?
- Finding: `run_gate_on` already carries an input digest and publishes `(gate, input digest, verdict)` records (PIPE-GATES-R004.1), and medulla's `scripts/push_gate_evidence.py` already reuses one clippy run inside one invocation under an HMAC ledger. Both are per scope; neither is declared per check or shared across stages.
- Finding: the audit of every layer of medulla (commit, push, manual, validator, `ci`, `light-gates`, release) found the checks in the table that run in more than one place on the same inputs; the table is in medulla `specs/public-engine-contract-and-release/research.md` ("Validation pipeline").
- Finding: GitHub caches are exact-key, written by successful jobs, and a pull request reads only its own and the default branch's; a rolling directory of content-addressed records restored by prefix and saved per run gives green-only, CI-produced reuse without one cache entry per key.
- Finding: parallel jobs of one run cannot reuse each other; reuse removes repeats across stages and runs only, so same-run repeats are removed by editing the workflow (medulla R075.4).
- Decision: the key of a published gate carries the digest of that gate's own code, not of the whole package, so an unrelated change keeps every other result; declarations of the tree-only checks every repository runs are bundled here, and a check that reads git history or the network is not. Two stores, local and CI: a verdict lookup in the engine has no served operation and is a medulla row first.
- Decision: keys are declared by the consumer and computed here; trust is by tier (CI reads only CI results, local reads local and CI results, nothing outside CI writes the CI tier); failures are never stored; a volatile check (external state such as an advisory database) is never reused.
- Rejected: git notes keyed by tree digest (need a push of notes refs and a trust story per writer), and a global compile-style cache of command output (a check is a verdict, not an artifact).

## Advisory security scans (PIPE-GATES-R111)

- Unknown: whether the two security scans belong to the gate sets or beside them.
- Finding: the gate sets decide landing on the eight published gates; a scan inside a set would revert a changeset it was never meant to gate. The repository already reports weekly without blocking (`advisory.yml`), and the ruleset audit fixes exactly one required check (`PIPE-GATES-R048`).
- Decision: the scans are advisory workflows outside every gate set and release lane. The code-scanning analysis runs the pinned `github/codeql-action` on pull requests, pushes to main and a weekly schedule; the dependency review runs `warn-only` with a pull-request comment on every pull request. A blocking posture would need its own row and a gate-set change under review.

## Crypto agility (PIPE-GATES-R112)

- Unknown: whether the cryptographic posture belongs to one document or to per-component policy files.
- Finding: per-component policy files drift and cannot be audited as one posture; the repository already keeps one policy per topic as a reference document (`reference/dependency-policy.md`, `reference/gate-standard.md`).
- Decision: one reference document owns the posture, the inventory categories and the cadence. The inventory check stays advisory; a blocking gate would need its own row and a gate-set change under review. The approved algorithms are the published standards (FIPS 203, FIPS 204, FIPS 205, TLS 1.3, the RFC 10024 hybrid groups); the document adopts them without modification and adds the stopgap sizes for pending migrations.

## Query-security gates (PIPE-GATES-R114)

- Question: how does the interpolation gate avoid the prose false-positive class without a sink worklist?
- Finding: a fleet-internal identifier-interpolation guardrail classifies by sink reachability, because shape-only matching tripped an error message that merely contained a query keyword. The anchored-verb plus clause-marker heuristic removes that class at the source: prose does not start with a statement verb and carry a clause marker. A sink worklist would still miss a query-building helper that never executes inside its own file, so the shape heuristic is the candidacy rule and the sink allow-list is not needed. Documented scope limit: a statement assembled from fragments none of which is SQL-shaped is out of scope; values bind through placeholders and the statement text stays literal.
- Decision: one SQL-shape heuristic (anchored verb + clause marker), no sink worklist, no runtime query-log check in this delivery.
- Question: which interpolations may pass at an identifier slot?
- Finding: the proven guard family is a validation call by name, a one-hop local helper that calls one, a driver quoting primitive, a `*IDENTIFIER*` regex `fullmatch`, an ALL-CAPS module constant and a module-level guard-assigned constant. A value slot has no safe interpolation: only a bound parameter carries a value.
- Decision: value slots always refuse; identifier slots refuse unless a recognized guard wraps the value. `!r`/`!a` conversions count for identifier slots only, where the value is quoted syntax rather than a bare name.
- Question: why does `select-star` exclude test paths while `sql-interpolation` scans them?
- Finding: the star rule targets production queries; fixtures plant violation-shaped values by design (constitution Article XX). Interpolation is injectable wherever it runs, so the interpolation gate scans tests too and its fixtures build violation-shaped sources without gated constructs.
- Decision: test-path exclusions (test directories, `test_*`/`*_test` files, `.test.*`/`.spec.*` files, `conftest.py`) for `select-star` only.
- Question: what is the empty-universe and denominator contract?
- Finding: a gate that reads nothing proves nothing. Both gates print `0 violations in N files` on a clean run, refuse an empty universe with exit 2, and fail closed on a syntax error or a configuration error.
- Decision: empty universe is `CannotRun` (exit 2 everywhere), never a quiet pass.
- Question: which source languages does each gate cover?
- Finding: `sql-interpolation` reads Python AST only; template-literal interpolation into SQL-shaped text in TypeScript is the same risk class but needs the scanner to prove literal boundaries, so it lands as a follow-up row. `select-star` covers `.sql`, Python literals and TypeScript/JavaScript literals; Rust and Go string literals are a follow-up.
- Decision: Python-only interpolation scan in this delivery; `.sql` + Python + TypeScript/JavaScript star scan.
- Question: which gates does the weekly advisory workflow report by default?
- Finding: the advisory default `gates` input delivered with `PIPE-GATES-R114` named no query-security id, so a caller that does not override the input gets no query-security report. The orchestrator approved wiring both ids as a follow-up: the weekly report then carries the findings without a caller decision, while the hooks stay out of every gate set and the advisory run never fails a merge.
- Decision: `PIPE-GATES-R115` adds `sql-interpolation` and `select-star` to the advisory default gates and the gate-standard advisory list; promotion to ci-gates or pre-commit stays a separate decision.

## CI eval gate (PIPE-GATES-R120)

The owner direction of 2026-12-13 routes the CI eval gate here: thresholds, seeding, significance
and caching that block a merge, plus the spec-standard rule for when a feature needs eval rows.
The gate consumes three received sources — the engine's stored sample facts, the harness suite
reports and the first-try reports (bound by `contracts/eval-gate.md`, the report shape already
bound by `contracts/mcp-first-try-report.md`) — and adds no second eval runner. The arbora release
gate stays PIPE-GATES-R107. The three public guides below drove the design (the same cases run
before and after every change, deterministic seeded grading, significance over noise, cached
results by input digest).

Sources:
- https://developers.openai.com/api/docs/guides/evaluation-best-practices
- https://developers.openai.com/api/docs/guides/agent-evals
- https://developers.openai.com/blog/eval-skills

### Grounding

- Entry point: the new `pipelines-hook eval-gate` subcommand (`pipelines_hooks/cli.py`) and the
  CI workflow step that runs it on merge candidates.
- Existing code: the result-reuse path of PIPE-GATES-R110 (`pipelines-hook result-lookup`,
  `result-record`), the spec-standard gate module (`pipelines_hooks/specs/`), the advisory and
  blocking stage machinery of the hooks.
- Existing rows: R107 (the arbora release first-try gate, unchanged), R110 (content-addressed
  check results), R113 (the Lean boundary the engine receipts respect), R119 (the nightly
  audit pattern the meta-correctness journey follows).
- Cross-repo seams (in `contracts/eval-gate.md`): MEDULLA-DECISION-ENGINE-R904.2 (sample facts),
  MERISTEM-RUN-R021.6 (suite reports), ARBORA-FLEET-R094.4 (first-try reports).

### Assumptions

- A-1: the gate runs where the merge happens (CI); it never runs an agent and never stores an
  eval fact. Status: open.
- A-2: the committed configuration is the single threshold source; no environment variable
  holds a threshold. Status: open.
- A-3: an undecided difference blocks the merge (fail closed); a silent pass is never correct.
  Status: open.

### Gap sweep

- crud: R120.1 (one committed configuration; the verdict is the only write)
- consumers: the merge candidates of every ecosystem repository
- config: the configuration file carries floors, seeds, significance level and the reuse knob
- docs: the seam contract `contracts/eval-gate.md`
- observability: every verdict names the run or the reused result key
- security-privacy: the gate reads digests and rates, never prompt text
- performance: R120.3 reuses trusted green results by input digest (R110)
- deploy: n/a: hook code and workflow steps
- non-goals: n/a: the gate runs no agent, scores no source itself and replaces no release gate

### Contradictions

- same-repo: none found for R120; the reuse path extends R110 and the release gate stays R107.
- cross-repo-index: none found; the contract names one provider per source.
- constitution: none found; the gate blocks by evidence, never by opinion.
- ecosystem-boundaries: none found; the gate is pipelines', the runner is meristem's, the facts
  are medulla's, the reports are arbora's.

### Alternatives

- Re-scoring the sources inside the gate. Rejected: the sources are authoritative where they
  live; a second scorer is a second judge the gate would have to calibrate.
- Passing on an undecided difference. Rejected: the guide's significance guidance cuts both
  ways — an undecided difference is not a pass; fail closed keeps the threshold honest.

### Review

- Author: the eval-specs lane
- Reviewer: pending
