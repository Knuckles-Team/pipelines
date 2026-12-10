"""The ruleset audit reports drift from `CI required` and never changes a repository (PIPE-GATES-R048)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_ruleset_conformance as audit  # noqa: E402


def _rules(*contexts: str) -> list[dict]:
    checks = [{"context": c} for c in contexts]
    return [{"type": "deletion"}, {"type": "required_status_checks", "parameters": {"required_status_checks": checks}}]


def _api(repos: dict[str, dict]):
    calls: list[str] = []

    def get(path: str) -> object:
        calls.append(path)
        name = path.split("/")[2]
        repo = repos[name]
        if path.endswith("/rules/branches/main"):
            return repo["rules"]
        info = {"archived": repo.get("archived", False), "default_branch": "main"}
        if repo.get("auto", True) is not None:
            info["allow_auto_merge"] = repo.get("auto", True)
        return info

    get.calls = calls  # type: ignore[attr-defined]
    return get


@pytest.mark.spec("PIPE-GATES-R048")
def test_a_wrong_or_missing_required_check_is_drift() -> None:
    api = _api(
        {
            "good": {"rules": _rules("CI required")},
            "old": {"rules": _rules("gates / gates")},
            "extra": {"rules": _rules("CI required", "pytest")},
            "none": {"rules": _rules()},
        }
    )
    found = audit.audit(api, "o", ["good", "old", "extra", "none"], exclude={})
    assert [f.split(":")[0] for f in found] == ["old", "extra", "none"]
    assert "no required check" in found[2]


@pytest.mark.spec("PIPE-GATES-R048")
def test_archived_and_excluded_repositories_are_skipped_and_auto_merge_is_checked() -> None:
    api = _api(
        {
            "dead": {"rules": _rules(), "archived": True},
            "later": {"rules": _rules()},
            "manual": {"rules": _rules("CI required"), "auto": False},
        }
    )
    found = audit.audit(api, "o", ["dead", "later", "manual"], exclude={"later": "reason"})
    assert found == ["manual: allow_auto_merge is off"]


@pytest.mark.spec("PIPE-GATES-R048")
def test_main_prints_the_list_exits_one_and_only_reads(capsys: pytest.CaptureFixture[str]) -> None:
    api = _api({"old": {"rules": _rules("pytest")}})
    assert audit.main(["--repo", "old"], api=api) == 1
    out = capsys.readouterr().out
    assert "DRIFT old: main requires [pytest]" in out
    assert all(call.startswith("repos/") for call in api.calls)  # type: ignore[attr-defined]


@pytest.mark.spec("PIPE-GATES-R048")
def test_the_registry_lists_the_fleet_and_the_workflow_is_scheduled_and_read_only() -> None:
    owner, names = audit.registry_repos()
    assert owner == "Knuckles-Team"
    assert {"arbora", "scion-sdk", ".github"} <= set(names)
    flow = yaml.safe_load((ROOT / ".github/workflows/ruleset_audit.yml").read_text(encoding="utf-8"))
    assert flow[True]["schedule"] and "workflow_dispatch" in flow[True]
    assert flow["permissions"] == {"contents": "read"}
    assert any("audit_ruleset_conformance.py" in step.get("run", "") for step in flow["jobs"]["audit"]["steps"])


@pytest.mark.spec("PIPE-GATES-R048")
def test_an_unreadable_auto_merge_setting_is_reported_as_unreadable_not_off() -> None:
    api = _api({"hidden": {"rules": _rules("CI required"), "auto": None}})
    found = audit.audit(api, "o", ["hidden"], exclude={})
    assert found == ["hidden: cannot read allow_auto_merge (set RULESET_AUDIT_TOKEN with administration read)"]


def _group_api(members: list[str], error: Exception | None = None):
    def get(path: str) -> object:
        if error is not None:
            raise error
        assert "runner-groups/3/repositories" in path
        return {"repositories": [{"name": n} for n in members]}

    return get


@pytest.mark.spec("PIPE-GATES-R116")
def test_a_connector_outside_the_runner_group_is_a_finding() -> None:
    api = _group_api(["in-mcp"])
    found = audit.runner_group_findings(api, "org", ["in-mcp", "out-mcp"])
    assert len(found) == 1 and found[0].startswith("out-mcp: not in runner group 3")
    assert audit.runner_group_findings(api, "org", ["in-mcp"]) == []


@pytest.mark.spec("PIPE-GATES-R116")
def test_an_unreadable_runner_group_is_one_finding() -> None:
    import urllib.error

    err = urllib.error.HTTPError("u", 403, "denied", None, None)  # type: ignore[arg-type]
    found = audit.runner_group_findings(_group_api([], err), "org", ["a-mcp", "b-mcp"])
    assert len(found) == 1 and "HTTP 403" in found[0]


@pytest.mark.spec("PIPE-GATES-R116")
def test_the_apply_script_admits_the_repository_before_the_green_run_gate() -> None:
    text = (ROOT / "scripts" / "apply_repo_ci_settings.sh").read_text(encoding="utf-8")
    assert text.index("runner-groups/$GROUP/repositories") < text.index("refusing: the latest push run")


@pytest.mark.spec("PIPE-GATES-R116")
def test_a_connector_without_a_pages_site_is_a_finding() -> None:
    import urllib.error

    def api(path: str) -> object:
        if "/on-mcp/" in path:
            return {"build_type": "workflow"}
        if path.endswith("/old-mcp"):
            return {"archived": True}
        if path.endswith("/off-mcp"):
            return {"archived": False}
        raise urllib.error.HTTPError("u", 404, "nf", None, None)  # type: ignore[arg-type]

    found = audit.pages_findings(api, "org", ["on-mcp", "off-mcp", "old-mcp"])
    assert len(found) == 1 and found[0].startswith("off-mcp: Pages is not enabled")


@pytest.mark.spec("PIPE-GATES-R116")
def test_the_apply_script_enables_pages_before_the_green_run_gate() -> None:
    text = (ROOT / "scripts" / "apply_repo_ci_settings.sh").read_text(encoding="utf-8")
    assert text.index("build_type=workflow") < text.index("refusing: the latest push run")
