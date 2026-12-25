"""spec-release: a version ships only when each requirement of it has a bound test."""

from __future__ import annotations

import pytest

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.specs.release_rows import main
from tests.hooks.conftest import Repo

pytestmark = pytest.mark.spec("PIPE-RELEASE-R036.6")


def _specs(repo: Repo, *rows: str, bound: tuple[str, ...] = ()) -> None:
    table = "".join(f"| `{identifier}` | {body} | A test. |\n" for identifier, body in (r.split("=", 1) for r in rows))
    repo.write("specs/demo/requirements.md", f"# Demo\n\n| ID | Requirement | Verification |\n|---|---|---|\n{table}")
    repo.write("tests/test_demo.py", "".join(f"# spec: {identifier}\n" for identifier in bound))
    repo.git("add", "--", "specs/demo/requirements.md", "tests/test_demo.py")


def _run(repo: Repo, version: str = "3.3.6") -> int:
    return main(["--root", str(repo.root), "--version", version])


def test_a_bound_row_and_a_later_row_let_the_version_go(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    _specs(repo, "DEMO-R001=**One.** Done.", "DEMO-R002=**Two.** Release: 3.3.7. Later.", bound=("DEMO-R001",))
    assert repo.run("spec-release", "--version", "3.3.6") == 0
    assert "1 row(s) wait for a later release" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ("**Two.** Not built.", "RELEASE_NOT_STATED"),
        ("**Two.** Release: 3.3.6. Due now.", "ROW_WITHOUT_TEST"),
        ("**Two.** Release: 3.3.5. Overdue.", "ROW_WITHOUT_TEST"),
        ("**Two.** Release: the one after this. Vague.", "RELEASE_NOT_A_VERSION"),
        ("**Two.** Release: 3.3.6. Then Release: 3.3.7. Both.", "RELEASE_NOT_A_VERSION"),
    ],
)
def test_an_open_row_of_this_version_stops_it(
    repo: Repo, capsys: pytest.CaptureFixture[str], body: str, code: str
) -> None:
    _specs(repo, "DEMO-R001=**One.** Done.", f"DEMO-R002={body}", bound=("DEMO-R001",))
    assert repo.run("spec-release", "--version", "3.3.6") == 1
    out = capsys.readouterr().out
    assert f"{code}: DEMO-R002" in out and "DEMO-R001" not in out


def test_a_candidate_is_held_to_its_release(repo: Repo) -> None:
    _specs(repo, "DEMO-R001=**One.** Release: 3.3.6. Due now.")
    assert _run(repo, "3.3.6rc1") == 1


def test_a_parent_is_proven_by_its_children_and_a_retired_row_asks_nothing(repo: Repo) -> None:
    _specs(
        repo,
        "DEMO-R001=**Parent.** Groups.",
        "DEMO-R001.1=**Child.** Done.",
        "DEMO-R002=**RETIRED: gone.** Was here.",
        bound=("DEMO-R001.1",),
    )
    assert _run(repo) == 0


def test_a_check_without_rows_or_version_cannot_pass(repo: Repo) -> None:
    with pytest.raises(CannotRun):
        _run(repo)
    _specs(repo, "DEMO-R001=**One.** Done.", bound=("DEMO-R001",))
    with pytest.raises(CannotRun):
        _run(repo, "next")
