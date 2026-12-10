"""The part audit reports a spec without a Part: line and never changes a repository (PIPE-GATES-R118)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_part_lines as audit  # noqa: E402

REGISTRY = {
    "owner": "o",
    "repositories": [{"name": "alpha", "slug": "alpha"}, {"name": "beta", "slug": "beta"}],
    "pages_node": {"alpha": "al", "beta": "be"},
}
SPECS = {
    "alpha": {"specs/one/spec.md": "# ONE\n\nPart: al.x — X\n", "specs/two/spec.md": "# TWO\n\nNo part.\n"},
    "beta": {"specs/three/spec.md": "# THREE\n\nPart: be\n"},
}


def _api():
    calls: list[str] = []

    def get(path: str) -> object:
        calls.append(path)
        name = path.split("/")[2]
        if "/git/trees/" in path:
            return {"tree": [{"path": p} for p in SPECS[name]] + [{"path": "README.md"}]}
        return {"archived": False, "default_branch": "main"}

    get.calls = calls  # type: ignore[attr-defined]
    return get


def _fetch(repo: str, branch: str, path: str) -> str:
    return SPECS[repo.split("/")[1]][path]


@pytest.mark.spec("PIPE-GATES-R118")
def test_a_spec_without_a_part_line_is_reported_with_its_repository() -> None:
    found = audit.audit(_api(), _fetch, REGISTRY)
    assert len(found) == 1
    assert found[0].startswith("alpha: ") and "PART_MISSING" in found[0] and "specs/two" in found[0]


@pytest.mark.spec("PIPE-GATES-R118")
def test_the_audit_only_reads_and_fails_the_run_on_a_finding(capsys: pytest.CaptureFixture[str]) -> None:
    api = _api()
    assert audit.audit(api, _fetch, REGISTRY, only=["beta"]) == []
    assert all(call.startswith("repos/") for call in api.calls)  # type: ignore[attr-defined]
    assert audit.main(["--repo", "nosuch"], api=api, fetch=_fetch) == 0
    assert "part audit: 0 finding(s)" in capsys.readouterr().out
