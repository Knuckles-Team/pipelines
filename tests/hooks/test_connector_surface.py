"""connector-surface-audit: the connector surface standard, read from the package (PIPE-GATES-R014)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks import cli
from pipelines_hooks.connector import served_tools, standard, surface
from pipelines_hooks.core.errors import CannotRun, Unavailable
from pipelines_hooks.hygiene import connector_surface as audit

pytestmark = pytest.mark.spec("PIPE-GATES-R014")

PARENT = """@prefix : <https://knuckles-team.github.io/ontology/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<https://knuckles-team.github.io/ontology/core> a owl:Ontology ; rdfs:comment "parent # not a comment ." .
:Document a owl:Class ; rdfs:label "Document" .
:Ticket a owl:Class .
"""

LINKED = """@prefix : <https://knuckles-team.github.io/ontology/core#> .
@prefix d: <http://example.org/demo#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<http://example.org/demo> a owl:Ontology .
d:Incident a owl:Class ; rdfs:comment \"\"\"A ticket.
Spans lines.\"\"\" ; rdfs:subClassOf :Ticket .
d:MajorIncident a owl:Class ; rdfs:subClassOf d:Incident .
"""

IMPORTS_CORE = LINKED.replace(
    "<http://example.org/demo> a owl:Ontology .",
    "<http://example.org/demo> a owl:Ontology ; owl:imports <https://knuckles-team.github.io/ontology/core> .",
)

ORPHAN = """@prefix d: <http://example.org/demo#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
d:Widget a owl:Class .
"""

PYPROJECT = """[project]
name = "demo-mcp"
[project.entry-points."scion_sdk.connector"]
demo-mcp = "demo_mcp:connector"
"""

INIT = """from scion_sdk.connector import Connector
from demo_mcp.api_client import Api
connector = Connector(api=Api, tools="demo_mcp.mcp_server")
"""

API = """class ApiBase:
    def request(self): ...
class Api(ApiBase):
    def list_incidents(self, status: str = "open"): ...
    def close_incident(self, incident_id: str): ...
    def _private(self): ...
"""

SOURCES = """from scion_sdk.ingest.live_declaration import source_meta
SOURCES = [
    source_meta(tool="demo_list_incidents", source_id="incidents", record_type="Incident"),
    source_meta(tool="demo_close_incident", source_id="closed_incidents", record_type="Incident"),
]
"""

CONTRACTS = """from scion_sdk.surface_contracts import BusinessRole, DataLocation, Refusal, SurfaceLink, ToolStep, ToolUseContract
CONTRACTS = (
    ToolUseContract(
        task="close-incident",
        steps=(
            ToolStep("demo_list_incidents", params=("status",), result=("id", "title")),
            ToolStep(tool="demo_close_incident", params=["incident_id"], result=["id", "state"],
                     refusals=[Refusal("NOT_FOUND", "no incident has the id")]),
        ),
    ),
)
LINKS = (
    SurfaceLink("close-incident", tools=("demo_list_incidents", "demo_close_incident"),
                prompts=("demo-operator", "demo-dispatcher"), skills=("demo-read",)),
)
LOCATIONS = (DataLocation("incidents", ("Incident",), "DEMO_URL", "demo_list_incidents", federation_key="id"),)
ROLES = (BusinessRole("dispatcher", tasks=("close-incident",)),)
"""

SKILL = "---\nname: demo-read\n---\nUse demo_list_incidents, then demo_close_incident.\n"


def _prompt(kind: str = "operator", **agent: object) -> str:
    body: dict[str, object] = {
        "kind": kind,
        "tools": ["demo_list_incidents", "demo_close_incident"],
        "skills": ["demo-read"],
        "data": {"reads": ["incidents"], "writes": ["incidents"]},
        "guardrails": {"approval_required": ["demo_close_incident"], "never": ["Close an incident without a reason."]},
        "outputs": ["A closed incident with its reason."],
    }
    if kind == "business-role":
        body["business_role"] = "dispatcher"
    body.update(agent)
    return json.dumps(
        {
            "title": f"Demo {kind}",
            "identity": {"role": "Incident operator", "goal": "Close resolved incidents."},
            "instructions": {"core_directive": "Operate demo incidents."},
            "agent": body,
        }
    )


def _connector(root: Path, *, ontology: str = LINKED, contracts: str | None = CONTRACTS, **files: str) -> Path:
    pkg = root / "demo_mcp"
    (pkg / "skills" / "demo-read").mkdir(parents=True)
    (pkg / "skills" / "demo-read" / "SKILL.md").write_text(SKILL)
    (pkg / "prompts").mkdir()
    (pkg / "prompts" / "demo-operator.json").write_text(_prompt())
    (pkg / "prompts" / "demo-dispatcher.json").write_text(_prompt("business-role"))
    (pkg / "ontology" / "shapes").mkdir(parents=True)
    (pkg / "ontology" / "demo.ttl").write_text(ontology)
    (pkg / "ontology" / "shapes" / "demo.shacl.ttl").write_text("")
    (pkg / "__init__.py").write_text(INIT)
    (pkg / "api_client.py").write_text(API)
    (pkg / "mcp_server.py").write_text("")
    (pkg / "connector_sources.py").write_text(SOURCES)
    if contracts is not None:
        (pkg / "connector_contracts.py").write_text(contracts)
    for name, text in files.items():
        (pkg / name.replace("__", ".")).write_text(text)
    (root / "pyproject.toml").write_text(PYPROJECT)
    return root


def _parents(tmp_path: Path) -> set[str]:
    parent = tmp_path / "parent"
    parent.mkdir()
    (parent / "core-v1.ttl").write_text(PARENT)
    return audit.parent_terms(parent)


def _gaps(record: dict, part: str) -> list[str]:
    return [g for g in record["gaps"] if g.startswith(part + ":")]


def test_parser_keeps_hash_iris_and_ignores_literals(tmp_path: Path) -> None:
    assert _parents(tmp_path) == {
        "https://knuckles-team.github.io/ontology/core#Document",
        "https://knuckles-team.github.io/ontology/core#Ticket",
    }


@pytest.mark.spec("PIPE-GATES-R014.1")
def test_complete_connector_has_no_gaps(tmp_path: Path) -> None:
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp"), _parents(tmp_path))
    assert record["gaps"] == []
    assert record["complete"] and record["served"] and record["parent_linked"]
    assert record["tools"]["names"] == ["demo_close_incident", "demo_list_incidents"]
    assert record["declarations"]["contracts"] == 1 and record["declarations"]["roles"] == 1
    assert record["prompts"]["kinds"] == {"demo-dispatcher": "business-role", "demo-operator": "operator"}


@pytest.mark.spec("PIPE-GATES-R014.2")
def test_routed_tools_are_the_standard_shape_and_action_dispatch_is_a_gap(tmp_path: Path) -> None:
    server = (
        "@mcp.tool(tags={'x'})\nasync def demo_incidents(action: str, params_json: str = '{}'): ...\n"
        "@mcp.tool()\nasync def demo_page(method: str, page_id: str = ''): ...\n"
        "register_tool_surface(mcp, action_dispatch=True)\n"
    )
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", mcp_server__py=server), _parents(tmp_path))
    tools = _gaps(record, "tools")
    assert tools == ["tools: action_dispatch=True in demo_mcp/mcp_server.py"]
    assert "routed" not in record["tools"]


@pytest.mark.spec("PIPE-GATES-R014.2")
def test_no_tools_and_no_resources_are_gaps(tmp_path: Path) -> None:
    root = _connector(tmp_path / "demo-mcp")
    (root / "demo_mcp" / "__init__.py").write_text("")
    (root / "demo_mcp" / "connector_sources.py").unlink()
    record = audit.audit_connector(root, _parents(tmp_path))
    assert _gaps(record, "tools")[0].startswith("tools: no tool registered")
    assert _gaps(record, "resources")[0].startswith("resources: no data resource")
    assert _gaps(record, "served")


@pytest.mark.spec("PIPE-GATES-R014.2")
def test_a_derived_surface_serves_the_tool_names_its_sources_declare(tmp_path: Path) -> None:
    parents = _parents(tmp_path)
    root = _connector(tmp_path / "demo-mcp")
    sources = root / "demo_mcp" / "connector_sources.py"
    sources.write_text(
        "from scion_sdk.ingest.live_declaration import source_meta\n"
        'SOURCES = [source_meta(tool="demo_incidents", source_id="incidents", record_type="Incident")]\n'
    )
    record = audit.audit_connector(root, parents)
    # The condensed read: the served names are the source declarations' tool names,
    # never the client's method names; the contracts and the links answer to them.
    assert record["tools"]["names"] == ["demo_incidents"]
    assert "contracts: 1 tool(s) with no tool-use contract: demo_incidents" in record["gaps"]
    assert "links: 1 tool(s) no skill or prompt links: demo_incidents" in record["gaps"]
    # A derived surface whose sources declare no tool keeps the method read.
    sources.write_text(
        "from scion_sdk.ingest.live_declaration import source_meta\n"
        'SOURCES = [source_meta(source_id="incidents", record_type="Incident")]\n'
    )
    record = audit.audit_connector(root, parents)
    assert record["tools"]["names"] == ["demo_close_incident", "demo_list_incidents"]


@pytest.mark.spec("PIPE-GATES-R014.3")
def test_prompts_must_be_complete_agent_definitions(tmp_path: Path) -> None:
    root = _connector(tmp_path / "demo-mcp")
    prompts = root / "demo_mcp" / "prompts"
    (prompts / "demo-operator.json").write_text(
        _prompt(tools=["demo_unknown"], skills=[], data={}, guardrails={"never": []}, outputs=[])
    )
    (prompts / "loose.json").write_text(json.dumps({"instructions": {"core_directive": "Do it."}}))
    record = audit.audit_connector(root, _parents(tmp_path))
    gaps = _gaps(record, "prompts")
    for expected in (
        "prompts: demo-operator: names no skills",
        "prompts: demo-operator: names no data read or written",
        "prompts: demo-operator: states no never-do guardrail",
        "prompts: demo-operator: states no outputs",
        "prompts: demo-operator: tools no tool-use contract calls: demo_unknown",
        "prompts: loose: not an agent definition (no agent object)",
    ):
        assert expected in gaps


@pytest.mark.spec("PIPE-GATES-R014.3")
def test_a_connector_needs_an_operator_prompt(tmp_path: Path) -> None:
    root = _connector(tmp_path / "demo-mcp")
    (root / "demo_mcp" / "prompts" / "demo-operator.json").unlink()
    record = audit.audit_connector(root, _parents(tmp_path))
    assert "prompts: no operator-agent prompt" in record["gaps"]


@pytest.mark.spec("PIPE-GATES-R014.3")
def test_every_business_role_needs_a_business_role_prompt(tmp_path: Path) -> None:
    contracts = CONTRACTS.replace(
        'ROLES = (BusinessRole("dispatcher"', 'ROLES = (BusinessRole("auditor"), BusinessRole("dispatcher"'
    )
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", contracts=contracts), _parents(tmp_path))
    assert _gaps(record, "prompts") == ["prompts: business role auditor has no business-role prompt"]


@pytest.mark.spec("PIPE-GATES-R014.4")
def test_orphans_and_imports_of_core_are_ontology_gaps(tmp_path: Path) -> None:
    orphan = audit.audit_connector(_connector(tmp_path / "a" / "demo-mcp", ontology=ORPHAN), _parents(tmp_path))
    assert _gaps(orphan, "ontology") == [
        "ontology: demo_mcp/ontology/demo.ttl: 1 class(es) do not roll up to a core class: Widget"
    ]
    imports = audit.audit_connector(
        _connector(tmp_path / "b" / "demo-mcp", ontology=IMPORTS_CORE), _parents(tmp_path / "b")
    )
    assert _gaps(imports, "ontology") == [
        "ontology: demo_mcp/ontology/demo.ttl: owl:imports of the core ontology (extend core classes instead)"
    ]
    assert not imports["parent_linked"]


@pytest.mark.spec("PIPE-GATES-R014.4")
def test_without_parent_files_the_core_namespace_is_the_parent(tmp_path: Path) -> None:
    assert audit.audit_connector(_connector(tmp_path / "demo-mcp"))["gaps"] == []


GEOSPATIAL = """@prefix : <https://knuckles-team.github.io/ontology/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
:EarthquakeEvent a owl:Class .
:Fix a owl:Class .
"""

SOURCES_HINTED = """from scion_sdk.ingest.live_declaration import source_meta
SOURCES = [source_meta(tool="demo_list_incidents", source_id="usgs", record_type="EarthquakeEvent", ontology_class="EarthquakeEvent")]
"""

SOURCES_UNMAPPED = """from scion_sdk.ingest.live_declaration import source_meta
SOURCES = [source_meta(tool="demo_list_incidents", source_id="usgs", record_type="EarthquakeEvent", ontology_class="Dragon")]
"""


def _geospatial(tmp_path: Path) -> set[str]:
    directory = tmp_path / "geospatial"
    directory.mkdir(exist_ok=True)
    (directory / "geospatial-v1.ttl").write_text(GEOSPATIAL)
    return audit.parent_terms(directory)


@pytest.mark.spec("PIPE-GATES-R014.16")
def test_geospatial_hints_resolve_against_the_geospatial_ontology(tmp_path: Path) -> None:
    root = _connector(tmp_path / "a" / "demo-mcp", connector_sources__py=SOURCES_HINTED)
    record = audit.audit_connector(root, _parents(tmp_path), geospatial=_geospatial(tmp_path))
    assert _gaps(record, "geospatial") == []
    assert record["geospatial"] == {"streams": 1, "unresolved": []}
    assert record["complete"] is True


@pytest.mark.spec("PIPE-GATES-R014.16")
def test_an_unresolved_or_missing_geospatial_hint_is_a_gap(tmp_path: Path) -> None:
    parents = _parents(tmp_path)
    root = _connector(tmp_path / "b" / "demo-mcp", connector_sources__py=SOURCES_UNMAPPED)
    record = audit.audit_connector(root, parents, geospatial=_geospatial(tmp_path))
    assert _gaps(record, "geospatial") == [
        "geospatial: stream demo_list_incidents maps onto 'Dragon', which the geospatial ontology does not declare"
    ]
    assert "geospatial" in record["missing"]
    assert record["geospatial"]["unresolved"] == ["Dragon"]
    assert record["complete"] is False

    # A stream with no hint at all is the same violation: the mapping contract maps every stream.
    unmapped = _connector(tmp_path / "c" / "demo-mcp")
    record = audit.audit_connector(unmapped, parents, geospatial=_geospatial(tmp_path))
    assert _gaps(record, "geospatial") == [
        "geospatial: stream demo_list_incidents declares no ontology_class hint (the mapping contract maps every stream)",
        "geospatial: stream demo_close_incident declares no ontology_class hint (the mapping contract maps every stream)",
    ]

    # Without the option the part never fires: the audit's shape is unchanged.
    plain = audit.audit_connector(_connector(tmp_path / "d" / "demo-mcp"))
    assert "geospatial" not in plain
    assert "geospatial" not in plain["missing"]


AGGREGATOR = """from .contracts_01 import CONTRACTS as _CONTRACTS_01
from .contracts_02 import LINKS as _LINKS_02
from .contracts_03 import LOCATIONS as _LOCATIONS_03, ROLES as _ROLES_03

CONTRACTS = _CONTRACTS_01
LINKS = (*_LINKS_02,)
LOCATIONS = _LOCATIONS_03 + ()
ROLES = _ROLES_03
"""

CONTRACTS_01 = """from scion_sdk.surface_contracts import Refusal, ToolStep, ToolUseContract

CONTRACTS = (
    ToolUseContract(
        task="close-incident",
        steps=(
            ToolStep("demo_list_incidents", params=("status",), result=("id", "title")),
            ToolStep(tool="demo_close_incident", params=["incident_id"], result=["id", "state"],
                     refusals=[Refusal("NOT_FOUND", "no incident has the id")]),
        ),
    ),
)
"""

LINKS_02 = """from scion_sdk.surface_contracts import SurfaceLink

LINKS = (
    SurfaceLink("close-incident", tools=("demo_list_incidents", "demo_close_incident"),
                prompts=("demo-operator", "demo-dispatcher"), skills=("demo-read",)),
)
"""

LOCATIONS_ROLES_03 = """from scion_sdk.surface_contracts import BusinessRole, DataLocation

LOCATIONS = (DataLocation("incidents", ("Incident",), "DEMO_URL", "demo_list_incidents", federation_key="id"),)
ROLES = (BusinessRole("dispatcher", tasks=("close-incident",)),)
"""

SPLIT_MODULES = {"contracts_01.py": CONTRACTS_01, "contracts_02.py": LINKS_02, "contracts_03.py": LOCATIONS_ROLES_03}


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_a_single_file_and_an_aggregator_report_the_same_findings(tmp_path: Path) -> None:
    parents = _parents(tmp_path)
    single = audit.audit_connector(_connector(tmp_path / "single" / "demo-mcp", contracts=CONTRACTS), parents)
    split = audit.audit_connector(
        _connector(tmp_path / "split" / "demo-mcp", contracts=AGGREGATOR, **SPLIT_MODULES), parents
    )
    assert single["gaps"] == split["gaps"] == []
    assert single["missing"] == split["missing"] and split["complete"]
    for key in ("contracts", "links", "locations", "roles"):
        assert single["declarations"][key] == split["declarations"][key] == 1
    assert single["declarations"]["sources"] == ["connector_contracts.py"]
    assert split["declarations"]["sources"] == [
        "connector_contracts.py",
        "contracts_01.py",
        "contracts_02.py",
        "contracts_03.py",
    ]


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_a_declaration_in_an_unreachable_module_is_not_read(tmp_path: Path) -> None:
    stray = """from scion_sdk.surface_contracts import ToolUseContract

CONTRACTS = (ToolUseContract(task="orphan", steps=()),)
"""
    root = _connector(tmp_path / "demo-mcp", contracts=CONTRACTS, **{"stray_declarations.py": stray})
    record = audit.audit_connector(root, _parents(tmp_path))
    assert record["gaps"] == []
    assert record["declarations"]["contracts"] == 1
    assert "stray_declarations.py" not in record["declarations"]["sources"]


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_a_star_import_cannot_run(tmp_path: Path) -> None:
    root = _connector(
        tmp_path / "demo-mcp", contracts="from .contracts_01 import *\n", **{"contracts_01.py": CONTRACTS_01}
    )
    with pytest.raises(CannotRun, match=r"connector_contracts\.py:1: star import"):
        audit.audit_connector(root, _parents(tmp_path))


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_an_import_cycle_cannot_run(tmp_path: Path) -> None:
    cycle = CONTRACTS_01 + "\nfrom .connector_contracts import CONTRACTS as _BACK\n"
    root = _connector(
        tmp_path / "demo-mcp",
        contracts=AGGREGATOR,
        **{"contracts_01.py": cycle, "contracts_02.py": LINKS_02, "contracts_03.py": LOCATIONS_ROLES_03},
    )
    with pytest.raises(CannotRun, match=r"contracts_01\.py:\d+: import cycle"):
        audit.audit_connector(root, _parents(tmp_path))


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_an_unresolvable_name_cannot_run(tmp_path: Path) -> None:
    parents = _parents(tmp_path)
    root = _connector(
        tmp_path / "demo-mcp",
        contracts="from .contracts_01 import CONTRACTS, GHOST\n",
        **{"contracts_01.py": CONTRACTS_01},
    )
    with pytest.raises(CannotRun, match=r"connector_contracts\.py:1: GHOST is not defined by contracts_01\.py"):
        audit.audit_connector(root, parents)
    absent = _connector(tmp_path / "other" / "demo-mcp", contracts="from .contracts_99 import CONTRACTS\n")
    with pytest.raises(CannotRun, match=r"connector_contracts\.py:1: contracts_99 does not exist inside the package"):
        audit.audit_connector(absent, parents)


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_a_dynamically_constructed_tuple_cannot_run(tmp_path: Path) -> None:
    parents = _parents(tmp_path)
    dynamic = """from scion_sdk.surface_contracts import SurfaceLink


def build():
    return ()


LINKS = build()
"""
    root = _connector(tmp_path / "demo-mcp", contracts=dynamic)
    with pytest.raises(CannotRun, match=r"connector_contracts\.py:\d+: LINKS is constructed dynamically"):
        audit.audit_connector(root, parents)
    accumulating = _connector(tmp_path / "two" / "demo-mcp", contracts=CONTRACTS + "\nCONTRACTS += ()\n")
    with pytest.raises(CannotRun, match=r"connector_contracts\.py:\d+: CONTRACTS is augmented in place"):
        audit.audit_connector(accumulating, parents)
    assert cli.invoke_gate("connector-surface-audit", ["--root", str(root)]) == (2, True)


@pytest.mark.spec("PIPE-GATES-R014.17")
def test_a_module_that_does_not_parse_cannot_run(tmp_path: Path) -> None:
    root = _connector(tmp_path / "demo-mcp", contracts="CONTRACTS = (\n")
    with pytest.raises(CannotRun, match=r"connector_contracts\.py:\d+: the module does not parse"):
        audit.audit_connector(root, _parents(tmp_path))


@pytest.mark.spec("PIPE-GATES-R014.5")
def test_missing_contract_parts_are_gaps(tmp_path: Path) -> None:
    contracts = CONTRACTS.replace('result=("id", "title")', "").replace(
        'refusals=[Refusal("NOT_FOUND", "no incident has the id")]', ""
    )
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", contracts=contracts), _parents(tmp_path))
    assert _gaps(record, "contracts") == [
        "contracts: step ['demo_list_incidents'] of contract 1 declares no result fields",
        "contracts: no refusal shape declared on any step (Refusal)",
    ]


@pytest.mark.spec("PIPE-GATES-R014.5")
def test_no_declarations_lists_every_missing_part_and_tool(tmp_path: Path) -> None:
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", contracts=None), _parents(tmp_path))
    assert record["missing"] == ["prompts", "contracts", "links", "locations"]
    assert "contracts: 2 tool(s) with no tool-use contract: demo_close_incident, demo_list_incidents" in record["gaps"]
    assert "links: 2 tool(s) no skill or prompt links: demo_close_incident, demo_list_incidents" in record["gaps"]


@pytest.mark.spec("PIPE-GATES-R014.6")
def test_unlinked_prompt_skill_and_tool_are_link_gaps(tmp_path: Path) -> None:
    contracts = CONTRACTS.replace(
        'prompts=("demo-operator", "demo-dispatcher"), skills=("demo-read",)', 'prompts=("demo-operator",)'
    )
    contracts = contracts.replace(
        'tools=("demo_list_incidents", "demo_close_incident")', 'tools=("demo_list_incidents",)'
    )
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", contracts=contracts), _parents(tmp_path))
    assert _gaps(record, "links") == [
        "links: prompt demo-dispatcher is linked to no task",
        "links: skill demo-read is linked to no task",
        "links: 1 tool(s) no skill or prompt links: demo_close_incident",
    ]


@pytest.mark.spec("PIPE-GATES-R014.6")
def test_a_contributor_skill_needs_no_link(tmp_path: Path) -> None:
    root = _connector(tmp_path / "demo-mcp")
    (root / "demo_mcp" / "skills" / "demo-mcp-development").mkdir()
    (root / "demo_mcp" / "skills" / "demo-mcp-development" / "SKILL.md").write_text(
        "---\nname: demo-mcp-development\n---\n"
    )
    assert audit.audit_connector(root, _parents(tmp_path))["gaps"] == []


@pytest.mark.spec("PIPE-GATES-R014.6")
def test_contracts_declared_as_turtle_count(tmp_path: Path) -> None:
    turtle = (
        LINKED
        + """@prefix sc: <https://knuckles-team.github.io/ontology/surface-contract#> .
<urn:scion:demo-mcp:contract:close> a sc:ToolUseContract ; sc:forTask <urn:scion:demo-mcp:task:close> ;
    :hasStep <urn:scion:demo-mcp:step:1> , <urn:scion:demo-mcp:step:2> .
<urn:scion:demo-mcp:step:1> a sc:ToolStep ; sc:callsTool <urn:scion:demo-mcp:tool:demo_list_incidents> ; sc:resultField "id" .
<urn:scion:demo-mcp:step:2> a sc:ToolStep ; sc:callsTool <urn:scion:demo-mcp:tool:demo_close_incident> ; sc:resultField "id" ;
    sc:refusal <urn:scion:demo-mcp:refusal:1> .
<urn:scion:demo-mcp:prompt:demo-operator> sc:servesTask <urn:scion:demo-mcp:task:close> .
<urn:scion:demo-mcp:prompt:demo-dispatcher> sc:servesTask <urn:scion:demo-mcp:task:close> .
<urn:scion:demo-mcp:skill:demo-read> sc:servesTask <urn:scion:demo-mcp:task:close> .
<urn:scion:demo-mcp:tool:demo_list_incidents> sc:servesTask <urn:scion:demo-mcp:task:close> .
<urn:scion:demo-mcp:tool:demo_close_incident> sc:servesTask <urn:scion:demo-mcp:task:close> .
<urn:scion:demo-mcp:location:incidents> a sc:DataLocation ; sc:holdsClass d:Incident ; sc:instance "DEMO_URL" ;
    sc:readTool "demo_list_incidents" .
"""
    )
    contracts = 'from scion_sdk.surface_contracts import BusinessRole, DataLocation\nLOCATIONS = (DataLocation("incidents", ("Incident",), "DEMO_URL", "demo_list_incidents"),)\nROLES = (BusinessRole("dispatcher"),)\n'
    record = audit.audit_connector(
        _connector(tmp_path / "demo-mcp", ontology=turtle, contracts=contracts), _parents(tmp_path)
    )
    assert _gaps(record, "contracts") == [] and _gaps(record, "links") == []


@pytest.mark.spec("PIPE-GATES-R014.7")
def test_incomplete_data_location_is_a_gap(tmp_path: Path) -> None:
    contracts = CONTRACTS.replace(
        'DataLocation("incidents", ("Incident",), "DEMO_URL", "demo_list_incidents", federation_key="id")',
        'DataLocation("incidents", (), "")',
    )
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", contracts=contracts), _parents(tmp_path))
    assert _gaps(record, "locations") == [
        "locations: location incidents names no held class",
        "locations: location incidents names no instance",
        "locations: location incidents names no read tool",
    ]


def fake_python(tmp_path: Path, tools: list[dict], census: dict | None = None) -> Path:
    """An interpreter stand-in that answers the served-tools probe with ``tools`` and ``census``."""
    script = tmp_path / "fake-python"
    payload = json.dumps({"tools": tools, "census": census or {}})
    script.write_text(f"#!/bin/sh\necho '{served_tools.MARKER}{payload}'\n")
    script.chmod(0o755)
    return script


SERVED = [
    {"name": "demo_close_incident", "properties": ["incident_id"]},
    {"name": "demo_list_incidents", "properties": ["status"]},
]


@pytest.mark.spec("PIPE-GATES-R014.8")
def test_connector_standard_runs_the_surface_member(tmp_path: Path, monkeypatch, capsys) -> None:
    assert standard.MEMBERS["surface"] is surface
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(fake_python(tmp_path, SERVED)))
    monkeypatch.chdir(_connector(tmp_path / "ok" / "demo-mcp"))
    assert surface.main([]) == 0
    monkeypatch.chdir(_connector(tmp_path / "bad" / "demo-mcp", contracts=None))
    assert surface.main([]) == 1
    assert "- [ ] **contracts**: no tool-use contract" in capsys.readouterr().out


@pytest.mark.spec("PIPE-GATES-R014.11")
def test_the_surface_member_checks_the_served_tool_list(tmp_path: Path, monkeypatch) -> None:
    served = [
        *SERVED,
        {"name": "demo_export", "properties": ["format"]},
        {"name": "demo_route", "properties": ["action"]},
    ]
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(fake_python(tmp_path, served)))
    root = _connector(tmp_path / "demo-mcp")
    record = audit.audit_connector(root, served=served_tools.served_surface(root))
    assert record["tools"]["source"] == "served"
    assert record["tools"]["names"] == ["demo_close_incident", "demo_export", "demo_list_incidents", "demo_route"]
    assert _gaps(record, "tools") == []
    assert "contracts: 2 tool(s) with no tool-use contract: demo_export, demo_route" in record["gaps"]


@pytest.mark.spec("PIPE-GATES-R014.11")
def test_a_server_that_does_not_build_is_unavailable_not_empty(tmp_path: Path, monkeypatch) -> None:
    broken = tmp_path / "broken-python"
    broken.write_text("#!/bin/sh\necho 'ImportError: no scion_sdk' >&2\nexit 1\n")
    broken.chmod(0o755)
    monkeypatch.setenv("PIPELINES_CONNECTOR_PYTHON", str(broken))
    with pytest.raises(Unavailable, match="did not build: ImportError: no scion_sdk"):
        served_tools.served_surface(_connector(tmp_path / "demo-mcp"))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.chdir(tmp_path / "demo-mcp")
    assert standard._run("surface", surface, []) == 0
    monkeypatch.setenv("CI", "true")
    assert standard._run("surface", surface, []) == 2


@pytest.mark.spec("PIPE-GATES-R014.9")
def test_fleet_census_reads_refs_without_touching_worktrees(tmp_path: Path, capsys) -> None:
    fleet = tmp_path / "fleet"
    for name, contracts in (("demo-mcp", CONTRACTS), ("bare-mcp", None)):
        repo = _connector(fleet / name, contracts=contracts)
        for cmd in (
            ["init", "-q", "-b", "main"],
            ["add", "."],
            ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"],
        ):
            subprocess.run(["git", *cmd], cwd=repo, check=True, capture_output=True)
    assert audit.main(["--fleet", str(fleet), "--ref", "main", "--markdown", "--strict"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("Connectors: 2. Pass: 1. Fail: 1.")
    assert "| bare-mcp | FAIL |" in out and "| demo-mcp | PASS |" in out
    assert "### bare-mcp — FAIL" in out and "### demo-mcp" not in out
    worktrees = subprocess.run(
        ["git", "worktree", "list"], cwd=fleet / "demo-mcp", capture_output=True, text=True
    ).stdout
    assert len(worktrees.strip().splitlines()) == 1


def test_output_is_deterministic(tmp_path: Path, capsys) -> None:
    root = _connector(tmp_path / "demo-mcp")
    assert audit.main(["--root", str(root), "--strict"]) == 0
    first = capsys.readouterr().out
    assert audit.main(["--root", str(root)]) == 0
    assert capsys.readouterr().out == first


@pytest.mark.spec("PIPE-GATES-R014.10")
def test_the_published_standard_names_every_checked_part() -> None:
    text = (Path(__file__).resolve().parents[2] / "reference" / "connector-surface.md").read_text(encoding="utf-8")
    for part in (
        "Entry point",
        "Tools",
        "Resources",
        "Skills",
        "Prompts",
        "Served",
        "Ontology",
        "Tool-use contracts",
        "Links",
        "Data locations",
        "Business roles",
    ):
        assert f"| {part} |" in text
    for field in ("kind", "business_role", "tools", "skills", "data.reads", "guardrails.never", "outputs"):
        assert f"`{field}`" in text


PROXY_INIT = "from scion_sdk.connector import Connector\nconnector = Connector(upstreams=())\n"
UPSTREAM_TOOLS = """
from scion_sdk.surface_contracts import UpstreamTool

UPSTREAM_TOOLS = (
    UpstreamTool("demo", "list_incidents", "List incidents.", {"type": "object", "properties": {"status": {}}}),
    UpstreamTool("demo", "close_incident", "Close one incident.", {"type": "object", "properties": {}}, True),
)
"""


def _proxy(root: Path, declarations: str = UPSTREAM_TOOLS) -> Path:
    _connector(root, contracts=CONTRACTS + declarations)
    (root / "demo_mcp" / "__init__.py").write_text(PROXY_INIT)
    return root


@pytest.mark.spec("PIPE-GATES-R014.12")
def test_declared_upstream_tools_count_as_registered_tools(tmp_path: Path) -> None:
    root = _proxy(tmp_path / "demo-mcp")
    (root / "demo_mcp" / "api_client.py").unlink()
    record = audit.audit_connector(root, _parents(tmp_path))
    assert record["tools"]["names"] == ["demo_close_incident", "demo_list_incidents"]
    assert record["tools"]["upstream"] == ["demo_close_incident", "demo_list_incidents"]
    assert _gaps(record, "tools") == []
    assert record["gaps"] == []


@pytest.mark.spec("PIPE-GATES-R014.12")
def test_declared_upstream_tools_are_validated_like_registered_ones(tmp_path: Path) -> None:
    bad = """
from scion_sdk.surface_contracts import UpstreamTool

UPSTREAM_TOOLS = (
    UpstreamTool("demo", "list_incidents", "", {"type": "array"}, True),
    UpstreamTool("demo", "list_incidents", "Twice.", {"type": "object"}, False),
    UpstreamTool("demo", "close_incident", "Routes.", {"type": "object", "properties": {"action": {}}}, "yes"),
)
"""
    root = _proxy(tmp_path / "demo-mcp", bad)
    (root / "demo_mcp" / "api_client.py").unlink()
    gaps = _gaps(audit.audit_connector(root, _parents(tmp_path)), "tools")
    for expected in (
        "tools: upstream tool demo_list_incidents has no description",
        "tools: upstream tool demo_list_incidents has no object input schema",
        "tools: upstream tool demo_list_incidents is declared twice",
        "tools: upstream tool demo_close_incident has no boolean destructive annotation",
    ):
        assert expected in gaps
    assert not any("action-routed" in g for g in gaps)


@pytest.mark.spec("PIPE-GATES-R014.12")
def test_an_undeclared_proxy_connector_still_has_no_tool(tmp_path: Path) -> None:
    root = _proxy(tmp_path / "demo-mcp", "")
    (root / "demo_mcp" / "api_client.py").unlink()
    record = audit.audit_connector(root, _parents(tmp_path))
    assert _gaps(record, "tools")[0].startswith("tools: no tool registered")


@pytest.mark.spec("PIPE-GATES-R014.13")
def test_undeclared_destructive_tool_and_own_guard_knob_are_gaps(tmp_path: Path) -> None:
    server = (
        "@mcp.tool(tags={'x'})\nasync def demo_revoke_token(token_id: str, allow_destructive: bool = False): ...\n"
        "@mcp.tool(annotations=ToolAnnotations(destructive_hint=True))\nasync def demo_purge_cache(): ...\n"
        "@destructive_operation\n@mcp.tool()\nasync def demo_wipe_disk(): ...\n"
        "LIMIT = 'DEMO_ALLOW_DESTRUCTIVE'\nOK = 'SCION_ALLOW_DESTRUCTIVE'\n"
    )
    record = audit.audit_connector(_connector(tmp_path / "demo-mcp", mcp_server__py=server), _parents(tmp_path))
    tools = _gaps(record, "tools")
    assert "tools: destructive tool not declared destructive: demo_revoke_token (demo_mcp/mcp_server.py)" in tools
    assert not any("demo_purge_cache" in g or "demo_wipe_disk" in g for g in tools)
    assert (
        "tools: own destructive guard knob: parameter allow_destructive of demo_revoke_token (demo_mcp/mcp_server.py)"
        in tools
    )
    assert "tools: own destructive guard knob: setting DEMO_ALLOW_DESTRUCTIVE (demo_mcp/mcp_server.py)" in tools
    assert not any("SCION_ALLOW_DESTRUCTIVE" in g for g in tools)


CONTENT_ONLY_PYPROJECT = """[project]
name = "demo-skills"
[project.entry-points."scion_sdk.connector"]
demo-skills = "demo_skills"
[tool.pipelines.connector]
profile = "content-only"
"""

SHAPES = """@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix d: <http://example.org/demo#> .
d:IncidentShape a sh:NodeShape ; sh:targetClass d:Incident .
"""


def _content_only(root: Path, *, pyproject: str = CONTENT_ONLY_PYPROJECT, shapes: bool = True) -> Path:
    pkg = root / "demo_skills"
    (pkg / "skills" / "demo-read").mkdir(parents=True)
    (pkg / "skills" / "demo-read" / "SKILL.md").write_text(SKILL)
    (pkg / "ontology" / "shapes").mkdir(parents=True)
    (pkg / "ontology" / "demo.ttl").write_text(LINKED)
    if shapes:
        (pkg / "ontology" / "shapes" / "demo.ttl").write_text(SHAPES)
    (pkg / "__init__.py").write_text("")
    (root / "pyproject.toml").write_text(pyproject)
    return root


@pytest.mark.spec("PIPE-GATES-R014.14")
def test_a_content_only_connector_needs_skills_ontology_and_shapes_but_no_tool_surface(tmp_path: Path) -> None:
    root, parents = _content_only(tmp_path / "demo-skills"), _parents(tmp_path)
    record = audit.audit_connector(root, parents, served=served_tools.ServedSurface(tools=(), census={}))
    assert record["gaps"] == [] and record["complete"]
    assert record["profile"] == "content-only" and record["skills"] == ["demo-read"]
    (root / "demo_skills" / "ontology" / "shapes" / "demo.ttl").unlink()
    (root / "demo_skills" / "skills" / "demo-read" / "SKILL.md").unlink()
    (root / "demo_skills" / "ontology" / "demo.ttl").write_text(ORPHAN)
    record = audit.audit_connector(root, parents, served=served_tools.ServedSurface(tools=(), census={}))
    assert _gaps(record, "skills") == ["skills: no packaged skill (<package>/skills/<name>/SKILL.md)"]
    ontology = _gaps(record, "ontology")
    assert any("do not roll up to a core class: Widget" in g for g in ontology)
    assert any(g.startswith("ontology: no SHACL shapes") for g in ontology)
    assert not {"tools", "resources", "prompts", "contracts", "links", "locations"} & set(record["missing"])


@pytest.mark.spec("PIPE-GATES-R014.14")
def test_a_content_only_connector_that_serves_a_tool_is_a_gap(tmp_path: Path) -> None:
    root = _content_only(tmp_path / "demo-skills")
    served = served_tools.ServedSurface(tools=(served_tools.ServedTool("demo_list_incidents", ()),), census={})
    record = audit.audit_connector(root, _parents(tmp_path), served=served)
    assert _gaps(record, "tools") == [
        "tools: the content-only profile serves no tool, but 1 are registered: demo_list_incidents"
    ]


@pytest.mark.spec("PIPE-GATES-R014.14")
def test_a_refused_connector_declaration_is_a_gap_and_the_full_profile_applies(tmp_path: Path) -> None:
    bad = CONTENT_ONLY_PYPROJECT.replace('"content-only"', '"skills"') + 'colour = "red"\n'
    record = audit.audit_connector(_content_only(tmp_path / "demo-skills", pyproject=bad), _parents(tmp_path))
    assert record["profile"] == "full"
    assert _gaps(record, "declaration") == [
        "declaration: [tool.pipelines.connector] has unknown keys: colour",
        "declaration: [tool.pipelines.connector] profile 'skills' is not one of: full, content-only",
    ]
    assert _gaps(record, "tools") and _gaps(record, "contracts")


@pytest.mark.spec("PIPE-GATES-R014.15")
def test_vendored_paths_and_skill_folder_files_are_not_stray_skills(tmp_path: Path) -> None:
    root = _content_only(tmp_path / "demo-skills")
    upstream = root / "demo_skills" / "upstream" / "kit" / "skills" / "kit-read"
    upstream.mkdir(parents=True)
    (upstream / "SKILL.md").write_text(SKILL)
    template = root / "demo_skills" / "skills" / "demo-read" / "assets" / "scaffold" / "skills" / "x"
    template.mkdir(parents=True)
    (template / "SKILL.md").write_text(SKILL)
    parents = _parents(tmp_path)
    record = audit.audit_connector(root, parents, served=served_tools.ServedSurface(tools=(), census={}))
    assert record["stray_skills"] == ["demo_skills/upstream/kit/skills/kit-read/SKILL.md"]
    vendored = CONTENT_ONLY_PYPROJECT + 'vendored = ["demo_skills/upstream/"]\n'
    (root / "pyproject.toml").write_text(vendored)
    record = audit.audit_connector(root, parents, served=served_tools.ServedSurface(tools=(), census={}))
    assert record["stray_skills"] == [] and record["vendored"] == ["demo_skills/upstream"] and record["complete"]


@pytest.mark.spec("PIPE-GATES-R014.15")
def test_a_vendored_path_must_exist_stay_inside_and_leave_the_package_checked(tmp_path: Path) -> None:
    from pipelines_hooks.connector import declaration

    root = _content_only(tmp_path / "demo-skills")
    table = {"tool": {"pipelines": {"connector": {"vendored": ["demo_skills", "../x", "/abs", "missing", "."]}}}}
    found = declaration.read(table, root, "demo_skills")
    assert found.vendored == ()
    assert [e.split(" vendored path ", 1)[1] for e in found.errors] == [
        "'demo_skills' covers the package 'demo_skills'; name the vendored folder",
        "'../x' must be a relative path inside the repository",
        "'/abs' must be a relative path inside the repository",
        "'missing' does not exist",
        "'.' must be a relative path inside the repository",
    ]
    assert declaration.read({"tool": {"pipelines": {"connector": {"vendored": "x"}}}}, root).errors == (
        "[tool.pipelines.connector] vendored must be a list of repository paths",
    )
