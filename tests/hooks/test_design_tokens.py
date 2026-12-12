"""The design-tokens conformance gate (PIPE-DESIGN-R016).

The gate reads the canonical source and each surface artifact: a planted
violation exits 1 and names the surface and the token; an unparsable source or
a missing token group exits 2 (cannot run, fails closed); a pristine copy of
the repository surfaces exits 0. The consumer seam is proven the same way: a
drifted fetched artifact is named by surface and token.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pipelines_hooks.design.tokens import main
from tests.hooks.conftest import HOOK_REPOSITORY

SURFACES = (
    "templates/design-language/tokens.json",
    "templates/mkdocs-theme/extra.css",
    "scripts/architecture_explorer/template.html",
)


def _copy_surfaces(root: Path) -> None:
    for relative in SURFACES:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HOOK_REPOSITORY / relative, target)


def test_a_pristine_copy_of_the_surfaces_passes(tmp_path: Path) -> None:
    # spec: PIPE-DESIGN-R016
    _copy_surfaces(tmp_path)
    assert main(["--root", str(tmp_path)]) == 0


def test_drift_fails_the_check(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    # spec: PIPE-DESIGN-R016
    _copy_surfaces(tmp_path)
    stylesheet = tmp_path / "templates" / "mkdocs-theme" / "extra.css"
    text = stylesheet.read_text(encoding="utf-8")
    planted = text.replace("--dl-brand-accent: #04bd88;", "--dl-brand-accent: #7c3aed;", 1)
    assert planted != text, "the planted target must exist"
    stylesheet.write_text(planted, encoding="utf-8")
    assert main(["--root", str(tmp_path)]) == 1
    error = capsys.readouterr().err
    assert "theme" in error
    assert "--dl-brand-accent" in error


def test_a_drifted_consumer_artifact_is_named(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    # spec: PIPE-DESIGN-R016
    _copy_surfaces(tmp_path)
    mirror = tmp_path / "axil-tokens.json"
    mirror.write_text(
        json.dumps(
            {
                "colors": {
                    "ACCENT_PRIMARY": "#7c3aed",
                    "BUTTON_TEXT": "#16251a",
                    "TEXT_MAIN": "#f1f5eb",
                    "BG_PRIMARY": "#121c17",
                    "BG_SECONDARY": "#1c2a22",
                }
            }
        ),
        encoding="utf-8",
    )
    assert main(["--root", str(tmp_path), "--artifact", f"axil={mirror}"]) == 1
    error = capsys.readouterr().err
    assert "axil" in error
    assert "ACCENT_PRIMARY" in error


def test_an_unparsable_source_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    # spec: PIPE-DESIGN-R016
    _copy_surfaces(tmp_path)
    source = tmp_path / "templates" / "design-language" / "tokens.json"
    source.write_text('{"groups": {', encoding="utf-8")
    assert main(["--root", str(tmp_path)]) == 2
    assert "CANNOT RUN" in capsys.readouterr().err


def test_a_missing_token_group_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    # spec: PIPE-DESIGN-R016
    _copy_surfaces(tmp_path)
    source = tmp_path / "templates" / "design-language" / "tokens.json"
    document = json.loads(source.read_text(encoding="utf-8"))
    del document["groups"]["motion"]
    source.write_text(json.dumps(document), encoding="utf-8")
    assert main(["--root", str(tmp_path)]) == 2
    error = capsys.readouterr().err
    assert "CANNOT RUN" in error
    assert "motion" in error


def test_an_unknown_consumer_artifact_exits_two(tmp_path: Path) -> None:
    # spec: PIPE-DESIGN-R016
    _copy_surfaces(tmp_path)
    assert main(["--root", str(tmp_path), "--artifact", "not-a-surface=/x"]) == 2
