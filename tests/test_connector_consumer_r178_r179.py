"""Immutable, source-bound proof for PIPE-CONNSPEC consumer rows R178-R179.

The fixture captures each connector's default-branch source bytes, the computed
specs/ status documents, the canonical provider mapping, the v0.1.0 tag tree and
the Pages API state. The receipt tests qualify the .1/.2/.4 adoption leaves at
the pinned SHAs; the .3 Pages rows stay explicitly HELD (the tagged tree has no
docs/, the chain default fails Build Docs, and a new consumer tag would publish)
and are asserted - never bound - by the held-row keeper below.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.cli import GROUPS

FIXTURE = Path(__file__).parent / "fixtures/connector_spec_delivery/consumer_train_r178_r179.json"
ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PROVIDER = "0572717f9986e1980c271cea396acdb58f6e22b9"
EXPECTED_CONNECTORS = {"seismic-events-mcp", "flight-sources-mcp"}
EXPECTED_SHA = {
    "seismic-events-mcp": "81babd79c83def1c7fd4820d75363c3909cfbd55",
    "flight-sources-mcp": "a2cba7394db28f986547fc146f274c4b2e02f895",
}
EXPECTED_SCOPE = [
    "PIPE-CONNSPEC-R178.1",
    "PIPE-CONNSPEC-R178.2",
    "PIPE-CONNSPEC-R178.4",
    "PIPE-CONNSPEC-R179.1",
    "PIPE-CONNSPEC-R179.2",
    "PIPE-CONNSPEC-R179.4",
]
EXPECTED_CONSUMER_HOOKS = {
    "connector-standard",
    "dependency-readiness",
    "secrets",
    "spec",
    "tests-fast",
}
REQUIRED_SPEC_MEMBERS = {"spec-decomposition", "spec-status", "spec-trailers"}


def _evidence() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _bytes(document: dict) -> bytes:
    assert document["encoding"] == "base64"
    content = base64.b64decode(document["data"], validate=True)
    assert len(content) == document["bytes"]
    assert hashlib.sha256(content).hexdigest() == document["sha256"]
    return content


def _receipt(evidence: dict, connector: str, row: str) -> dict:
    """The .1/.2/.4 adoption proof for one connector, replayed from the fixture."""
    receipt = evidence["repos"][connector]
    assert receipt["row"] == row
    sha = receipt["sha"]
    assert len(sha) == 40 and all(char in "0123456789abcdef" for char in sha)
    assert sha == EXPECTED_SHA[connector]

    # .1: a specs/ tree whose status computes with spec-status and is never tracked.
    assert receipt["specs_tree"], "empty specs/ tree"
    assert receipt["tracked_status_files"] == []
    assert receipt["status_docs"], "no computed status document"
    for name, doc in receipt["status_docs"].items():
        assert name.startswith("specs/") and name.endswith("/status.json")
        assert doc["schema_version"] == 2
        assert doc["requirement_ids"]
        assert doc["requirements"]

    # .2: the three spec hooks ride the canonical pipelines block of the config.
    config = yaml.safe_load(_bytes(receipt["source_files"][".pre-commit-config.yaml"]))
    blocks = [block for block in config["repos"] if block["repo"] == "https://github.com/Knuckles-Team/pipelines"]
    assert len(blocks) == 1
    assert blocks[0]["rev"] == "main"
    ids = {hook["id"] for hook in blocks[0]["hooks"]}
    assert ids == EXPECTED_CONSUMER_HOOKS
    assert ids <= set(evidence["provider"]["canonical_template"]["hooks"])
    assert "spec" in ids
    assert REQUIRED_SPEC_MEMBERS <= set(GROUPS["spec"])
    assert REQUIRED_SPEC_MEMBERS <= set(evidence["provider"]["spec_group"]["members"])

    # .4: the rapid-delivery section in the development skill.
    skill = _bytes(receipt["source_files"][receipt["skill_path"]]).decode("utf-8")
    assert "## Delivery contract" in skill
    assert "Specs are designed before implementation" in skill
    assert "Cite the owning spec row in the commit trailer" in skill

    # The one caller routes through the reusable connector pipeline.
    workflow = _bytes(receipt["source_files"][".github/workflows/connector.yml"]).decode("utf-8")
    assert "Knuckles-Team/pipelines/.github/workflows/connector_pipeline.yml@main" in workflow
    return receipt


@pytest.mark.spec("PIPE-CONNSPEC-R178.1")
@pytest.mark.spec("PIPE-CONNSPEC-R178.2")
@pytest.mark.spec("PIPE-CONNSPEC-R178.4")
def test_seismic_events_consumer_receipt() -> None:
    evidence = _evidence()
    assert evidence["provider"]["sha"] == EXPECTED_PROVIDER
    assert evidence["provider"]["canonical_template"]["rev"] == "main"
    assert set(evidence["repos"]) == EXPECTED_CONNECTORS
    assert evidence["scope"] == EXPECTED_SCOPE
    _receipt(evidence, "seismic-events-mcp", "PIPE-CONNSPEC-R178")


@pytest.mark.spec("PIPE-CONNSPEC-R179.1")
@pytest.mark.spec("PIPE-CONNSPEC-R179.2")
@pytest.mark.spec("PIPE-CONNSPEC-R179.4")
def test_flight_sources_consumer_receipt() -> None:
    evidence = _evidence()
    _receipt(evidence, "flight-sources-mcp", "PIPE-CONNSPEC-R179")


def test_pages_rows_remain_explicitly_held() -> None:
    """The .3 rows qualify nothing: asserted HELD, never bound (no mark.spec)."""
    evidence = _evidence()
    failures = {item["connector"]: item for item in evidence["recorded_pages_failures"]}
    for connector, receipt in evidence["repos"].items():
        dot_three = f"{receipt['row']}.3"
        assert receipt["strict_leaves"][dot_three] is False
        assert receipt["hold"]["dot_three"] == "HELD"
        assert "consumer-repository action outside pipelines' scope" in receipt["hold"]["hold_reason"]
        # The only v* tag carries pages/ but no docs/, and no site ever published.
        assert receipt["tag"]["name"] == "v0.1.0"
        assert receipt["tag"]["docs_dir_present"] is False
        assert receipt["tag"]["pages_dir_present"] is True
        assert receipt["pages_api"]["site_published"] is False
        assert receipt["pages_api"]["status"] is None
        assert dot_three not in evidence["scope"]
    # The structural cause is the pipelines chain itself: Pages on by default,
    # content source defaults to docs, the dashboard is enabled for the caller.
    chain = yaml.safe_load((ROOT / ".github/workflows/connector_pipeline.yml").read_text(encoding="utf-8"))
    inputs = (chain.get(True) or chain["on"])["workflow_call"]["inputs"]
    assert inputs["pages-enabled"]["default"] is True
    assert inputs["pages-content-source"]["default"] == "docs"
    publish = chain["jobs"]["publish-pages"]
    assert publish["uses"] == "Knuckles-Team/pipelines/.github/workflows/pages_pipeline.yml@main"
    assert publish["with"]["spec_dashboard_enabled"] is True
    assert publish["with"]["content_source"] == "${{ inputs.pages-content-source }}"
    # The recorded deploy failures name the missing docs/ directory exactly.
    for connector, job_id in (("launches-mcp", "149936721232"), ("seismic-events-mcp", "149090710190")):
        item = failures[connector]
        assert item["job_id"] == job_id
        assert item["job_name"] == "pipeline / publish-pages / deploy"
        assert item["conclusion"] == "failure"
        assert item["html_url"].endswith(f"/job/{item['job_id']}")
        assert "reserved stand-in" in item["sanitized"]
        assert "Config value 'docs_dir'" in item["error_line"]
        assert "isn't an existing directory" in item["error_line"]


def test_fixture_cannot_create_false_json_test_bindings() -> None:
    assert "mark.spec(" not in FIXTURE.read_text(encoding="utf-8")
    assert "# spec:" not in FIXTURE.read_text(encoding="utf-8")
