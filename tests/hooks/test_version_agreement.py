"""PIPE-RELEASE-R034.6 and R034.7: the version has one tool and one check, and the retired bump files are refused."""

from __future__ import annotations

import pytest

from pipelines_hooks.cli import GATES
from pipelines_hooks.connector import version as connector_version
from tests.hooks.conftest import Repo

PYPROJECT = '[project]\nname = "fixture"\nversion = "1.2.3"\ndependencies = []\n'
LOCK = 'version = 1\n\n[[package]]\nname = "fixture"\nversion = "1.2.3"\nsource = { editable = "." }\n'


# spec: PIPE-RELEASE-R034.7
def test_version_agreement_passes_a_repository_whose_places_agree(repo: Repo) -> None:
    repo.commit({"pyproject.toml": PYPROJECT, "uv.lock": LOCK}, message="fixture")
    assert GATES["version-agreement"] == "pipelines_hooks.release.version_agreement"
    assert repo.run("version-agreement") == 0


# spec: PIPE-RELEASE-R034.7
def test_version_agreement_names_the_place_that_drifted(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit({"pyproject.toml": PYPROJECT, "uv.lock": LOCK.replace('version = "1.2.3"\nsource', 'version = "1.2.0"\nsource')}, message="fixture")
    assert repo.run("version-agreement") == 1
    assert "uv.lock" in capsys.readouterr().out


# spec: PIPE-RELEASE-R034.7
def test_version_agreement_passes_a_repository_with_no_version(repo: Repo) -> None:
    repo.commit({"README.md": "# nothing to version\n"}, message="fixture")
    assert repo.run("version-agreement") == 0


# spec: PIPE-RELEASE-R034.7
def test_bump_files_are_refused(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    repo.commit({"pyproject.toml": PYPROJECT, ".bumpversion.cfg": "[bumpversion]\ncurrent_version = 1.2.3\n"}, message="fixture")
    assert GATES["bump-files-retired"] == "pipelines_hooks.release.bump_files_retired"
    assert repo.run("bump-files-retired") == 1
    assert ".bumpversion.cfg is tracked" in capsys.readouterr().out


# spec: PIPE-RELEASE-R034.7
def test_a_bump_tool_dependency_is_refused_and_a_changelog_mention_is_not(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    pyproject = PYPROJECT.replace("dependencies = []", 'dependencies = []\n\n[dependency-groups]\ndev = ["bump2version>=1.0.1", "pytest"]')
    repo.commit({"pyproject.toml": pyproject, "CHANGELOG.md": "## 1.0.0\n- replaced bump2version\n"}, message="fixture")
    assert repo.run("bump-files-retired") == 1
    out = capsys.readouterr().out
    assert "bump2version>=1.0.1" in out and "CHANGELOG" not in out


# spec: PIPE-RELEASE-R034.7
def test_a_repository_without_bump_files_passes(repo: Repo) -> None:
    repo.commit({"pyproject.toml": PYPROJECT, "CHANGELOG.md": "## 1.0.0\n- replaced bump2version\n"}, message="fixture")
    assert repo.run("bump-files-retired") == 0


# spec: PIPE-RELEASE-R034.6
def test_the_connector_stamp_changes_every_place_through_autoversioner(repo: Repo) -> None:
    repo.commit({"pyproject.toml": PYPROJECT, "uv.lock": LOCK}, message="fixture")
    assert connector_version.main(["--root", str(repo.root), "bump", "minor"]) == 0
    assert 'version = "1.3.0"' in (repo.root / "pyproject.toml").read_text()
    assert 'version = "1.3.0"' in (repo.root / "uv.lock").read_text()
