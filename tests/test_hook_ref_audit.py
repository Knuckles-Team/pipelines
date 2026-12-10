"""The hook-reference audit reports a workflow that runs an unselected hook id (PIPE-GATES-R119)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_hook_refs as audit  # noqa: E402

REGISTRY = {"owner": "o", "repositories": [{"name": "alpha", "slug": "alpha"}]}
WORKFLOW = """
      - run: uvx --from pre-commit==4.6.0 pre-commit run --config "$PINNED" ste-staged --from-ref "$B" --to-ref HEAD
      - run: uvx --from pre-commit==4.6.0 pre-commit run --config "$PINNED" $range --show-diff-on-failure
      - run: pre-commit run mypy-env --hook-stage manual --all-files
      # a comment saying pre-commit run every file is not a command
      - run: SKIP="${SKIP},ste-staged" pre-commit run --all-files
"""
CONFIG = "repos:\n- repo: x\n  hooks:\n  - id: mypy-env\n  - id: secrets\n"


def _api(path: str) -> object:
    if "/git/trees/" in path:
        return {"tree": [{"path": ".github/workflows/ci.yml"}, {"path": "README.md"}]}
    return {"archived": False, "default_branch": "main"}


def _fetch(repo: str, branch: str, path: str) -> str:
    return CONFIG if path == ".pre-commit-config.yaml" else WORKFLOW


@pytest.mark.spec("PIPE-GATES-R119")
def test_a_workflow_running_an_unselected_hook_id_is_reported() -> None:
    assert audit.referenced_ids(WORKFLOW) == {"ste-staged", "mypy-env"}
    findings = audit.audit(_api, _fetch, REGISTRY)
    assert len(findings) == 1
    assert "alpha" in findings[0] and "ste-staged" in findings[0] and "mypy-env" not in findings[0]


@pytest.mark.spec("PIPE-GATES-R119")
def test_the_hook_ref_audit_fails_the_run_on_a_finding(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(REGISTRY), encoding="utf-8")
    monkeypatch.setattr(audit, "REGISTRY", registry)
    assert audit.main([], api=_api, fetch=_fetch) == 1
    assert "HOOKREF alpha" in capsys.readouterr().out
