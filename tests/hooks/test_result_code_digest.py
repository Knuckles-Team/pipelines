"""The key of a published gate carries the digest of that gate's own code (PIPE-GATES-R110.2)."""

from __future__ import annotations

from pathlib import Path

from pipelines_hooks.results import code_digest
from pipelines_hooks.results.code_digest import closure, gate_code_digest, module_digest


def test_a_gates_code_digest_covers_its_imports_and_not_an_unrelated_gate() -> None:
    # spec: PIPE-GATES-R110.2
    files, _external = closure("pipelines_hooks.hygiene.mermaid")
    names = {path.relative_to(code_digest.BASE).as_posix() for path in files}
    assert "hygiene/mermaid.py" in names and "hygiene/mermaid_rules.py" in names and "core/tracked.py" in names
    assert "hygiene/root.py" not in names and "specs/standard.py" not in names
    assert gate_code_digest("mermaid") == module_digest("pipelines_hooks.hygiene.mermaid")
    assert gate_code_digest("mermaid") != gate_code_digest("root-hygiene")


def test_the_digest_changes_with_a_module_it_imports_and_not_with_another(tmp_path: Path, monkeypatch) -> None:
    # spec: PIPE-GATES-R110.2
    package = tmp_path / "pipelines_hooks"
    (package / "core").mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "core" / "__init__.py").write_text("")
    (package / "core" / "helper.py").write_text("VALUE = 1\n")
    (package / "gate_a.py").write_text(
        "from pipelines_hooks.core import helper\n\ndef main(argv):\n    return helper.VALUE\n"
    )
    (package / "gate_b.py").write_text("def main(argv):\n    return 0\n")
    monkeypatch.setattr(code_digest, "BASE", package)
    code_digest.module_digest.cache_clear()
    a, b = module_digest("pipelines_hooks.gate_a"), module_digest("pipelines_hooks.gate_b")
    (package / "core" / "helper.py").write_text("VALUE = 2\n")
    code_digest.module_digest.cache_clear()
    assert module_digest("pipelines_hooks.gate_a") != a
    assert module_digest("pipelines_hooks.gate_b") == b
    code_digest.module_digest.cache_clear()
