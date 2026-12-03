"""Behaviour of the small shared core modules: bounded_json, layout, ontology_base, settings, distributions."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pipelines_hooks.core import distributions, layout, ontology_base, settings
from pipelines_hooks.core.bounded_json import read_bounded_json
from pipelines_hooks.core.errors import CannotRun, Unavailable


class _Refused(Exception):
    pass


# --- bounded_json -----------------------------------------------------------------------------


def test_bounded_json_decodes_a_payload_at_exactly_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_bytes(b'{"a": 1}')
    assert read_bounded_json(path, 8, what="policy", error=_Refused) == {"a": 1}


def test_bounded_json_refuses_one_byte_over_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_bytes(b'{"a": 1}')
    with pytest.raises(_Refused, match="^policy exceeds the size limit$"):
        read_bounded_json(path, 7, what="policy", error=_Refused)


def test_bounded_json_does_not_read_beyond_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "big.json"
    path.write_bytes(b"[" + b"1," * 100_000 + b"1]")
    with pytest.raises(_Refused, match="exceeds the size limit"):
        read_bounded_json(path, 16, what="policy", error=_Refused)


def test_bounded_json_refuses_undecodable_text_with_its_cause(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_bytes(b"{not json")
    with pytest.raises(_Refused, match="^policy is not valid JSON$") as caught:
        read_bounded_json(path, 100, what="policy", error=_Refused)
    assert caught.value.__cause__ is not None


def test_bounded_json_missing_file_is_an_os_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_bounded_json(tmp_path / "absent.json", 10, what="policy", error=_Refused)


# --- errors -----------------------------------------------------------------------------------


def test_unavailable_is_a_cannot_run_with_a_default_and_an_explicit_remedy() -> None:
    from pipelines_hooks.core import errors

    default = Unavailable("tool missing")
    assert isinstance(default, CannotRun)
    assert str(default) == "tool missing"
    assert default.remedy == "scripts/bootstrap.sh"
    assert Unavailable("x", remedy="run it").remedy == "run it"
    assert errors.SCANNERS_REMEDY == "scripts/bootstrap.sh --scanners"


# --- layout -----------------------------------------------------------------------------------


def test_layout_places_every_input_under_the_config_directory() -> None:
    assert layout.CONFIG_DIR == ".config"
    assert layout.REPO_LAYOUT == ".config/repo-layout.toml"
    assert layout.KISS_CONFIG == ".config/kiss.toml"
    assert layout.DUPEHOUND_DISTINCT == ".config/dupehound-distinct.toml"
    assert layout.RETIRED == {
        ".config/repo-layout.toml": ".repo-layout.toml",
        ".config/kiss.toml": ".kiss/kiss.toml",
        ".config/dupehound-distinct.toml": "dupehound-distinct.toml",
    }


@pytest.mark.parametrize("canonical", sorted(layout.RETIRED))
def test_located_returns_the_canonical_path_when_no_retired_copy_exists(tmp_path: Path, canonical: str) -> None:
    assert layout.located(tmp_path, canonical) == tmp_path / canonical


@pytest.mark.parametrize("canonical", sorted(layout.RETIRED))
def test_located_refuses_while_the_retired_file_exists(tmp_path: Path, canonical: str) -> None:
    retired = tmp_path / layout.RETIRED[canonical]
    retired.parent.mkdir(parents=True, exist_ok=True)
    retired.write_text("", encoding="utf-8")
    with pytest.raises(CannotRun, match="moved to") as caught:
        layout.located(tmp_path, canonical)
    assert layout.RETIRED[canonical] in str(caught.value)
    assert canonical in str(caught.value)


def test_located_refuses_a_dangling_retired_symlink(tmp_path: Path) -> None:
    (tmp_path / ".repo-layout.toml").symlink_to(tmp_path / "nowhere")
    with pytest.raises(CannotRun, match="moved to"):
        layout.located(tmp_path, layout.REPO_LAYOUT)


def test_located_rejects_an_unknown_canonical_path(tmp_path: Path) -> None:
    with pytest.raises(KeyError):
        layout.located(tmp_path, ".config/other.toml")


# --- ontology_base ----------------------------------------------------------------------------


def test_ontology_base_derives_every_iri_from_the_one_base() -> None:
    assert ontology_base.BASE == "https://knuckles-team.github.io/ontology/"
    assert ontology_base.CORE_ONTOLOGY == ontology_base.BASE + "core"
    assert ontology_base.CORE_NS == ontology_base.CORE_ONTOLOGY + "#"
    assert ontology_base.CONTRACT_NS == ontology_base.BASE + "surface-contract#"


# --- settings ---------------------------------------------------------------------------------


def test_setting_strips_the_value_and_falls_back_to_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CCCC_BIN", "  /opt/cccc \n")
    assert settings.setting("CCCC_BIN") == "/opt/cccc"
    monkeypatch.delenv("CCCC_BIN")
    assert settings.setting("CCCC_BIN") == ""
    assert settings.setting("CCCC_BIN", "  fallback  ") == "fallback"
    monkeypatch.setenv("CCCC_BIN", "")
    assert settings.setting("CCCC_BIN", "fallback") == "fallback"


def test_setting_refuses_an_undeclared_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NOT_DECLARED", "x")
    with pytest.raises(KeyError, match="undeclared setting 'NOT_DECLARED'"):
        settings.setting("NOT_DECLARED")


def test_every_known_setting_is_documented() -> None:
    assert all(name.isupper() and text.strip() for name, text in settings.KNOWN_SETTINGS.items())


def test_process_environment_is_an_independent_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINES_PROBE", "1")
    copy = settings.process_environment()
    assert copy["PIPELINES_PROBE"] == "1"
    assert copy == dict(os.environ)
    copy["PIPELINES_PROBE"] = "2"
    copy["ONLY_IN_COPY"] = "x"
    assert os.environ["PIPELINES_PROBE"] == "1"
    assert "ONLY_IN_COPY" not in os.environ


# --- distributions ----------------------------------------------------------------------------


def test_the_role_names_map_to_exactly_one_distribution_each() -> None:
    assert dict(distributions.DISTRIBUTIONS) == {
        "sdk": "scion-sdk",
        "meristem": "meristem",
        "medulla": "medulla",
        "overstory": "overstory",
        "tuig": "tuig",
        "axil": "axil",
    }
    assert distributions.distribution(distributions.SDK) == "scion-sdk"
    with pytest.raises(TypeError):
        distributions.DISTRIBUTIONS["sdk"] = "other"  # type: ignore[index]


def test_distribution_refuses_an_unknown_role() -> None:
    with pytest.raises(ValueError, match="unknown distribution role: nope") as caught:
        distributions.distribution("nope")
    assert isinstance(caught.value.__cause__, KeyError)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("Scion_SDK", "scion-sdk"), ("scion.sdk", "scion-sdk"), ("a-_.b", "a-b"), ("ABC", "abc"), ("", "")],
)
def test_normalized_collapses_separator_runs_and_case(value: str, expected: str) -> None:
    assert distributions.normalized(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("scion-sdk[graphql]>=1", "scion-sdk"),
        ("  Scion_SDK ==1.0", "scion-sdk"),
        ("a.b_c; python_version<'3.12'", "a-b-c"),
        ("9pkg", "9pkg"),
        ("-bad", ""),
        ("", ""),
        ("[extra]", ""),
    ],
)
def test_requirement_name_extracts_the_normalized_distribution(value: str, expected: str) -> None:
    assert distributions.requirement_name(value) == expected


def test_is_distribution_compares_the_normalized_spelling() -> None:
    assert distributions.is_distribution("Scion_SDK", "sdk") is True
    assert distributions.is_distribution("scion-sdk", "sdk") is True
    assert distributions.is_distribution("meristem", "sdk") is False
    assert distributions.is_distribution("scion-sdk", "meristem") is False


def test_distribution_for_finds_the_current_name_only() -> None:
    assert distributions.distribution_for(["requests", "Scion_SDK[x]>=2"], "sdk") == "scion-sdk"
    assert distributions.distribution_for(["requests"], "sdk") == "scion-sdk"
    assert distributions.distribution_for(["requests"], "sdk", default="Some_Other") == "some-other"
    assert distributions.distribution_for([], "tuig", default="") == ""
    assert distributions.distribution_for(["scion-sdk-old"], "sdk", default="kept") == "kept"


def test_project_distribution_reads_dependencies_and_every_extra() -> None:
    assert distributions.project_distribution({"dependencies": ["scion-sdk>=1"]}, "sdk", default="x") == "scion-sdk"
    extra = {"optional-dependencies": {"a": ["x"], "b": ("medulla>=2",)}}
    assert distributions.project_distribution(extra, "medulla", default="x") == "medulla"
    assert distributions.project_distribution({"dependencies": ("axil",)}, "axil", default="x") == "axil"
    assert distributions.project_distribution({}, "sdk", default="Fallback") == "fallback"
    assert distributions.project_distribution({}, "sdk") == "scion-sdk"


def test_project_distribution_ignores_malformed_tables() -> None:
    project = {"dependencies": "scion-sdk", "optional-dependencies": {"a": "scion-sdk", "b": 3}}
    assert distributions.project_distribution(project, "sdk", default="none") == "none"
    assert distributions.project_distribution({"optional-dependencies": ["scion-sdk"]}, "sdk", default="none") == "none"
