"""The per-repository ``[tool.pipelines_hooks]`` table: pipelines_hooks/core/config.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.core import config
from pipelines_hooks.core.config import RepoConfig, load_config, string_tuple
from pipelines_hooks.core.errors import CannotRun


def _pyproject(root: Path, body: str) -> None:
    (root / "pyproject.toml").write_text(body, encoding="utf-8")


def test_a_repository_without_a_pyproject_has_an_empty_configuration(tmp_path: Path) -> None:
    loaded = load_config(tmp_path)
    assert loaded.root == tmp_path
    assert dict(loaded.table) == {}
    assert loaded.packages() == ()
    assert dict(loaded.section("kiss")) == {}


def test_a_pyproject_without_the_table_has_an_empty_configuration(tmp_path: Path) -> None:
    _pyproject(tmp_path, '[project]\nname = "x"\n')
    assert dict(load_config(tmp_path).table) == {}


def test_the_declared_table_is_loaded(tmp_path: Path) -> None:
    _pyproject(
        tmp_path, '[tool.pipelines_hooks]\npackages = ["a", "b"]\n[tool.pipelines_hooks.kiss]\npaths = ["src"]\n'
    )
    loaded = load_config(tmp_path)
    assert loaded.packages() == ("a", "b")
    assert loaded.required_packages() == ("a", "b")
    assert dict(loaded.section("kiss")) == {"paths": ["src"]}


def test_an_unknown_top_level_key_is_refused_by_name(tmp_path: Path) -> None:
    _pyproject(tmp_path, "[tool.pipelines_hooks]\nzeta = 1\nalpha = 2\n")
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\] has unknown key\(s\): alpha, zeta$"):
        load_config(tmp_path)


def test_every_declared_section_is_a_known_top_level_key(tmp_path: Path) -> None:
    body = "[tool.pipelines_hooks]\n" + "".join(f"{name} = {{}}\n" for name in config.SECTIONS) + 'packages = ["p"]\n'
    _pyproject(tmp_path, body)
    assert load_config(tmp_path).packages() == ("p",)


def test_an_unparseable_pyproject_cannot_run(tmp_path: Path) -> None:
    _pyproject(tmp_path, "[tool.pipelines_hooks\n")
    with pytest.raises(CannotRun, match="cannot read .*pyproject.toml"):
        load_config(tmp_path)


def test_an_undecodable_pyproject_cannot_run(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_bytes(b"\xff\xfe")
    with pytest.raises(CannotRun, match="cannot read"):
        load_config(tmp_path)


def test_a_table_that_is_not_a_table_is_refused(tmp_path: Path) -> None:
    _pyproject(tmp_path, "[tool]\npipelines_hooks = 3\n")
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\] must be a table$"):
        load_config(tmp_path)


def test_a_section_must_be_a_table(tmp_path: Path) -> None:
    loaded = RepoConfig(root=tmp_path, table={"kiss": ["x"]})
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\.kiss\] must be a table$"):
        loaded.section("kiss")


def test_a_section_refuses_unknown_keys_sorted(tmp_path: Path) -> None:
    loaded = RepoConfig(root=tmp_path, table={"kiss": {"paths": [], "b": 1, "a": 2}})
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\.kiss\] has unknown key\(s\): a, b$"):
        loaded.section("kiss")


def test_a_section_accepts_exactly_its_declared_keys(tmp_path: Path) -> None:
    for name, keys in config.SECTIONS.items():
        table = {name: dict.fromkeys(sorted(keys), 1)}
        assert dict(RepoConfig(root=tmp_path, table=table).section(name)) == dict.fromkeys(sorted(keys), 1)


def test_required_packages_fails_closed_when_none_are_declared(tmp_path: Path) -> None:
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\] declares no packages$"):
        RepoConfig(root=tmp_path).required_packages()


def test_string_tuple_strips_and_preserves_order() -> None:
    assert string_tuple([" b ", "a"], "x") == ("b", "a")
    assert string_tuple([], "x") == ()


@pytest.mark.parametrize("value", ["abc", ("a",), [1], ["a", ""], ["a", "  "], None, {"a": 1}])
def test_string_tuple_refuses_anything_but_a_list_of_non_empty_strings(value: object) -> None:
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\] field must be a list of strings$"):
        string_tuple(value, "field")


def test_string_tuple_refuses_duplicates_after_stripping() -> None:
    with pytest.raises(CannotRun, match=r"^\[tool\.pipelines_hooks\] field contains duplicates$"):
        string_tuple(["a", " a "], "field")


def test_the_loaded_configuration_is_immutable(tmp_path: Path) -> None:
    import dataclasses

    loaded = RepoConfig(root=tmp_path)
    with pytest.raises(dataclasses.FrozenInstanceError):
        loaded.root = tmp_path / "other"  # type: ignore[misc]
