"""A delivered row goes back to SPECIFIED by declaration, on real Git histories."""

import json

import pytest

from tests.hooks.conftest import Repo
from tests.hooks.test_spec_trailers import _requirements_md

RID = "DEMO-R001"
REASON = "No operation or command calls the code of this row."
MARKED = "# spec: DEMO-R001\ndef test_query():\n    assert True\n"
UNMARKED = "def test_query():\n    assert True\n"
DECLARED = f"reopen\n\nSpec: none (served by nothing)\nSpec-Reopen: {RID}\nSpec-Reopen-Reason: {REASON}"


def _state(repo: Repo) -> str:
    assert repo.run("spec-status", "--write") == 0
    document = json.loads((repo.root / "specs/demo/status.json").read_text())
    return next(row["delivery_state"] for row in document["requirements"] if row["id"] == RID)


def _delivered(repo: Repo, message: str = f"deliver\n\nSpec: {RID}") -> str:
    files = {
        "specs/demo/requirements.md": _requirements_md(RID),
        "src/query.py": "VALUE = 1\n",
        "tests/test_query.py": MARKED,
    }
    return repo.commit(files, message)


# spec: PIPE-CONNSPEC-R001.8
def test_a_reopened_row_is_specified_until_it_lands_again(repo: Repo) -> None:
    base = _delivered(repo)
    assert _state(repo) == "VERIFIED"
    reopened = repo.commit({"tests/test_query.py": UNMARKED}, DECLARED)
    assert repo.run("spec-trailers", "--base-ref", base) == 0
    assert _state(repo) == "SPECIFIED"
    repo.commit({"src/query.py": "VALUE = 2\n", "tests/test_query.py": MARKED}, f"build it\n\nSpec: {RID}")
    assert repo.run("spec-trailers", "--base-ref", reopened) == 0
    assert _state(repo) == "VERIFIED"


# spec: PIPE-CONNSPEC-R001.8
def test_legacy_landings_are_cancelled_too(repo: Repo) -> None:
    landed = _delivered(repo, "deliver\n\nSpec: none (before the trailers)")
    frozen = json.dumps({RID: [landed[:12]]}) + "\n"
    repo.commit({".config/spec-legacy-landings.json": frozen}, "freeze\n\nSpec: none (record)")
    assert _state(repo) == "VERIFIED"
    repo.commit({"tests/test_query.py": UNMARKED}, DECLARED)
    assert _state(repo) == "SPECIFIED"


# spec: PIPE-CONNSPEC-R001.8
def test_a_reverted_declaration_cancels_nothing(repo: Repo) -> None:
    _delivered(repo)
    declared = repo.commit({"tests/test_query.py": UNMARKED}, DECLARED)
    repo.commit(
        {"tests/test_query.py": MARKED},
        f"undo\n\nThis reverts commit {declared}.\n\nSpec: none (the row is reached after all)",
    )
    assert _state(repo) == "VERIFIED"


# spec: PIPE-CONNSPEC-R001.8
def test_a_note_under_specs_claims_nothing(repo: Repo) -> None:
    base = _delivered(repo)
    note = {"specs/demo/evidence/note.md": MARKED}
    repo.commit({"tests/test_query.py": UNMARKED, **note}, DECLARED)
    assert repo.run("spec-trailers", "--base-ref", base) == 0
    assert _state(repo) == "SPECIFIED"


# spec: PIPE-CONNSPEC-R001.8
@pytest.mark.parametrize(
    ("message", "test", "finding"),
    [
        (DECLARED.replace(REASON, "unused"), UNMARKED, "needs IDs and a Spec-Reopen-Reason"),
        (DECLARED.replace(f"Reopen: {RID}", "Reopen: DEMO-R999"), UNMARKED, "DEMO-R999, which is no requirement row"),
        (DECLARED, MARKED + "\n\nOTHER = 1\n", "a test still claims it"),
    ],
)
def test_a_wrong_declaration_is_refused(
    repo: Repo, message: str, test: str, finding: str, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _delivered(repo)
    repo.commit({"tests/test_query.py": test}, message)
    assert repo.run("spec-trailers", "--base-ref", base) == 1
    assert finding in capsys.readouterr().out
