# Connector surface standard (connector-surface)

Every connector accounts for its whole MCP surface. The platform builds agents, plans and routes from that surface, so a missing part is a missing capability. This standard names the parts. The `connector-surface-audit` gate checks them from the package alone. The `surface` member of `connector-standard` runs it in strict mode in every connector repository. Rows: `PIPE-GATES-R014` and its children.

The Scion SDK owns the shared machinery (`SCION-CONNECTOR-CONTROL-R916`). A connector declares its parts as data and writes no Turtle, pack builder or serving code. The connector-builder scaffold generates every part for a new connector and backfills an existing one (`US-CONNECTOR-BUILDER-R011.15` to `R011.18`).

## Required parts

| Part | Requirement | Where it lives |
|---|---|---|
| Entry point | Exactly one `scion_sdk.connector` entry point. No `skill_providers`, `ontology_providers` or `source_connector_providers` group, and no plugin group outside the SDK namespace. | `pyproject.toml` |
| Tools | One typed tool per upstream operation. No tool takes an `action` argument that routes to several operations. No registration passes `action_dispatch=True`. | `Connector(api=...)` client methods, or `@<server>.tool` |
| Resources | At least one declared data resource. | `source_meta(...)` in `<package>/connector_sources.py`, or `@<server>.resource` |
| Skills | At least one skill. Every tool is named by a packaged skill or prompt. No `SKILL.md` outside the package skills directory; one inside a packaged skill folder is a file of that skill. | `<package>/skills/<name>/SKILL.md` |
| Prompts | At least one operator-agent prompt, and one business-role prompt per declared business role. Each prompt is a complete agent definition (below). | `<package>/prompts/<name>.json` |
| Agent rows | Every served prompt is named by exactly one requirement row, and every row that names a prompt names a served one (below). | `specs/connector-content/requirements.md` |
| Served | The package hands its content to the SDK, which serves skills, prompts, ontology and shapes over MCP. | `Connector(...)` |
| Ontology | Packaged Turtle with at least one class. Every class reaches a core class (`https://knuckles-team.github.io/ontology/core#`) through `rdfs:subClassOf`. No `owl:imports` of the core ontology. | `<package>/ontology/*.ttl` |
| Tool-use contracts | At least one contract. Each contract names a task and its ordered steps. Each step names its tool, params and result fields. The steps declare at least one refusal shape. Every tool is called by a contract step. | `CONTRACTS` in `<package>/connector_contracts.py` |
| Links | Every prompt and skill is linked to the task it serves and the tools it uses. A contributor skill (`<name>-development`) is exempt. Every tool is named by a link that carries a prompt or skill. | `LINKS` |
| Data locations | At least one location. Each names the classes it holds, the instance or store that holds them, and the tool that reads them. A route parameter and a federation key name how a request reaches that instance. | `LOCATIONS` |
| Business roles | At least one business role the connector serves. | `ROLES` |

## Connector declaration

A connector states its profile and its vendored content in `pyproject.toml`. Both keys are optional; an unknown key, an unknown profile or a refused path is a `declaration` gap, and the full profile then applies.

```toml
[tool.pipelines.connector]
profile = "content-only"              # "full" (default) or "content-only"
vendored = ["<package>/upstream"]     # third-party content kept byte-identical to its source
```

- **Full** (the default) needs every part in the table above.
- **Content-only** is for a connector that serves packaged skills and skill files and no tool. It needs the entry point, at least one packaged skill and no stray `SKILL.md`, an ontology that rolls up to core, SHACL shapes under `<package>/ontology/shapes/*.ttl`, and a server that builds and registers no tool, so the engine attaches its pack. It needs no tools, resources, prompts, tool-use contracts, links, data locations or business roles; a packaged prompt must still carry `instructions.core_directive`. A registered tool is a `tools` gap. The other `connector-standard` members, the spec, docs and release gates apply unchanged.
- **Vendored** paths (a file or a directory, relative to the root) hold verbatim third-party content. The codespell member, the skill path check and the stray-skill count leave them out; the security and secret checks do not. A path must exist, stay inside the repository and not cover the package itself.

## The geospatial rollup

A geospatial connector maps its ingest streams onto medulla's geospatial-v1
module through its `ontology_class` hints and never re-declares a domain
class; its own ontology file holds only its lifecycle bookkeeping (the
mapping contract: `connector-geospatial-mapping.md`). The audit enforces the
rollup: `--geospatial-ontology <dir>` reads the `*.ttl` files of the
geospatial ontology directory and checks every `source_meta(...)` stream of
the audited package — a stream with no `ontology_class` hint, or a hint the
ontology does not declare, is a `geospatial` gap naming the stream and the
hint. Point the option at the directory that holds the rollup module
(`geospatial-v1.ttl`); a family whose streams also roll up onto the modules
they own (weather onto environment-v1) points at the directory holding all
of them. Without the option the part never fires and the audit's shape is
unchanged. Rows: `PIPE-GATES-R014.16`.

## Prompts are agent definitions

The platform builds an agent from each connector prompt, so each prompt is a system-prompt candidate. A prompt file states the whole agent:

```json
{
  "title": "Incident dispatcher",
  "identity": {"role": "Incident dispatcher", "goal": "Close resolved incidents within one day."},
  "instructions": {"core_directive": "You are the incident dispatcher. ..."},
  "agent": {
    "kind": "business-role",
    "business_role": "dispatcher",
    "tools": ["demo_list_incidents", "demo_close_incident"],
    "skills": ["demo-read"],
    "data": {"reads": ["incidents"], "writes": ["incidents"]},
    "guardrails": {"approval_required": ["demo_close_incident"], "never": ["Close an incident without a reason."]},
    "outputs": ["A closed incident with its reason."]
  }
}
```

- `kind` is `operator` or `business-role`. A business-role prompt names its `business_role`.
- `tools` are tools that the connector's tool-use contracts call.
- `skills` are packaged skill directory names.
- `data.reads` and `data.writes` are declared data location names.
- `guardrails.never` holds at least one rule. Destructive tools belong in `approval_required`.
- `outputs` holds at least one expected output.
- A link names the prompt with its task, skills and tools.

## Declaration module

```python
from scion_sdk.surface_contracts import BusinessRole, DataLocation, Refusal, SurfaceLink, ToolStep, ToolUseContract

CONTRACTS = (
    ToolUseContract(
        "close-incident",
        (
            ToolStep("demo_list_incidents", params=("status",), result=("id", "title")),
            ToolStep(
                "demo_close_incident",
                params=("incident_id",),
                result=("id", "state"),
                refusals=(Refusal("NOT_FOUND", "no incident has the id"),),
            ),
        ),
    ),
)
LINKS = (
    SurfaceLink(
        "close-incident",
        tools=("demo_list_incidents", "demo_close_incident"),
        prompts=("demo-operator", "demo-dispatcher"),
        skills=("demo-read",),
    ),
)
LOCATIONS = (DataLocation("incidents", ("Incident",), "DEMO_URL", "demo_list_incidents", federation_key="id"),)
ROLES = (BusinessRole("dispatcher", tasks=("close-incident",)),)
```

The SDK renders the declarations as the served resource `ontology://<connector>/contracts.ttl`. Its classes extend core classes. The engine imports them with the connector pack. It answers "how do I execute task X" from the contracts and resolves routing from the data locations. A packaged Turtle file that types individuals with the same vocabulary also counts.

A package may keep the served order in modules inside its package and re-export the five tuples from the declaration module: the gate follows the in-package imports from `<package>/connector_contracts.py` and reads the declarations of every reachable module with the same rules, and only reachable modules count — a sibling module no import reaches holds no served declaration. A cycle, a star import, a name the imported module does not bind, a module that does not parse or a tuple built by any other means than builder calls, literals and imported names is a CANNOT RUN (exit 2) naming the module and the line, never a silent pass. Rows: `PIPE-GATES-R014.17`.

## Destructive operations

A connector declares which operations are destructive, once, and defines no guard of its own.

- A client method the SDK derives as a tool is destructive when its HTTP verb is `DELETE` or its name holds a destructive word (`delete`, `destroy`, `drop`, `purge`, `remove`, `deactivate`, `revoke`, `terminate`, `wipe`, `erase`, `truncate`, `kill`, `prune`, `uninstall`, `unassign`). Any other destructive method carries `@destructive_operation`.
- A tool registered by hand declares itself with `destructive_operation`, `destructive_actions` or `destructive_hint=True`.
- The declaration becomes the MCP `destructiveHint` annotation. The gateway reads it and decides whether the principal may make the call; the SDK refuses the call without a live confirmation.
- The one per-call argument is `confirm`. The one operator setting is `SCION_ALLOW_DESTRUCTIVE`. A parameter such as `allow_destructive` or a setting such as `<NAME>_ALLOW_DESTRUCTIVE` or `<NAME>_ALLOW_DELETE` is a gap (`PIPE-GATES-R014.13`).

## The gate

```bash
pipelines-hook connector-surface-audit [--root DIR] [--strict] [--markdown]
pipelines-hook connector-surface-audit --fleet DIR --ref origin/main --markdown   # census
```

- It reads the checkout only. It imports no connector and writes no file.
- In a connector repository the `surface` member, and `connector-api-parity`, build the server in the connector's own interpreter and count the tools it registers, so SDK-derived tools count. A server that does not build fails closed in CI. The interpreter is `$PIPELINES_CONNECTOR_PYTHON`, else `.venv`, else `uv run --frozen python`. The fleet census reads source only, so its tool names are a static estimate.
- `--fleet` reads each repository at the ref through `git archive`, so shared checkouts stay unchanged.
- Each gap starts with its part name, for example `contracts:` or `prompts:`. Per-tool gaps list every tool name.
- `--markdown` prints totals, a per-part count and one fix checklist per failing connector.
- The SDK self-check (`python -m scion_sdk.testing.surface_check <package>`) proves the same parts against the live server. It also checks that every named tool, prompt and skill is served.
- The gate exits 0 when clean, 1 on a gap in strict mode, and 2 when it cannot run. It has no baseline and no suppression.

## Cross-connector use cases

A connector's classes are useful when they join with the classes other connectors serve. Every connector spec must carry a `## Cross-connector use cases` section in its `spec.md`. The section holds at least 3 competency questions. Each question joins this connector's classes with classes served by at least 2 other fleet connectors. It names the classes and the connectors. Each question states four parts:

| Part | Content |
|---|---|
| Join keys | The shared identities that make the join reachable: a common catalog id, a vessel identity, coordinates plus a time window, a document id, a chemical identifier. |
| OWL | The axioms and object properties that make the join reachable from the engine. Every range is a declared core class. |
| SHACL | The shapes that constrain the joined data: cardinality, datatype, value ranges and units. |
| UQL | The query sketch the engine runs over the joined data. |

The `spec-standard` gate refuses a connector spec without the section (PIPE-CONNSPEC-R193). The connector-builder scaffold generates the section skeleton from the connector brief. The generated ontology test asserts every declared join property exists and its range is a declared core class.

## Connector naming

New connectors are named `<creative-name>-connector`: a creative, intent-describing name, not a generic one, plus the suffix `-connector`. The package is `<creative_name>_connector`. The scaffold refuses a name already taken on the public package index or as a repository in the organization. A name lookup that cannot complete refuses instead of guessing (PIPE-CONNSPEC-R194; the scaffold that enforces it lives in the universal-skills connector-builder skill).

## Overlap search: fewest connectors wins

The fleet rule is fewest connectors: overlapping sources share one connector. Before scaffolding a new connector repository, the generator must search the workspace manifest (the repository-manager seed shape: connector repositories with their descriptions) and the core catalog for a connector that already covers the domain or the record classes of the brief. When one exists, the generator must refuse to scaffold, name the covering connector and offer the extension path: extend that connector instead of creating a new repository. A manifest that does not load refuses instead of guessing; a manifest without connectors declares no overlap. The universal-skills connector-builder scaffold enforces this from its brief step (`US-CONNECTOR-BUILDER-R020.9`; row PIPE-CONNSPEC-R195).

## One requirement row per agent

Each prompt is an agent, so each has its own row in the `specs/connector-content/requirements.md` of the repository that serves it. Two prompts with the same goal and the same tools are one agent: keep the better prompt and delete the other. A kept pair differs in the job or in what it may change.

A row names its prompt in the fixed field ``Agent prompt: `<prompt id>`.`` (the prompt file name without `.json`) and states these labels (the order is free, but a row that must also satisfy the readiness checks puts `Refuses:` directly after a one-sentence `Outcome:` and states its refusals as `CODE_ONE, CODE_TWO.`):

1. `Trigger:` when a client lists or runs the prompt.
2. `Outcome:` whose job the agent does and what the person gets, in one sentence.
3. `Uses:` the connector tools it calls, by name, grouped when there are many.
4. `May change:` what it changes without asking, or `nothing` for a read-only agent.
5. `Waits for approval:` what it changes only after the person agrees, or `nothing`.
6. `Refuses:` when it declines and what it says it will not do.
7. `Depends:` and `Proving test:` as for every row.

A row states only what the prompt and the tools do. `Uses` names tools the prompt names and the connector serves. `May change` and `Waits for approval` follow the tools' read-only and destructive annotations: a tool that changes state is never listed under `May change` unless the prompt lets the agent call it unasked. A row for an agent that records into the knowledge graph says so under `May change`.

The `agents` part of the audit reports a served prompt that no row names, a prompt that more than one row names, and a row that names a prompt the package does not serve. `connector-surface-audit --fleet <dir> --ref <ref> --agents` lists every agent of a fleet with its kind and row. The delivery pages render the same rows with their computed status, so the agents of the ecosystem are listed from the specs and never from a second catalogue. Rows: `PIPE-GATES-R014.18`.
