"""A row counts as delivered only when its caller chain exists, on real Git trees."""

import json

import pytest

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
    return json.loads((repo.root / "specs/demo/status.json").read_text())["requirements"][0]


# spec: PIPE-CONNSPEC-R001.7
def test_a_wired_chain_stays_delivered(repo: Repo) -> None:
    chain = "Caller chain: `serve_request` (`src/server.py`) -> `export_report` (`src/report.py`)."
    record = _record(repo, chain, {"src/server.py": SERVER, "src/report.py": REPORT})
    assert (record["delivery_state"], record["caller_chain"]) == ("VERIFIED", "wired")


# spec: PIPE-CONNSPEC-R001.7
def test_a_chain_that_breaks_keeps_the_row_specified(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    chain = "Caller chain: `serve_request` -> `export_report`."
    idle = "def serve_request():\n    return 0\n\n\nserve_request()\n"
    record = _record(repo, chain, {"src/server.py": idle, "src/report.py": REPORT})
    assert record["delivery_state"] == "SPECIFIED"
    assert record["caller_chain_finding"] == "nothing calls `export_report`"
    assert f"{RID}: SPECIFIED, nothing calls `export_report`" in capsys.readouterr().out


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
        ("Caller chain: no production caller yet.", "the chain says that no production caller exists"),
    ],
)
def test_a_missing_name_is_reported(repo: Repo, chain: str, finding: str) -> None:
    record = _record(repo, chain, {"src/server.py": SERVER, "src/report.py": REPORT})
    assert (record["delivery_state"], record["caller_chain_finding"]) == ("SPECIFIED", finding)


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
    row = f"| `{RID}` | **Export.** Caller chain: `render_report`. | `tests/test_report.py::test_export` |\n"
    table = "# Demo\n\n| ID | Requirement | Acceptance |\n|---|---|---|\n" + row + child
    repo.commit({"specs/demo/requirements.md": table, "tests/test_report.py": TEST}, f"deliver\n\nSpec: {RID}")
    assert repo.run("spec-status", "--write") == 0
    record = json.loads((repo.root / "specs/demo/status.json").read_text())["requirements"][0]
    assert record["delivery_state"] == "SPECIFIED"
