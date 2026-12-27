"""A row counts as delivered only when its caller chain exists, on real Git trees."""

import json
import subprocess
from pathlib import Path

import pytest

from pipelines_hooks.specs import consumers
from pipelines_hooks.specs.consumers import checkouts as consumers_of
from pipelines_hooks.specs.generator import generate
from tests.hooks.conftest import Repo

RID = "DEMO-R001"
TEST = "# spec: DEMO-R001\ndef test_export():\n    assert True\n"
SERVER = (
    "from src.report import export_report\n\n\ndef serve_request():\n    return export_report()\n\n\nserve_request()\n"
)
REPORT = "def export_report():\n    return 1\n"


def _record(repo: Repo, chain: str, files: dict[str, str]) -> dict:
    row = f"| `{RID}` | **Export.** An operator exports a report. {chain} | `tests/test_report.py::test_export` |\n"
    table = "# Demo\n\n| ID | Requirement | Acceptance |\n|---|---|---|\n" + row
    repo.commit({"specs/demo/requirements.md": table, "tests/test_report.py": TEST, **files}, f"deliver\n\nSpec: {RID}")
    assert repo.run("spec-status", "--write") == 0
    record = json.loads((repo.root / "specs/demo/status.json").read_text())["requirements"][0]
    assert not {"caller_chain", "caller_chain_finding"} & set(record), "a finding reached a published document"
    findings: dict = {}
    generate(repo.root, "HEAD", consumers_of("lib", fetch=False), findings)
    found = {"caller_chain": findings[RID].state, "caller_chain_finding": findings[RID].reason} if findings else {}
    return {**record, **found}


# spec: PIPE-CONNSPEC-R001.7
def test_a_wired_chain_stays_delivered(repo: Repo) -> None:
    chain = "Caller chain: `serve_request` (`src/server.py`) -> `export_report` (`src/report.py`)."
    record = _record(repo, chain, {"src/server.py": SERVER, "src/report.py": REPORT})
    assert (record["delivery_state"], record["caller_chain"]) == ("VERIFIED", "wired")


# spec: PIPE-CONNSPEC-R001.7
def test_a_chain_that_breaks_keeps_the_row_specified(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    chain = "Caller chain: `serve_request` -> `export_report`."
    idle = "def serve_request():\n    return 0\n\n\nserve_request()\n"
    record = _record(repo, chain, {"src/server.py": idle, "src/report.py": REPORT})
    assert record["delivery_state"] == "SPECIFIED"
    assert record["caller_chain_finding"] == "nothing calls `export_report`"
    assert f"{RID}: SPECIFIED, nothing calls `export_report`" in capsys.readouterr().out
    monkeypatch.setenv("CI", "true")
    assert repo.run("spec-status") == 0
    public = capsys.readouterr().out
    assert f"{RID}: SPECIFIED" in public and "export_report" not in public


# spec: PIPE-CONNSPEC-R001.7
def test_a_chain_through_a_registry_passes(repo: Repo) -> None:
    chain = "Caller chain: `serve_request` -> the registry `HANDLERS` (`src/registry.py`) -> `export_report`."
    files = {
        "src/server.py": "from src.registry import HANDLERS\n\n\ndef serve_request(name):\n    return HANDLERS[name]()\n\n\nserve_request('x')\n",
        "src/registry.py": "from src.report import export_report\n\nHANDLERS = {'x': export_report}\n",
        "src/report.py": REPORT,
    }
    assert _record(repo, chain, files)["delivery_state"] == "VERIFIED"


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(
    ("chain", "finding"),
    [
        ("Caller chain: `serve_request` -> `render_report`.", "`render_report` is not in the tree"),
        ("Caller chain: `serve_request` -> `src/gone.py`.", "`src/gone.py` is not in the tree"),
    ],
)
def test_a_missing_name_is_text_out_of_date(
    repo: Repo, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, chain: str, finding: str
) -> None:
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    record = _record(repo, chain, {"src/server.py": SERVER, "src/report.py": REPORT})
    assert (record["delivery_state"], record["caller_chain"]) == ("VERIFIED", "chain text out of date")
    assert f"{RID}: chain text out of date, {finding}" in capsys.readouterr().out


# spec: PIPE-CONNSPEC-R001.7
def test_a_chain_that_says_no_caller_exists_is_refused(repo: Repo) -> None:
    record = _record(repo, "Caller chain: no production caller yet.", {"src/report.py": REPORT})
    assert record["delivery_state"] == "SPECIFIED"


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(
    "chain",
    [
        "Caller chain: a connector calls `export_report`.",
        "Caller chain: `serve_request` -> arbora `fleet_call` -> the connector.",
        "Caller chain: the operator runs the export.",
    ],
)
def test_what_the_tree_can_not_decide_is_not_refused(repo: Repo, chain: str) -> None:
    idle = "def serve_request():\n    return 0\n\n\nserve_request()\n"
    record = _record(repo, chain, {"src/server.py": idle, "src/report.py": REPORT})
    assert (record["delivery_state"], record["caller_chain"]) == ("VERIFIED", "not provable")


# spec: PIPE-CONNSPEC-R001.7
def test_a_row_without_a_chain_keeps_the_rule_and_is_counted(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    record = _record(repo, "", {"src/report.py": REPORT})
    assert record["delivery_state"] == "VERIFIED" and "caller_chain" not in record
    assert "1 without a chain keep today's rule" in capsys.readouterr().out


# spec: PIPE-CONNSPEC-R001.7
def test_a_script_module_that_no_entry_loads_is_refused(repo: Repo) -> None:
    files = {
        "package.json": '{"exports": "./dist/index.js"}\n',
        "src/index.ts": "export const start = 1\n",
        "src/panel.ts": "export function renderPanel() {}\nrenderPanel()\n",
    }
    record = _record(repo, "Caller chain: `renderPanel` (`src/panel.ts`).", files)
    assert record["caller_chain_finding"] == "no entry point loads `src/panel.ts`"


# spec: PIPE-CONNSPEC-R001.7
def test_a_row_whose_children_are_all_retired_is_judged(repo: Repo) -> None:
    child = "| `DEMO-R001.1` | **RETIRED: folded into its parent.** | |\n"
    row = f"| `{RID}` | **Export.** Caller chain: `export_report`. | `tests/test_report.py::test_export` |\n"
    table = "# Demo\n\n| ID | Requirement | Acceptance |\n|---|---|---|\n" + row + child
    repo.commit(
        {"specs/demo/requirements.md": table, "tests/test_report.py": TEST, "src/report.py": REPORT},
        f"deliver\n\nSpec: {RID}",
    )
    assert repo.run("spec-status", "--write") == 0
    record = json.loads((repo.root / "specs/demo/status.json").read_text())["requirements"][0]
    assert record["delivery_state"] == "SPECIFIED"


TABLE = """def handle_city_chunk():
    return 1


def operations(build):
    h = f"{__name__}.handle_"
    return (
        build(op_id="fleet.city.chunk", handler=h + "city_chunk"),
        build(op_id="fleet.city.layer", handler=h + "city_layer"),
    )


operations(print)
"""


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(
    ("chain", "table", "verdict"),
    [
        ("Caller chain: `handle_city_chunk`.", TABLE, "wired"),
        ("Caller chain: `fleet.city.chunk` -> `handle_city_chunk`.", TABLE, "wired"),
        ("Caller chain: `handle_city_chunk`.", TABLE.replace('"fleet.city.chunk"', "PATH"), "not provable"),
        ("Caller chain: `fleet.city.layer`.", TABLE, "broken"),
    ],
)
def test_a_composed_handler_name_is_a_call(repo: Repo, chain: str, table: str, verdict: str) -> None:
    assert _record(repo, chain, {"src/city.py": table})["caller_chain"] == verdict


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(
    ("consumer", "verdict"),
    [(None, "not provable"), ("from lib import run_model\n\nrun_model()\n", "wired"), ("VALUE = 1\n", "broken")],
)
def test_an_export_of_a_library_is_decided_by_its_consumers(
    repo: Repo, tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch, consumer, verdict: str
) -> None:
    if consumer is not None:
        other = tmp_path_factory.mktemp("consumer")
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        (other / "app.py").write_text(consumer)
        subprocess.run(["git", "-C", str(other), "add", "app.py"], check=True)
        monkeypatch.setenv("PIPELINES_SPEC_CONSUMERS", str(other))
    files = {
        "pyproject.toml": "[project]\nname = 'lib'\n",
        "lib/__init__.py": "from lib.model import run_model\n\n__all__ = ['run_model']\n",
        "lib/model.py": "def run_model():\n    return 1\n",
    }
    assert _record(repo, "Caller chain: `run_model`.", files)["caller_chain"] == verdict


AGENT = "class HostedAgent:\n    async def new_session(self):\n        return 1\n"
SERVES = "import acp\n\nfrom src.agent import HostedAgent\n\nacp.run_agent(HostedAgent())\n"


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(
    ("chain", "files", "verdict"),
    [
        ("Caller chain: `HostedAgent.new_session`.", {"src/agent.py": AGENT, "src/serve.py": SERVES}, "not provable"),
        (
            "Caller chain: `export_report`; no production caller yet.",
            {"src/server.py": SERVER, "src/report.py": REPORT},
            "chain text out of date",
        ),
        (
            "Caller chain: `fleet.data.read` -> the reader.",
            {
                "src/finance.py": 'HANDLERS = ("fleet.data.read",)\n\n\ndef table(op_id):\n'
                '    return f"{__name__}.handle_{op_id}"\n\n\ntable("finance.x")\n'
            },
            "not provable",
        ),
        ("Caller chain: `ReportPort`.", {"src/port.py": "class ReportPort(Protocol):\n    pass\n"}, "wired"),
    ],
)
def test_a_refusal_needs_more_than_an_unwritten_name(
    repo: Repo, chain: str, files: dict[str, str], verdict: str
) -> None:
    assert _record(repo, chain, files)["caller_chain"] == verdict


# spec: PIPE-CONNSPEC-R001.7
def test_a_call_after_a_test_module_counts(repo: Repo) -> None:
    library = "pub fn check_start() {}\n\n#[cfg(test)]\nmod tests {\n    fn a() {}\n}\n\npub fn main() {\n    check_start();\n}\n"
    assert _record(repo, "Caller chain: `check_start`.", {"src/lib.rs": library})["caller_chain"] == "wired"


# spec: PIPE-CONNSPEC-R001.7
def test_a_method_of_an_exported_class_may_have_a_caller_elsewhere(repo: Repo) -> None:
    files = {
        "pyproject.toml": "[project]\nname = 'lib'\n",
        "lib/__init__.py": "from lib.client import PackClient\n\n__all__ = ['PackClient']\n",
        "lib/client.py": "class PackClient:\n    async def import_pack(self):\n        return 1\n",
    }
    assert _record(repo, "Caller chain: `PackClient.import_pack`.", files)["caller_chain"] == "not provable"


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(
    ("chain", "verdict"),
    [
        ("Caller chain: planned, not yet wired. CI -> `tests/test_report.py` (new).", "chain text out of date"),
        ("Caller chain: planned, not yet wired. CI -> `tests/test_other.py` (new).", "broken"),
    ],
)
def test_a_planned_file_that_exists_makes_the_statement_out_of_date(repo: Repo, chain: str, verdict: str) -> None:
    assert _record(repo, chain, {"src/report.py": REPORT})["caller_chain"] == verdict


# spec: PIPE-CONNSPEC-R001.7
@pytest.mark.parametrize(("sender", "verdict"), [("send_list_servers", "wired"), ("send_gone", "broken")])
def test_a_published_client_method_is_the_entry_point(repo: Repo, sender: str, verdict: str) -> None:
    client = f"class Servers:\n    async def page(self):\n        return await gen.{sender}(self)\n\n"
    files = {
        "pyproject.toml": "[project]\nname = 'lib'\n",
        "lib/__init__.py": "from lib.client import Client\n\n__all__ = ['Client']\n",
        "lib/client.py": client + "    async def list_all(self):\n        return await self.page()\n\n\n"
        "class Client:\n    def __init__(self):\n        self.servers = Servers()\n",
        "lib/generated.py": "async def send_list_servers(client):\n    return client\n",
    }
    assert _record(repo, "Caller chain: `Servers.list_all`.", files)["caller_chain"] == verdict


# spec: PIPE-CONNSPEC-R001.7
def test_importers_are_fetched_only_on_request_and_all_or_none(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("PIPELINES_SPEC_CONSUMERS", raising=False)
    monkeypatch.setattr(consumers, "_clone", {"arbora": tmp_path, "overstory": tmp_path, "scion-sdk": None}.get)
    assert consumers.checkouts("meristem", fetch=True) == (tmp_path, tmp_path)
    assert consumers.checkouts("medulla", fetch=False) == ()
    assert consumers.checkouts("tuig", fetch=True) == ()
    with pytest.raises(consumers.ImporterUnavailable, match="scion-sdk"):
        consumers.checkouts("medulla", fetch=True)


# spec: PIPE-CONNSPEC-R001.7
def test_a_method_inherited_by_a_served_object_is_not_refused(repo: Repo) -> None:
    files = {
        "src/sessions.py": "class Sessions:\n    async def list_sessions(self):\n        return []\n",
        "src/agent.py": "from src.sessions import Sessions\n\n\nclass HostedAgent(Sessions):\n    pass\n",
        "src/serve.py": SERVES,
    }
    assert _record(repo, "Caller chain: `Sessions.list_sessions`.", files)["caller_chain"] == "not provable"
