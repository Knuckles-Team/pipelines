"""PIPE-GATES-R115: the weekly advisory workflow reports the query-security gates by default."""

from __future__ import annotations

import pytest
import yaml

from pipelines_hooks.cli import GATES
from tests.hooks import conftest
from tests.hooks.conftest import HOOK_REPOSITORY, Repo
from tests.hooks.test_sql_interpolation import _FSTRING_SITE

# Re-registered here: another test module imports the conftest first, so pytest may not register its fixture.
repo = conftest.repo

pytestmark = pytest.mark.spec("PIPE-GATES-R115")

WORKFLOW = yaml.safe_load((HOOK_REPOSITORY / ".github/workflows/advisory_pipeline.yml").read_text(encoding="utf-8"))
#: YAML 1.1 parses the bare `on` key as True; the workflow's trigger block lives there.
DEFAULT_GATES = WORKFLOW[True]["workflow_call"]["inputs"]["gates"]["default"].split()

#: The known-bad fixture of PIPE-GATES-R114.1, imported rather than rebuilt: the
#: planted f-string query is both an interpolation site and a star projection.
#: The clean side of the pair is a parameterized query over explicit columns.
_CLEAN_QUERY = (
    'def fetch(cursor, ident):\n    return cursor.execute("SELECT id FROM users WHERE name = %s", (ident,))\n'
)


def test_the_advisory_default_gates_name_both_query_security_gates() -> None:
    standard = (HOOK_REPOSITORY / "reference" / "gate-standard.md").read_text(encoding="utf-8")
    for gate_id in ("sql-interpolation", "select-star"):
        assert gate_id in DEFAULT_GATES, gate_id
        assert gate_id in GATES, gate_id
        assert f"`{gate_id}`" in standard, gate_id


def test_a_known_bad_query_is_reported_and_a_clean_query_is_not(repo: Repo, capsys) -> None:
    repo.commit({"pkg/query.py": _FSTRING_SITE, "pkg/clean.py": _CLEAN_QUERY})
    assert repo.run("sql-interpolation") == 1
    out = capsys.readouterr().out
    assert "SQL_INTERPOLATION pkg/query.py:2" in out
    assert "pkg/clean.py" not in out
    assert repo.run("select-star") == 1
    out = capsys.readouterr().out
    assert "SELECT_STAR pkg/query.py:2" in out
    assert "pkg/clean.py" not in out
