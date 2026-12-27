"""Built behaviour is not removed without a row for it, on real Git histories."""

import pytest

from tests.hooks.conftest import Repo
from tests.hooks.test_spec_trailers import _requirements_md

RID = "DEMO-R001"
MODULE = "def export_report():\n    return 1\n"
CALLER = "from src.report import export_report\n\nVALUE = export_report()\n"
MARKED = "# spec: DEMO-R001\nfrom src.report import export_report\n\ndef test_export():\n    assert export_report()\n"
REASON = "No operation or command serves the report any more."


def _rows(clause: str = "") -> str:
    row = f"| `{RID}` | **Report export.** An operator exports a report. {clause} | |"
    return _requirements_md(RID).replace(f"| `{RID}`", row + "\n| `DEMO-R000`", 1)


def _built(repo: Repo) -> str:
    files = {
        "specs/demo/requirements.md": _rows(),
        "src/report.py": MODULE,
        "src/app.py": CALLER,
        "tests/test_report.py": MARKED,
    }
    return repo.commit(files, f"deliver\n\nSpec: {RID}")


def _delete(repo: Repo, *paths: str) -> None:
    for path in paths:
        repo.git("rm", "-q", path)


# spec: PIPE-CONNSPEC-R001.6
def test_a_deleted_module_with_callers_needs_a_row(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = _built(repo)
    _delete(repo, "src/report.py")
    repo.commit({"src/app.py": "VALUE = 1\n"}, "tidy\n\nSpec: none (refactoring)")
    capsys.readouterr()
    assert repo.run("spec-trailers", "--base-ref", base) == 1
    out = capsys.readouterr().out
    assert "src/report.py is deleted" in out
    assert "callers src/app.py" in out and "tests tests/test_report.py" in out and f"rows {RID}" in out


# spec: PIPE-CONNSPEC-R001.6
@pytest.mark.parametrize(
    "clause",
    [
        "Removed file: `src/report.py`. Behaviour now: exporter DEMO-R007.",
        "Removed files: `src/`. Behaviour now: served nowhere.",
    ],
)
def test_a_row_that_says_where_the_behaviour_is_passes(repo: Repo, clause: str) -> None:
    base = _built(repo)
    _delete(repo, "src/report.py")
    reopen = f"\nSpec-Reopen: {RID}\nSpec-Reopen-Reason: {REASON}" if "nowhere" in clause else ""
    named = "none (the report is gone)" if reopen else RID
    test = (
        "def test_export():\n    assert True\n"
        if reopen
        else "# spec: DEMO-R001\ndef test_export():\n    assert True\n"
    )
    repo.commit(
        {"src/app.py": "VALUE = 1\n", "specs/demo/requirements.md": _rows(clause), "tests/test_report.py": test},
        f"move the report\n\nSpec: {named}{reopen}",
    )
    assert repo.run("spec-trailers", "--base-ref", base) == 0


# spec: PIPE-CONNSPEC-R001.6
@pytest.mark.parametrize(
    ("instead", "tested", "status"),
    [
        (": a named refusal of an older report", True, 0),
        (": a named refusal of an older report", False, 1),
        ("", True, 1),
        ("; see DEMO-R007", True, 1),
    ],
)
def test_behaviour_ended_on_purpose_needs_what_holds_instead_and_a_test(
    repo: Repo, capsys: pytest.CaptureFixture[str], instead: str, tested: bool, status: int
) -> None:
    base = _built(repo)
    _delete(repo, "src/report.py")
    clause = f"Removed file: `src/report.py`. Behaviour now: ended on purpose{instead}"
    marker = "# spec: DEMO-R001\n" if tested else ""
    test = f"{marker}def test_an_older_report_is_refused():\n    assert True\n"
    repo.commit(
        {"src/app.py": "VALUE = 1\n", "specs/demo/requirements.md": _rows(clause), "tests/test_report.py": test},
        f"end the report\n\nSpec: {RID}",
    )
    capsys.readouterr()
    assert repo.run("spec-trailers", "--base-ref", base) == status
    if not tested:
        assert f"{RID} says ended on purpose and no test is bound to it" in capsys.readouterr().out


# spec: PIPE-CONNSPEC-R001.6
def test_a_moved_or_unused_file_needs_none(repo: Repo) -> None:
    _built(repo)
    base = repo.commit({"src/orphan.py": "def lonely_helper():\n    return 2\n"}, "add\n\nSpec: none (scratch)")
    _delete(repo, "src/orphan.py")
    repo.git("mv", "src/report.py", "src/export_report.py")
    moved = CALLER.replace("src.report", "src.export_report")
    repo.commit({"src/app.py": moved}, "rename\n\nSpec: none (rename)")
    assert repo.run("spec-trailers", "--base-ref", base) == 0


# spec: PIPE-CONNSPEC-R001.6
def test_a_built_row_can_not_vanish(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = _built(repo)
    repo.commit(
        {"specs/demo/requirements.md": _requirements_md("DEMO-R002"), "tests/test_report.py": "VALUE = 1\n"},
        "drop the row\n\nSpec: none (tidy)",
    )
    capsys.readouterr()
    assert repo.run("spec-trailers", "--base-ref", base) == 1
    assert f"{RID} was built and is gone" in capsys.readouterr().out


# spec: PIPE-CONNSPEC-R001.6
def test_an_unreadable_range_fails(repo: Repo) -> None:
    _built(repo)
    assert repo.run("spec-trailers", "--base-ref", "0" * 40) == 2
