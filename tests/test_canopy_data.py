"""Canopy data documents: numbers, program, constitution, metrics, next step and flows (PIPE-PAGES-R115 to R111)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from scripts.architecture_explorer import build, canopy_data, export  # noqa: E402
from scripts.architecture_explorer.sdd import SddPhase, next_step  # noqa: E402

BUILT = "2026-12-18T12:00:00Z"


def row(rid: str, status: str, repo: str = "alpha", family: str = "fam", tests: bool = False) -> dict:
    return {"id": rid, "status": status, "repo": repo, "family": family, "verified_by": ["t.py::a"] if tests else []}


def snap(repo: str, files=(), constitution: str = "") -> SimpleNamespace:
    return SimpleNamespace(repo=repo, slug=repo, head="h", files=set(files), constitution=constitution, rows=[])


def scanned(*entries) -> list[dict]:
    return [{"name": n, "kind": k, **({"discovered": True} if d else {})} for n, k, d in entries]


@pytest.mark.spec("PIPE-PAGES-R111")
def test_the_numbers_document_defines_connectors_once_and_the_fleet_label_agrees() -> None:
    entries = scanned(
        ("alpha", "core", False), ("c1", "connector", False), ("c2", "connector", False), ("new", "connector", True)
    )
    snaps = [snap(e["name"]) for e in entries]
    rows = [row("A-R001", "VERIFIED", "c1"), row("A-R002", "SPECIFIED", "c2"), row("A-R003", "RETIRED", "new")]
    doc = canopy_data.numbers(snaps, rows, entries, {"alpha"}, BUILT, {"releases": []})
    assert doc["repositories"] == {"scanned": 4, "with_rows": 3, "core": 1, "connectors": 2, "discovered": 1}
    assert doc["rows"] == {"total": 3, "active": 2, "VERIFIED": 1, "LANDED": 0, "SPECIFIED": 1, "RETIRED": 1}
    assert doc["verified_share"] == 50.0
    assert doc["delivered"]["status"] == "not measured" and doc["delivered"]["value"] is None
    assert set(canopy_data.DEFINITIONS) <= set(doc["definitions"])
    model = {
        "children": [
            {
                "id": build.FLEET,
                "label": "Fleet",
                "children": [
                    {
                        "id": "conn.x",
                        "label": "X",
                        "children": [
                            {"id": "c1n", "repo": "c1", "label": "c1", "children": []},
                            {"id": "c2n", "repo": "c2", "label": "c2", "children": []},
                        ],
                    }
                ],
            }
        ]
    }
    build.fit_fleet(model, entries, frozenset({"alpha"}))
    fleet = model["children"][0]
    assert fleet["role"].startswith(f"{doc['repositories']['connectors']} connectors in 1 domains")
    assert "1 repository not yet in the directory" in fleet["role"]


@pytest.mark.spec("PIPE-PAGES-R115")
def test_the_program_document_counts_rows_tests_and_tasks_and_flags_drift() -> None:
    s = snap("alpha", {"specs/fam/plan.md", "specs/fam/tasks.md", "specs/fam/test-spec.md", "specs/fam/spec.md"})
    rows = [
        row("A-R001", "VERIFIED", tests=True),
        row("A-R002", "VERIFIED"),
        row("A-R003", "SPECIFIED"),
        row("A-R004", "RETIRED"),
    ]
    cards = {"alpha": {"fam": {"t": "Alpha family", "p": "P2", "k": [1, 9]}}}
    doc = canopy_data.program([s], rows, cards)
    fam = doc["families"]["alpha"]["fam"]
    assert (fam["rows"], fam["verified"], fam["specified"], fam["retired"], fam["tests_bound"]) == (4, 2, 1, 1, 1)
    assert (fam["tasks_done"], fam["tasks_open"], fam["phase"], fam["title"]) == (1, 9, "P2", "Alpha family")
    assert fam["documents"] == ["plan", "spec", "tasks", "test-spec"]
    assert fam["task_drift"] is True  # two of three active rows proven against one of ten tasks checked
    agree = canopy_data.program([s], rows, {"alpha": {"fam": {"t": "A", "p": "", "k": [6, 4]}}})
    assert agree["families"]["alpha"]["fam"]["task_drift"] is False


@pytest.mark.spec("PIPE-PAGES-R116")
def test_a_verified_or_retired_row_has_no_next_step() -> None:
    for phase in SddPhase:
        assert next_step({"status": "VERIFIED"}, int(phase), True) == ""
        assert next_step({"status": "RETIRED"}, int(phase), False) == ""
    assert next_step({"status": "LANDED"}, int(SddPhase.SPECIFIED), False) == "verify"
    assert next_step({"status": "SPECIFIED"}, int(SddPhase.SPECIFIED), False) == "research"


ORG = """# Org constitution

**Version**: 1.15.0 | **Ratified**: 2026-10-31

### I. One owner per concept

One concept has one owning repository. The rest follows.

**Enforced by:**

<!-- generated:begin constitution hooks: spec, sprawl -->
- `spec`: Spec standard
- `sprawl`: Anti-sprawl
<!-- generated:end -->

### II. Extend before you create

Search the owner first.
"""


@pytest.mark.spec("PIPE-PAGES-R117")
def test_the_constitution_document_lists_articles_gates_and_marks_a_repository_behind() -> None:
    snaps = [
        snap("pipelines", constitution=ORG),
        snap(
            "old",
            constitution="# Old\n\nThis repository inherits the [organization constitution](x) version 1.8.1.\n\n**Version**: 1.1.1\n",
        ),
        snap("new", constitution="# New\n\nInherits: organization constitution v1.15.0 | Version : 1.0.0\n"),
        snap("odd", constitution="# Odd\n\nNo inheritance is named.\n"),
        snap("none"),
    ]
    doc = canopy_data.constitution_doc(snaps)
    assert doc["version"] == "1.15.0"
    assert [(a["number"], a["title"], a["gates"]) for a in doc["articles"]] == [
        ("I", "One owner per concept", ["spec", "sprawl"]),
        ("II", "Extend before you create", []),
    ]
    assert doc["articles"][0]["rule"] == "One concept has one owning repository."
    status = {r["repo"]: (r["status"], r["inherits"]) for r in doc["repositories"]}
    assert status == {"old": ("behind", "1.8.1"), "new": ("current", "1.15.0"), "odd": ("unreadable", "")}
    assert doc["counts"] == {"behind": 1, "current": 1, "unreadable": 1}
    assert doc["repositories"][0]["repo"] == "old"  # behind first


@pytest.mark.spec("PIPE-PAGES-R118")
def test_a_metric_with_no_record_is_not_measured_and_a_record_makes_it_measured(tmp_path: Path) -> None:
    entries = scanned(("alpha", "core", False))
    nums = canopy_data.numbers(
        [snap("alpha")], [row("A-R001", "VERIFIED")], entries, {"alpha"}, BUILT, {"releases": []}
    )
    prog = canopy_data.program([snap("alpha")], [row("A-R001", "VERIFIED")], {})
    cons = canopy_data.constitution_doc([])
    doc = canopy_data.metrics(nums, prog, cons, {"releases": []}, BUILT, None)
    tiles = {t["id"]: t for t in doc["metrics"]}
    for mid in (
        "release_cadence",
        "gate_pass_rate",
        "flake_events",
        "connector_surface",
        "cq_pass_rate",
        "lead_time",
        "delivered",
        "provenance_coverage",
    ):
        assert tiles[mid]["value"] is None and tiles[mid]["status"] == "not measured" and tiles[mid]["source"], mid
        assert tiles[mid]["as_of"] == ""
    assert tiles["verified_share"]["status"] == "measured" and tiles["verified_share"]["value"] == 100.0
    (tmp_path / "gate-results.json").write_text(
        json.dumps({"runs": [{"outcome": "pass"}, {"outcome": "pass"}, {"outcome": "fail"}, {"outcome": "pass"}]})
    )
    (tmp_path / "flake-events.json").write_text(json.dumps({"events": []}))
    (tmp_path / "competency-runs.json").write_text(
        json.dumps(
            {
                "runs": [
                    {"question": "q1", "outcome": "failed"},
                    {"question": "q1", "outcome": "passed"},
                    {"question": "q2", "outcome": "failed"},
                ]
            }
        )
    )
    (tmp_path / "connector-surface.json").write_text(
        json.dumps({"connectors": [{"name": "a", "missing": []}, {"name": "b", "missing": ["prompts"]}]})
    )
    (tmp_path / "release-ledger.json").write_text(
        json.dumps({"releases": [{"date": "2026-12-01T00:00:00Z"}, {"date": "2026-01-01T00:00:00Z"}]})
    )
    got = {t["id"]: t for t in canopy_data.metrics(nums, prog, cons, {"releases": []}, BUILT, tmp_path)["metrics"]}
    assert (got["gate_pass_rate"]["value"], got["flake_events"]["value"], got["cq_pass_rate"]["value"]) == (
        75.0,
        0,
        50.0,
    )
    assert (got["connector_surface"]["value"], got["release_cadence"]["value"]) == (50.0, 1)
    assert got["gate_pass_rate"]["status"] == "measured" and got["gate_pass_rate"]["as_of"] == BUILT


@pytest.mark.spec("PIPE-PAGES-R118")
def test_the_documents_are_written_beside_the_rows_export(tmp_path: Path) -> None:
    paths = export.write_documents(tmp_path, {"numbers": {"a": 1}, "metrics": {"b": 2}})
    assert [p.name for p in paths] == ["metrics.json", "numbers.json"]
    assert json.loads((tmp_path / "export/numbers.json").read_text()) == {"a": 1}


@pytest.mark.spec("PIPE-PAGES-R108")
def test_a_flow_naming_an_unknown_node_refuses_the_build_and_every_authored_flow_resolves() -> None:
    model = json.loads((ROOT / "scripts/architecture_explorer/model.json").read_text())
    known = set()

    def walk(n: dict) -> None:
        known.add(n["id"])
        for c in n.get("children", []):
            walk(c)

    walk(model)
    assert model["flows"] and build.validate_flows(model["flows"], known) == model["flows"]
    assert len(model["flows"]) >= 4
    for flow in model["flows"]:
        for step in flow["steps"]:
            assert len(step["text"].split(". ")[0].split()) <= 30
    with pytest.raises(SystemExit, match="FLOW_NODE_UNKNOWN"):
        build.validate_flows([{"id": "f", "title": "F", "steps": [{"node": "nowhere", "text": "x"}]}], known)


@pytest.mark.spec("PIPE-PAGES-R112")
def test_a_failed_clone_is_retried_once_and_then_named(monkeypatch) -> None:
    import subprocess

    from scripts.architecture_explorer import sources

    calls = []

    def flaky(url, sha, reference=None):
        calls.append(sha)
        if len(calls) == 1:
            raise subprocess.CalledProcessError(128, "git")
        return {"specs/x/status.json": {}}

    monkeypatch.setattr(sources, "generate_at", flaky)
    reader = sources.GitHubReader("demo", None, "abc")
    assert reader.statuses() == {"specs/x/status.json": {}} and len(calls) == 2

    def broken(url, sha, reference=None):
        raise subprocess.CalledProcessError(128, "git")

    calls.clear()

    def stalled(url, sha, reference=None):
        calls.append(sha)
        if len(calls) == 1:
            from pipelines_hooks.core.errors import CannotRun

            raise CannotRun("git show timed out")
        return {"specs/x/status.json": {}}

    monkeypatch.setattr(sources, "generate_at", stalled)
    assert reader.statuses() == {"specs/x/status.json": {}} and len(calls) == 2
    monkeypatch.setattr(sources, "generate_at", broken)
    monkeypatch.setattr(sources.GitHubReader, "head", lambda self: "abc")
    monkeypatch.setattr(sources.GitHubReader, "files", lambda self: {"specs/x/requirements.md"})
    monkeypatch.setattr(sources.GitHubReader, "read", lambda self, path: "| `X-R001` | row | Tests: none |")
    snap = sources.snapshot({"name": "demo", "slug": "demo", "sha": "abc"}, "github", None, None)
    assert snap.error.startswith("CalledProcessError")


@pytest.mark.spec("PIPE-PAGES-R113")
def test_a_family_is_split_once_for_all_its_row_drawers(monkeypatch) -> None:
    from scripts.architecture_explorer import details

    splits = []
    real = details.re.split
    monkeypatch.setattr(details.re, "split", lambda *a, **k: splits.append(1) or real(*a, **k))
    docs = {"plan.md": "# Plan\n\nR001 here.\n\nR002 there.\n", "spec.md": "Spec text.\n"}
    ctx = details.Ctx("demo", "fam")
    for n in range(1, 40):
        details.row_excerpts(docs, f"DEMO-R{n:03d}", ctx)
    assert len(splits) <= 2


@pytest.mark.spec("PIPE-PAGES-R112")
def test_a_local_checkout_lends_its_objects_to_the_clone(tmp_path, monkeypatch) -> None:
    from scripts.architecture_explorer import sources

    (tmp_path / "group" / "demo" / ".git").mkdir(parents=True)
    monkeypatch.setenv("CANOPY_REFERENCE_ROOT", str(tmp_path))
    assert sources.local_reference("demo") == str(tmp_path / "group" / "demo")
    assert sources.local_reference("absent") is None
    monkeypatch.delenv("CANOPY_REFERENCE_ROOT")
    assert sources.local_reference("demo") is None
