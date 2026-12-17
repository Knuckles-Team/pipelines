# Ecosystem boundaries (ecosystem-boundaries)

This standard routes every feature of the Arbora ecosystem to the repository that owns it. It is the one source of truth. Each repository links here from its `AGENTS.md` and its development skill. No repository keeps a copy of these tables.

Every package installs from the public package index. A source checkout, a git dependency, or a path dependency is a development aid only.

## Repository table

Display names are Overstory (`agent-webui`), Tuig (`agent-terminal-ui`),
Scion SDK (`agent-connector-sdk`), Trellis (`agent-utilities`) and Axil Desk
(`geniusbot`, the desktop GUI). Medulla and Arbora retain their names.
Repository slugs, packages, imports, dependency names and spec prefixes below
remain unchanged. The Tuig executable is `tuig`.

| Repository | Owns | Never owns (route it to) | ID prefix | Allowed dependencies |
|---|---|---|---|---|
| medulla | Facts, records, vocabulary and durable state. Storage, query (UQL and natural language), retrieval and ingest. Reasoning, decisions and choices. Code is native Rust. Each row sets latency and memory budgets and names a benchmark. | Served operations, admission and auth (arbora); connector contracts and transports (SDK); run mechanics (AU); views (UIs). | `MEDULLA-` | Rust crates; its own Python client and bindings. No ecosystem Python package. |
| arbora | The one door. Admission, auth, approvals and served operations. The MCP server and multiplexer. A2A serving and routing. The tool and operation registry. Platform config at `~/.config/arbora`. The EG methods served as `eg.*`. | Facts, stores, policy tables and decisions (EG); protocol libraries (SDK); the run loop (AU). | `ARBORA-` | medulla, agent-connector-sdk, and only `agent_utilities.host_ports`, `.harness`, `.runtime` and `.core.paths`. |
| scion-sdk | Connector contracts. Transports: REST, GraphQL, gRPC, MCP, the A2A protocol library and the others. The EG client adapter. Connector ontology pack generation. The connector builder: the `scion-connector` command and the `connector-builder` skill, which generate a connector against exactly one SDK release. | Serving and routing (arbora); facts, storage and pushdown planning (EG). | `SCION-` | medulla client; protocol libraries. |
| meristem | The in-run harness. The run loop, context assembly, fan-out, sandbox runs and replay. Trace event emission. Enforcement of a limit it receives. | An MCP server, server, gateway, API or A2A (arbora). A store, planner, selector, router, retriever or policy (EG). Contracts (SDK). | `MERISTEM-` | agent-connector-sdk; the model client library. No MCP, web server or storage package. |
| overstory | What a person sees in the browser. | Data access other than through arbora; decisions (EG). | `OVERSTORY-` | `arbora.client`; agent-connector-sdk; the arbora-city and arbora-ide npm packages. |
| arbora-city | The city engine, its data-source contract and its embeddable page, published as one npm package. The asset kit and its gates. | Data access (the host, through arbora); facts and decisions (EG); the host page shell (overstory, axil). | `CITY-` | `three` and `zod`; no ecosystem package. |
| arbora-ide | The native editor and development environment, its workspace data-source contract (`WorkspaceSource`), the shell-bridge contract and its embeddable page, published as one npm package. | Data access, admission and channels (arbora); files, terminals, language servers and tasks on a host (the workspace host of repository-manager); facts, changesets and decisions (EG); the host page shell (overstory, axil, understory). | `IDE-` | Open-source editor, terminal, parser and collaboration parts with permissive licences; no ecosystem package. |
| tuig | What a person sees in the terminal. | Data access other than through arbora; decisions (EG). | `TUIG-` | `arbora.client`; agent-connector-sdk. |
| axil | What a person sees in the desktop and chat client. | Data access other than through arbora; decisions (EG). | `AXIL-` | `arbora.client`; agent-connector-sdk; vendored embed builds of arbora-city and arbora-ide. |
| understory | What a person sees on a phone: the mobile app for Android and iOS. | Data access other than through arbora's served operations; decisions (EG); the city engine (arbora-city). | `UNDERSTORY-` | The arbora served-operation HTTP contract only; no ecosystem package. A vendored embed build of arbora-ide is a build artifact, fetched with a digest check, never a package dependency. |
| Connectors (`*-mcp`, `*-api`, `*-agent`) | The behavior of one external system: its venue or API calls, mappings and MCP tools. | Domain maths and stores (EG); shared helpers (SDK); serving to other callers (arbora). | `CONN-<REPO>-` | agent-connector-sdk only. |
| pipelines | Gates, pages, release rules, the spec standard and this standard. | Product behavior of any repository. | `PIPE-` | No ecosystem package. |
| universal-skills | Skill content. | Served operations (arbora); selection of skills (EG). | `US-` | `arbora.client` in skill scripts. |
| skill-graphs | Skill graphs: distilled knowledge packaged as skills, with the contract gate that checks each graph, the flag that enables it and the layout the SDK serves. Content only; no exporter, importer or command line. | Building a graph (universal-skills `skill-graph-builder`); packing and serving (SDK); importing into the store (EG). | `SG-` | agent-connector-sdk only. |

## Routing procedure for a new feature

Route a feature before any code or spec text.

1. Split the feature into parts. Ask the questions below for each part. The first "yes" names the owner.

   | Question about the part | Owner |
   |---|---|
   | Is it a fact, record, vocabulary term, trace record, trust or provenance mark? | EG |
   | Is it a choice? Plans, routing, retrieval and ranking are choices. So are skill, tool and model selection, thresholds, budgets, stop rules and verdicts. | EG |
   | Is it a served operation, an admission check, auth, an approval, or the registry? | arbora |
   | Is it a contract, a schema, or a transport of a tool, source or connector? | SDK |
   | Is it the behavior of one external system? | That connector |
   | Does it apply a received decision inside one run? | AU |
   | Is it what a person sees or does? | Overstory, Tuig, Axil Desk or Understory |
   | Is it a gate, a page or a release rule? | pipelines |

2. Search the owner's specs first: `git grep -n "<term>" -- specs`. Extend an existing row before a new one.
3. File each part as a row in its owner's `specs/`. Link the dependent rows to each other by ID.
   The ingested contracts form a seam graph. Routing uses it: a new requirement that touches a concept finds the owning contract, and so the repositories whose specs to extend on both sides.
4. Write code only in the repository that owns the part. A part that this repository does not own stops here; its row goes to the owner.

A `MERISTEM-` row never decides. It names the decision it receives and the owner prefix that produces it. A threshold in an `MERISTEM-` row is a received value, with a fallback default. If no part is left for the harness, write no `MERISTEM-` row.

## Consumers of a decision

A decision is a choice (see the routing questions above), so Medulla owns it. Every other repository that needs one is a consumer. The rule covers the SDK, connectors and arbora.

- A consumer asks Medulla through the SDK adapter. The adapter is the transport, the runner that calls `Decide`, and the reading of the outcome.
- A consumer holds one thing: the call-site fallback, a received default that answers when Medulla is absent, unbound, abstains, fails or names an option the caller did not offer.
- A consumer never holds a decision-point catalog (question ids with their kind, safety class, log mode or feature schema), candidate or option heuristics, scoring, ranking, or a threshold that decides an outcome. These live in Medulla's `Decide` rows.
- A consumer never obeys an advisory score. The answer is a proposal; authorization stays deterministic in its own owner.
- A new question is filed as a row in Medulla first. The consumer then passes the published question id.


## Worked examples

| Feature | Split and owners |
|---|---|
| Capability index | The index is a fact and a selection. EG stores it and answers selection queries. arbora serves the query. |
| A2A | The SDK holds the protocol library: agent card, task and message types, client, and the server factory as the `[a2a]` extra. arbora serves and routes A2A behind admission and auth. AU has no A2A. |
| Ingest contracts | EG stores each connector's ingest contract as native OWL/RDF under the platform ontology, with SHACL validation. The SDK writes the Turtle from typed declarations. |
| Finance maths (emerald-exchange) | EG runs backtests, risk, signals and strategy maths as native Rust rows. The connector keeps venue calls, order routing and MCP tools, and reaches EG through the SDK adapter. |
| Platform config directory | arbora owns `~/.config/arbora/` and the `ARBORA_CONFIG_DIR` override. Other repositories read config through arbora. |
| Current-plan reads and tool-task dispatch (AU #302, #303) | The plan record and the work-item lease go to EG. The authorized read and the tool-task dispatch become arbora served operations. The request and snapshot models go to the SDK. AU keeps only the run that applies the plan it receives. |
| City view | arbora-city owns the engine, the `CitySource` contract, the mapping catalog and the asset kit. arbora serves every read and stream the city shows. EG stores the facts and the observer log. overstory and axil host the page and bridge the source to arbora. |
| Native IDE | arbora-ide owns the editor, the `WorkspaceSource` contract and the embed page. The workspace host, its own distribution `glebe-connector` in repository-manager, runs where the code is and serves files, terminals, language servers, tasks and ports. The SDK owns the channel declaration. arbora serves the `workspace.*` operations and the one channel endpoint. EG owns draft changesets, per-hunk accept, impact and workspace facts. repository-manager owns checkouts and commits. overstory, axil and understory host the page; a phone is a client, never a location. |
| Web search | Web search is a source category. The searxng connector is the reference connector. arbora selects search tools through it; EG refreshes data through it as a virtual graph. |

## Boundary contracts

Each seam between two repositories is an interface contract in the owning spec. The routing table above names the owner; the contract holds the details.

| Seam | Contract |
|---|---|
| meristem and arbora | [specs/run/contracts/arbora.md](https://github.com/Knuckles-Team/meristem/blob/main/specs/run/contracts/arbora.md) |
| meristem and medulla | [specs/run/contracts/medulla.md](https://github.com/Knuckles-Team/meristem/blob/main/specs/run/contracts/medulla.md) |
| meristem and scion-sdk | [specs/run/contracts/scion-sdk.md](https://github.com/Knuckles-Team/meristem/blob/main/specs/run/contracts/scion-sdk.md) |
| meristem and repository-manager | [specs/run/contracts/repository-manager.md](https://github.com/Knuckles-Team/meristem/blob/main/specs/run/contracts/repository-manager.md) |

## Lean toolchain boundary

Only a connector repository spawns the Lean toolchain: the repository declares the `scion_sdk.connector` entry point and the `lean` or `lake` process call lives inside its connector package. Every other repository — the knowledge engine (medulla) included — reaches machine-checked proofs through the connector's served tools and records the returned receipts through its claim surface; it never wraps a statement into a generated workspace project and never runs the checker itself. The published gate `lean-boundary` (stages pre-push and manual; `pipelines-hook lean-boundary`) enforces the rule over the tracked Python and Rust sources of a repository and refuses a spawn outside a connector repository with `LEAN_SPAWN_OUTSIDE_CONNECTOR <path>:<line>` (`PIPE-GATES-R113`). It enters no gate set; consumer repositories wire it at pre-push.

## Forbidden-import matrix

This matrix is guidance for reviews and for each repository's own tests. A module prefix matches itself and its submodules. An allowed prefix stays permitted inside a forbidden prefix.

| Repository | Must not import | Except |
|---|---|---|
| medulla | `arbora`, `agent_utilities`, `scion_sdk`, `agent_webui`, `agent_terminal_ui`, `geniusbot` | |
| arbora | `agent_utilities`, `agent_webui`, `agent_terminal_ui`, `geniusbot` | `agent_utilities.host_ports`, `agent_utilities.harness`, `agent_utilities.runtime`, `agent_utilities.core.paths` |
| agent-connector-sdk | `agent_utilities`, `arbora`, `agent_webui`, `agent_terminal_ui`, `geniusbot` | |
| agent-utilities | `arbora`, UI packages, `fastmcp`, `mcp`, `starlette`, `uvicorn`, `fastapi`, `a2a`, storage packages (`neo4j`, `falkordb`, `real_ladybug`, `kuzu`, `psycopg`, `asyncpg`, `sqlalchemy`, `redis`, `pymongo`, `qdrant_client`, `chromadb`, `lancedb`, `duckdb`, `aiosqlite`) | |
| agent-webui, agent-terminal-ui, geniusbot | `epistemic_graph`, `arbora`, `agent_utilities`, the other UI packages | `arbora.client` |
| Connectors | `agent_utilities`, `arbora`, `epistemic_graph`, UI packages | |
| pipelines | Every ecosystem package | |
| universal-skills | `epistemic_graph`, `arbora`, `agent_utilities`, UI packages | `arbora.client` |
| arbora-ide | Any ecosystem package; `fetch`, `WebSocket`, `EventSource` and `XMLHttpRequest` in the editor and source modules | |
| repository-manager workspace host (`glebe_connector`) | `repository_manager`, `agent_utilities`, `arbora`, `epistemic_graph`, UI packages | |
| repository-manager (`repository_manager`) | `glebe_connector` | |

No repository declares a `[tool.uv.sources]` git, path or URL entry for `epistemic-graph`.
| Connector decision points (SDK `scion_sdk/decide`) | The SDK keeps the transport, the runner that calls `Decide`, the outcome reading and call-site helpers that take the caller's fallback. The point catalog (`connector.tool`, `connector.triage`, `connector.writeback`, `connector.path_preference`), the option heuristics and the choice of the winning option are Medulla's. |
