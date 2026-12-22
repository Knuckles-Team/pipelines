"""PIPE-RELEASE-R019.5: one repository publishes every package it declares, in the declared order."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.release import declared_packages

REPOSITORY = Path(__file__).resolve().parents[2]


def _project(directory: Path, name: str, version: str, requires: tuple[str, ...] = ()) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    dependencies = ", ".join(json.dumps(item) for item in requires)
    (directory / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "{version}"\ndependencies = [{dependencies}]\n', encoding="utf-8"
    )


def _declare(root: Path, *directories: str) -> None:
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    listed = ", ".join(json.dumps(item) for item in directories)
    (root / "pyproject.toml").write_text(f"{text}\n[tool.pipelines]\nrelease-packages = [{listed}]\n", encoding="utf-8")


def test_a_declared_package_publishes_before_the_package_that_requires_it(tmp_path: Path) -> None:
    # spec: PIPE-RELEASE-R019.5
    _project(tmp_path, "erp-agent", "2.0.0", ("scion-erp-guard>=2.5.3", "requests"))
    _project(tmp_path / "frappe_app", "scion-erp-guard", "2.5.3")
    _declare(tmp_path, "frappe_app", ".")

    packages = declared_packages.resolve(tmp_path)

    assert [(item.directory, item.name, item.root) for item in packages] == [
        ("frappe_app", "scion-erp-guard", False),
        (".", "erp-agent", True),
    ]
    assert packages[0].after == ()
    assert packages[1].after == (("scion-erp-guard", "2.5.3"),)


def test_a_repository_without_a_declaration_publishes_its_own_package_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-RELEASE-R019.5
    _project(tmp_path, "solo", "1.0.0")

    assert declared_packages.main(["--root", str(tmp_path)]) == 0

    assert json.loads(capsys.readouterr().out) == [
        {"directory": ".", "name": "solo", "version": "1.0.0", "root": True, "after": []}
    ]


def test_an_order_that_publishes_a_package_before_its_requirement_is_refused(tmp_path: Path) -> None:
    # spec: PIPE-RELEASE-R019.5
    _project(tmp_path, "erp-agent", "2.0.0", ("Scion_ERP.Guard>=2",))
    _project(tmp_path / "frappe_app", "scion-erp-guard", "2.5.3")
    _declare(tmp_path, ".", "frappe_app")

    with pytest.raises(CannotRun, match="PACKAGES_ORDER"):
        declared_packages.resolve(tmp_path)


@pytest.mark.parametrize(
    ("directories", "code"),
    [
        (("../elsewhere",), "PACKAGES_INVALID"),
        (("/abs",), "PACKAGES_INVALID"),
        ((".", "."), "PACKAGES_INVALID"),
        (("absent", "."), "PACKAGES_MISSING"),
        (("twin", "."), "PACKAGES_DUPLICATE"),
    ],
)
def test_an_invalid_declaration_is_refused_with_its_code(
    tmp_path: Path, directories: tuple[str, ...], code: str
) -> None:
    # spec: PIPE-RELEASE-R019.5
    _project(tmp_path, "main-package", "1.0.0")
    _project(tmp_path / "twin", "Main_Package", "1.0.0")
    _declare(tmp_path, *directories)

    with pytest.raises(CannotRun, match=code):
        declared_packages.resolve(tmp_path)


def test_the_release_workflow_builds_each_declared_package_in_order_and_releases_only_the_own_package() -> None:
    # spec: PIPE-RELEASE-R019.5
    workflow = yaml.safe_load((REPOSITORY / ".github/workflows/python_pipeline.yml").read_text(encoding="utf-8"))
    publish = workflow["jobs"]["publish-pypi"]
    assert "packages" in publish["needs"]
    assert publish["strategy"]["max-parallel"] == 1 and publish["strategy"]["fail-fast"] is True
    assert "fromJSON(needs.packages.outputs.list)" in publish["strategy"]["matrix"]["package"]
    assert publish["with"]["package"] == "${{ toJSON(matrix.package) }}"
    package = yaml.safe_load((REPOSITORY / ".github/workflows/package_release.yml").read_text(encoding="utf-8"))
    steps = {step.get("name"): step for step in package["jobs"]["build"]["steps"]}
    build = steps["Build and check the package"]["with"]
    release = next(s for s in package["jobs"]["publish"]["steps"] if s.get("name") == "Publish and release")["with"]
    assert build["directory"] == release["directory"] == "${{ fromJSON(inputs.package).directory }}"
    assert release["create-release"] == "${{ fromJSON(inputs.package).root }}"
    assert "fromJSON(inputs.package).after" in steps["Wait for the packages declared before this one"]["env"]["AFTER"]
    assert list(steps).index("Wait for the packages declared before this one") < list(steps).index(
        "Build and check the package"
    )
    for action_name, named in (
        ("build-python-package", ("Build package", "Build source distribution")),
        ("publish-python-package", ("Publish package", "Verify the PyPI release")),
    ):
        action = yaml.safe_load((REPOSITORY / f".github/actions/{action_name}/action.yml").read_text(encoding="utf-8"))
        assert action["inputs"]["directory"]["default"] == "."
        for name in named:
            step = next(item for item in action["runs"]["steps"] if item.get("name") == name)
            assert step["working-directory"] == "${{ inputs.directory }}", name


def test_the_command_refuses_an_order_that_lists_a_package_before_its_requirement(tmp_path: Path) -> None:
    # spec: PIPE-RELEASE-R019.5
    _project(tmp_path, "erp-agent", "2.0.0", ("scion-erp-guard>=2",))
    _project(tmp_path / "frappe_app", "scion-erp-guard", "2.5.3")
    _declare(tmp_path, ".", "frappe_app")

    with pytest.raises(CannotRun, match="PACKAGES_ORDER"):
        declared_packages.main(["--root", str(tmp_path)])
