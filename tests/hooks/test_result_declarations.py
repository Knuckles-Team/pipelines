"""Declared check inputs (PIPE-GATES-R110.1)."""

from __future__ import annotations

import pytest

from pipelines_hooks.results.declarations import DeclarationError, fill, load_declarations, match, parse_declarations

TEXT = """
[checks."ruff"]
files = ["**/*.py"]
config = ["pyproject.toml"]
tools = ["ruff --version"]
env = ["RUFF_CACHE"]

[checks."clippy:*"]
files = ["crates/{package}/**"]
commands = ["cargo xtask crate-digest --package {package}"]
volatile = false
max_age_days = 30
"""


def test_a_declaration_loads_a_template_matches_and_an_unknown_key_refuses(tmp_path) -> None:
    # spec: PIPE-GATES-R110.1
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "check-inputs.toml").write_text(TEXT, encoding="utf-8")
    declarations = load_declarations(tmp_path)
    ruff = match(declarations, "ruff")
    assert ruff is not None and ruff.files == ("**/*.py",) and ruff.tools == ("ruff --version",)
    assert ruff.max_age_days == 14 and ruff.volatile is False and ruff.env == ("RUFF_CACHE",)
    template = match(declarations, "clippy:medulla-core")
    assert template is not None and template.max_age_days == 30
    filled = fill(template, "clippy:medulla-core", {"package": "medulla-core"})
    assert filled.id == "clippy:medulla-core"
    assert filled.files == ("crates/medulla-core/**",)
    assert filled.commands == ("cargo xtask crate-digest --package medulla-core",)
    assert match(declarations, "fmt") is None
    assert load_declarations(tmp_path / "nowhere") == {}
    for refused in (
        '[checks."x"]\nfile = ["a"]\n',
        '[checks."x"]\nmax_age_days = 91\n',
        '[checks."x"]\nmax_age_days = 0\n',
        '[checks."x"]\nvolatile = "yes"\n',
        '[checks."x"]\nfiles = "a"\n',
        '[other]\nfiles = ["a"]\n',
    ):
        with pytest.raises(DeclarationError, match="DECLARATION_UNKNOWN_KEY"):
            parse_declarations(refused)
