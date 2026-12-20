"""PIPE-GATES-R133: every dependency fixture fails naming its setup command when the dependency is missing.

Each test monkeypatches the one probe its fixture reads, calls the fixture body and
observes the failure: the message names the setup command, and the test never skips.
The ``layout_engine`` fixture carries its proof beside the layout tests it guards
(``tests/test_architecture_explorer.py::test_a_missing_layout_engine_fails_with_the_setup_step_instead_of_skipping``).
"""

from __future__ import annotations

import pytest

from pipelines_hooks.core.errors import SCANNERS_REMEDY, Unavailable
from tests import conftest, dependency_setup


@pytest.mark.spec("PIPE-GATES-R133")
def test_a_missing_node_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_node_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.node_engine._get_wrapped_function()()
    assert "node is not installed" in str(refusal.value)
    assert dependency_setup.NODE_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R133")
def test_a_missing_browser_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "find_chromium", lambda: None)
    with pytest.raises(Failed) as refusal:
        conftest.headless_chromium._get_wrapped_function()()
    assert "no headless Chromium found" in str(refusal.value)
    assert dependency_setup.BROWSER_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R133")
def test_a_missing_codespell_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_codespell_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.codespell_tool._get_wrapped_function()()
    assert "codespell is not installed" in str(refusal.value)
    assert dependency_setup.CODESPELL_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R133")
def test_a_missing_ruff_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_ruff_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.ruff_tool._get_wrapped_function()()
    assert "neither ruff nor uvx" in str(refusal.value)
    assert dependency_setup.RUFF_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R133")
def test_a_missing_uv_fails_naming_the_setup_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    monkeypatch.setattr(dependency_setup, "_uv_present", lambda: False)
    with pytest.raises(Failed) as refusal:
        conftest.uv_tool._get_wrapped_function()()
    assert "uv is not installed" in str(refusal.value)
    assert dependency_setup.UV_SETUP in str(refusal.value)


@pytest.mark.spec("PIPE-GATES-R133")
def test_a_missing_scanner_fails_naming_the_install_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from _pytest.outcomes import Failed

    class _Marker:
        args = ("jscpd",)

    class _Node:
        def iter_markers(self, name: str) -> list[_Marker]:
            return [_Marker()] if name == "scanner" else []

    class _Request:
        node = _Node()

    def refuse(tool: str) -> str:
        raise Unavailable(f"{tool} is not installed", remedy=SCANNERS_REMEDY)

    monkeypatch.setattr(dependency_setup, "resolve", refuse)
    with pytest.raises(Failed) as refusal:
        conftest.pinned_scanners._get_wrapped_function()(_Request(), monkeypatch)
    assert "jscpd is not installed" in str(refusal.value)
    assert dependency_setup.SCANNERS_SETUP in str(refusal.value)
