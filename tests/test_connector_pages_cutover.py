"""The transitional pages mode ends when the last connector flips (PIPE-PAGES-R104)."""

from pathlib import Path

import pytest

from scripts import connector_pages_cutover as cutover


def _repo(base: Path, name: str, body: str) -> None:
    (base / name).mkdir()
    (base / name / "pyproject.toml").write_text(body, encoding="utf-8")


@pytest.mark.spec("PIPE-PAGES-R104")
def test_the_cutover_names_each_connector_still_on_legacy_and_passes_when_none_is(tmp_path, capsys) -> None:
    _repo(tmp_path, "done-mcp", '[tool.pipelines.connector]\npages = "standard"\n')
    _repo(tmp_path, "undeclared-mcp", '[project]\nname = "undeclared-mcp"\n')
    _repo(tmp_path, "old-mcp", '[tool.pipelines.connector]\npages = "legacy"\n')
    assert cutover.main([str(tmp_path)]) == 1
    out = capsys.readouterr()
    assert out.out.splitlines() == ["old-mcp: legacy", "undeclared-mcp: legacy"]
    (tmp_path / "old-mcp" / "pyproject.toml").write_text('[tool.pipelines.connector]\npages = "standard"\n')
    (tmp_path / "undeclared-mcp" / "pyproject.toml").write_text('[tool.pipelines.connector]\npages = "standard"\n')
    assert cutover.main([str(tmp_path)]) == 0
    assert "remove `legacy`" in capsys.readouterr().out
