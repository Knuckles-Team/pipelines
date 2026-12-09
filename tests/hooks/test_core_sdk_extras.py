"""The scion-sdk extras derivations: core/sdk_extras.py derive and installed_extras."""

from __future__ import annotations

import importlib.metadata

import pytest

from pipelines_hooks.core import sdk_extras


class _FakeMetadata:
    """Stand-in for ``importlib.metadata``: the module reads ``metadata`` from its own namespace.

    ``requires_result`` is the list (or None) the fake returns, or an exception instance
    to raise, standing for a distribution that is not installed.
    """

    PackageNotFoundError = importlib.metadata.PackageNotFoundError

    def __init__(self, requires_result: list[str] | None | Exception) -> None:
        self._requires_result = requires_result

    def requires(self, name: str) -> list[str] | None:
        assert name == "scion-sdk"
        if isinstance(self._requires_result, Exception):
            raise self._requires_result
        return self._requires_result


# --- derive -----------------------------------------------------------------------------------------


def test_derive_maps_an_extra_line_to_its_package() -> None:
    assert sdk_extras.derive(["pytest>=9; extra == 'testing'"]) == {"pytest": "testing"}


def test_derive_normalizes_the_package_name_and_the_quoting() -> None:
    lines = ['Fast_MCP>=4 ; extra == "mcp"', "PyArrow>=23;extra=='dataprep'"]
    assert sdk_extras.derive(lines) == {"fast-mcp": "mcp", "pyarrow": "dataprep"}


def test_derive_skips_a_line_that_names_no_extra() -> None:
    assert sdk_extras.derive(["pydantic>=2", "", "   "]) == {}


def test_derive_does_not_count_a_self_reference_as_a_package() -> None:
    lines = ["scion-sdk[server]; extra == 'a2a'", "scion-sdk; extra == 'mcp'"]
    assert sdk_extras.derive(lines) == {}


def test_the_first_extra_that_names_a_package_wins() -> None:
    lines = ["pytest>=9; extra == 'testing'", "pytest>=9; extra == 'lint'"]
    assert sdk_extras.derive(lines) == {"pytest": "testing"}


# --- installed_extras ------------------------------------------------------------------------------


def test_installed_extras_derives_the_table_of_the_installed_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sdk_extras,
        "metadata",
        _FakeMetadata(["pytest>=9; extra == 'testing'", "scion-sdk[server]; extra == 'a2a'"]),
    )
    assert sdk_extras.installed_extras() == {"pytest": "testing"}


def test_installed_extras_is_none_when_the_installed_sdk_declares_no_extras(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sdk_extras, "metadata", _FakeMetadata([]))
    assert sdk_extras.installed_extras() is None


def test_installed_extras_is_none_when_the_installed_sdk_has_no_requires_dist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sdk_extras, "metadata", _FakeMetadata(None))
    assert sdk_extras.installed_extras() is None


def test_installed_extras_is_none_when_scion_sdk_is_not_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sdk_extras, "metadata", _FakeMetadata(importlib.metadata.PackageNotFoundError("scion-sdk")))
    assert sdk_extras.installed_extras() is None
