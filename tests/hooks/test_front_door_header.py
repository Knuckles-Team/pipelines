"""The front-door-header gate: planted violations and the clean tree (PIPE-PAGES-R070.2 to R070.6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.docs import front_door_header as fdh
from tests.hooks.conftest import Repo

HEADER = (
    "[Pages](https://knuckles-team.github.io/medulla/) · "
    "[Canopy](https://knuckles-team.github.io/architecture/#repo=medulla) · "
    "[Organization](https://knuckles-team.github.io/)"
)
README = f"# Medulla\n\n{HEADER}\n\nA graph engine for facts.\n"


def _repo(tmp_path: Path) -> Repo:
    repo = Repo(tmp_path / "repo")
    repo.root.mkdir()
    repo.git("init", "-q", "-b", "main")
    repo.git("remote", "add", "origin", "https://github.com/Knuckles-Team/medulla.git")
    return repo


@pytest.mark.spec("PIPE-PAGES-R070.2")
def test_gate_passes_a_header_with_the_three_pointers(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    repo.stage({"README.md": README})
    assert repo.run("front-door-header") == 0
    broken = README.replace("https://knuckles-team.github.io/architecture/#repo=medulla", "no canopy link here")
    repo.stage({"README.md": broken})
    assert repo.run("front-door-header") == 1


@pytest.mark.spec("PIPE-PAGES-R070.4")
def test_gate_refuses_an_unknown_identity(tmp_path: Path) -> None:
    repo = Repo(tmp_path / "no-remote")
    repo.root.mkdir()
    repo.git("init", "-q", "-b", "main")
    repo.stage({"README.md": README})
    assert repo.run("front-door-header") == 2, "no remote is exit 2, never a guess"
    ambiguous = Repo(tmp_path / "ambiguous")
    ambiguous.root.mkdir()
    ambiguous.git("init", "-q", "-b", "main")
    ambiguous.git("remote", "add", "upstream", "https://github.com/Knuckles-Team/medulla.git")
    ambiguous.git("remote", "add", "mirror", "https://github.com/Knuckles-Team/medulla.git")
    ambiguous.stage({"README.md": README})
    assert ambiguous.run("front-door-header") == 2, "two remotes and no origin is exit 2"


@pytest.mark.spec("PIPE-PAGES-R070.5")
def test_gate_evidence_names_the_resolved_destinations(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    repo.stage({"README.md": README})
    result = fdh.check(repo.root)
    assert result.exit_code() == 0
    assert any(line.startswith("identity=github.com/Knuckles-Team/medulla") for line in result.lines)
    for name, destination in fdh.expected_pointers("github.com/Knuckles-Team/medulla").items():
        assert any(f"name={name} destination={destination}" in line for line in result.lines), name
    broken = README.replace("https://knuckles-team.github.io/medulla/", "elsewhere")
    repo.stage({"README.md": broken})
    result = fdh.check(repo.root)
    assert result.exit_code() == 1
    assert any("missing-pages" in finding for finding in result.findings)


@pytest.mark.spec("PIPE-PAGES-R070.6")
def test_hot_path_passes_the_generated_readme(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    """The CLI on a generated README: the first run passes, the run without one pointer fails."""
    repo = _repo(tmp_path)
    repo.stage({"README.md": README})
    assert repo.run("front-door-header") == 0
    first = capsys.readouterr()
    assert "front door header: clean" in first.out, "the passing run reports itself"
    without_org = README.replace("[Organization](https://knuckles-team.github.io/)", "")
    repo.stage({"README.md": without_org})
    assert repo.run("front-door-header") == 1
    second = capsys.readouterr()
    assert "missing-org" in second.out, "the failure names the missing pointer"


@pytest.mark.spec("PIPE-PAGES-R070.2")
def test_the_old_organization_addresses_are_refused(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    """A header that still points at the retired organization site fails and names the address to use."""
    repo = _repo(tmp_path)
    old = README.replace(
        "https://knuckles-team.github.io/architecture/#repo=medulla",
        "https://knuckles-team.github.io/.github/architecture/#repo=medulla",
    )
    repo.stage({"README.md": old})
    assert repo.run("front-door-header") == 1
    out = capsys.readouterr().out
    assert "retired-address" in out and "missing-canopy" in out
    assert "use https://knuckles-team.github.io/architecture/" in out
