"""PIPE-GATES-R109: a package scion-sdk carries is declared there once, never in the consumer."""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from pipelines_hooks.core.sdk_extras import SDK_BASE, SDK_EXTRAS
from pipelines_hooks.hygiene import sdk_conformance
from pipelines_hooks.supply_chain import centralized
from tests.hooks.conftest import Repo

_PYPROJECT = """[project]
name = "demo-app"
dependencies = ["scion-sdk[mcp]>=0.14", "pydantic>=2.14", "requests>=2.34", "left-pad>=1"]
[project.optional-dependencies]
test = ["pytest>=9.1.1", "pytest-asyncio>=1.4.0"]
[dependency-groups]
dev = ["ruff>=0.17", "pytest>=9.1.1", {include-group = "test"}]
[tool.uv]
override-dependencies = ["fastmcp>=4.0.0b1"]
"""


def _repo(root: Path, pyproject: str = _PYPROJECT, research: str | None = None) -> Path:
    (root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    if research is not None:
        folder = root / "specs" / "demo"
        folder.mkdir(parents=True)
        (folder / "research.md").write_text(research, encoding="utf-8")
    (root / "uv.lock").write_text("", encoding="utf-8")
    return root


def _findings(root: Path):
    notes = tuple(sorted(root.glob("specs/*/research.md")))
    return centralized.centralized_findings("demo", root, notes, reader=lambda p: p.read_text(encoding="utf-8"))


@pytest.mark.spec("PIPE-GATES-R109.1")
def test_the_table_names_one_extra_per_package_and_a_base_set() -> None:
    assert SDK_EXTRAS["pytest"] == "testing"
    assert SDK_EXTRAS["fastmcp"] == "mcp"
    assert SDK_EXTRAS["pydantic-ai-slim"] == "agents"
    assert "pydantic" in SDK_BASE
    assert not set(SDK_EXTRAS) & SDK_BASE


@pytest.mark.spec("PIPE-GATES-R109.2")
def test_a_direct_declaration_is_refused_naming_the_extra_in_every_section(tmp_path: Path) -> None:
    messages = [f.message for f in _findings(_repo(tmp_path))]

    def has(*parts: str) -> bool:
        return any(all(part in message for part in parts) for message in messages)

    assert has("[project.dependencies]", "'pydantic>=2.14'", "base install carries it; depend on scion-sdk")
    assert has("[project.dependencies]", "'requests>=2.34'", "depend on scion-sdk[requests]")
    assert has("[project.optional-dependencies.test]", "'pytest>=9.1.1'", "depend on scion-sdk[testing]")
    assert has("[dependency-groups.dev]", "'ruff>=0.17'", "depend on scion-sdk[lint]")
    assert has("[tool.uv.override-dependencies]", "'fastmcp>=4.0.0b1'", "depend on scion-sdk[mcp]")
    assert all(f.rule == "DEP_NOT_CENTRALIZED" for f in _findings(tmp_path))


@pytest.mark.spec("PIPE-GATES-R109.2")
def test_one_finding_per_package_and_a_local_only_package_stays(tmp_path: Path) -> None:
    findings = _findings(_repo(tmp_path))
    pytest_findings = [f for f in findings if "'pytest>=9.1.1'" in f.message]
    assert len(pytest_findings) == 1
    assert not any("left-pad" in f.message for f in findings)
    assert not any("scion-sdk[mcp]>=0.14" in f.message for f in findings)


@pytest.mark.spec("PIPE-GATES-R109.2")
@pytest.mark.parametrize("name", ["scion-sdk", "medulla", "pipelines-hooks"])
def test_scion_sdk_and_the_layer_below_it_are_exempt(tmp_path: Path, name: str) -> None:
    pyproject = f'[project]\nname = "{name}"\ndependencies = ["pydantic>=2", "pytest"]\n'
    assert _findings(_repo(tmp_path, pyproject)) == []


@pytest.mark.spec("PIPE-GATES-R109.3")
def test_the_rule_warns_before_the_date_and_blocks_from_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(centralized.BLOCKING_ENV, raising=False)
    day = centralized.CENTRALIZED_BLOCKING_FROM
    assert centralized.blocking(day - datetime.timedelta(days=1)) is False
    assert centralized.blocking(day) is True
    monkeypatch.setenv(centralized.BLOCKING_ENV, "1")
    assert centralized.blocking(day - datetime.timedelta(days=30)) is True
    monkeypatch.setenv(centralized.BLOCKING_ENV, "yes")
    assert centralized.blocking(day - datetime.timedelta(days=30)) is False


@pytest.mark.spec("PIPE-GATES-R109.4")
def test_sdk_conformance_and_the_gate_set_run_the_same_table_and_cover_groups_and_overrides(tmp_path: Path) -> None:
    from pipelines_hooks.supply_chain import dependencies

    root = _repo(tmp_path)
    found = [f for f in sdk_conformance.findings(root) if f.row == "R040"]
    text = " ".join(f.location + f.message for f in found)
    assert all(centralized.RULE in f.message for f in found)
    for part in ("[dependency-groups.dev]", "[tool.uv.override-dependencies]", "scion-sdk[testing]", "scion-sdk[lint]"):
        assert part in text
    direct = dependencies.dependency_findings(
        "demo", root, (root / "pyproject.toml", root / "uv.lock"), reader=lambda p: p.read_text(encoding="utf-8")
    )
    assert any(f.rule == centralized.RULE for f in direct)


@pytest.mark.spec("PIPE-GATES-R109.5")
def test_only_a_recorded_hard_incompatibility_with_an_upstream_link_is_an_exception(tmp_path: Path) -> None:
    research = (
        "# Research\n\n## Dependency exceptions\n\n"
        "- `cryptography`: held by an upstream cap, https://github.com/example/upstream/issues/1\n"
        "- `pytest` has no link and is not an exception\n\n## Other\n\n- `pydantic`: https://example.org/x\n"
    )
    root = _repo(tmp_path, research=research)
    declared = {f.message.split("'")[1].split(">")[0] for f in _findings(root)}
    assert "pytest" in declared
    assert "pydantic" in declared  # a link outside the section does not count
    pyproject = '[project]\nname = "demo-app"\ndependencies = ["cryptography>=50"]\n'
    (root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    assert _findings(root) == []
    (root / "specs" / "demo" / "research.md").write_text("# Research\n", encoding="utf-8")
    assert [f.rule for f in _findings(root)] == ["DEP_NOT_CENTRALIZED"]


@pytest.mark.spec("PIPE-GATES-R109")
@pytest.mark.spec("PIPE-GATES-R109.9")
def test_sdk_conformance_and_the_gate_warn_then_fail_with_the_exit_status(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo.commit({"pyproject.toml": _PYPROJECT, "uv.lock": "version = 1\n"})
    root = repo.root
    monkeypatch.setattr(centralized, "CENTRALIZED_BLOCKING_FROM", datetime.date.today() + datetime.timedelta(days=14))
    monkeypatch.delenv(centralized.BLOCKING_ENV, raising=False)
    assert sdk_conformance.main(["--root", str(root)]) == 0
    staged = capsys.readouterr().out
    assert "WARN" in staged and "DEP_NOT_CENTRALIZED" in staged and "blocking from" in staged
    assert repo.run("supply-chain", str(root)) == 0
    assert "WARN " in capsys.readouterr().out
    monkeypatch.setattr(centralized, "CENTRALIZED_BLOCKING_FROM", datetime.date.today())
    assert sdk_conformance.main(["--root", str(root)]) == 1
    capsys.readouterr()
    assert repo.run("supply-chain", str(root)) == 1
    assert "FAIL " in capsys.readouterr().out


@pytest.mark.spec("PIPE-GATES-R109.1")
def test_the_table_derives_from_the_requires_dist_of_a_published_sdk() -> None:
    from pipelines_hooks.core.sdk_extras import derive

    lines = [
        "pytest>=9; extra == 'testing'",
        'Fast_MCP>=4 ; extra == "mcp"',
        "scion-sdk[server]; extra == 'a2a'",
        "pydantic>=2",
    ]
    assert derive(lines) == {"pytest": "testing", "fast-mcp": "mcp"}
